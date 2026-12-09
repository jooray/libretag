package app.libretag.usb.esp

import java.io.ByteArrayOutputStream
import java.io.IOException
import java.security.MessageDigest
import java.util.zip.Deflater

/**
 * The ESP32-S3 ROM serial loader, the protocol esptool speaks (docs: Espressif "Serial Protocol"):
 * SLIP frames, SYNC, SPI attach, flash parameters, baud change, compressed flash write
 * (FLASH_DEFL_*) and an MD5 check of what was written. Talks to the ROM directly, without esptool's
 * RAM stub, which is slower but needs no extra code on the chip. Pure: the cable is an [EspLink].
 */
class EspLoader(private val link: EspLink) {

    interface EspLink {
        fun write(bytes: ByteArray)
        /** Bytes that came within [timeoutMs]; empty on timeout. */
        fun read(timeoutMs: Int): ByteArray
        /** DTR and RTS as esptool means them: true = asserted. On the Heltec V3, RTS pulls EN low and DTR pulls IO0 low. */
        fun setLines(dtr: Boolean, rts: Boolean)
        fun setBaud(baud: Int)
        fun sleep(ms: Long) = Thread.sleep(ms)
    }

    enum class Phase { SYNC, ERASE, WRITE, VERIFY }

    class EspException(val phase: Phase, msg: String) : IOException(msg)

    private val rx = ByteArrayOutputStream()

    /** esptool's ClassicReset: EN low, then IO0 low while EN comes back, so the chip starts in its ROM loader. */
    fun enterLoader() {
        link.setLines(dtr = false, rts = true)
        link.sleep(100)
        link.setLines(dtr = true, rts = false)
        link.sleep(50)
        link.setLines(dtr = false, rts = false)
    }

    /** A plain reset into the firmware: EN pulsed, IO0 left high. */
    fun hardReset() {
        link.setLines(dtr = false, rts = true)
        link.sleep(100)
        link.setLines(dtr = false, rts = false)
    }

    /** Reset into the loader and SYNC; tries a few resets, as esptool does. */
    fun connect(attempts: Int = 5) {
        repeat(attempts) {
            enterLoader()
            link.sleep(50)
            drain()
            repeat(5) {
                if (trySync()) {
                    drain()
                    return
                }
            }
        }
        throw EspException(Phase.SYNC, "no answer from the ESP32 ROM loader")
    }

    private fun trySync(): Boolean {
        send(SYNC, SYNC_DATA)
        return runCatching { response(SYNC, 300) }.isSuccess
    }

    fun spiAttach() = command(SPI_ATTACH, ByteArray(8), Phase.SYNC)

    fun setFlashSize(bytes: Int) = command(SPI_SET_PARAMS,
        le(0) + le(bytes) + le(64 * 1024) + le(4 * 1024) + le(256) + le(0xFFFF), Phase.SYNC)

    /** The ROM switches right after it answers; the host follows. */
    fun changeBaud(baud: Int) {
        command(CHANGE_BAUDRATE, le(baud) + le(0), Phase.SYNC)
        link.setBaud(baud)
        link.sleep(50)
        drain()
    }

    /**
     * Write [image] at [offset], deflated, in ROM-sized blocks; then check the MD5 of the flash.
     * [onProgress] gets (uncompressed bytes done, total).
     */
    fun flash(image: ByteArray, offset: Int, onPhase: (Phase) -> Unit = {}, onProgress: (Int, Int) -> Unit = { _, _ -> }) {
        val comp = deflate(image)
        val blocks = (comp.size + BLOCK - 1) / BLOCK
        val eraseSize = ((image.size + BLOCK - 1) / BLOCK) * BLOCK
        onPhase(Phase.ERASE)
        // the ROM erases during BEGIN: give it time (about 1 s per 100 kB, generously)
        command(FLASH_DEFL_BEGIN, le(eraseSize) + le(blocks) + le(BLOCK) + le(offset) + le(0), Phase.ERASE,
            timeoutMs = maxOf(10_000, eraseSize / 1024 * 40))
        onPhase(Phase.WRITE)
        for (seq in 0 until blocks) {
            val from = seq * BLOCK
            val block = comp.copyOfRange(from, minOf(comp.size, from + BLOCK))
            command(FLASH_DEFL_DATA, le(block.size) + le(seq) + le(0) + le(0) + block, Phase.WRITE,
                checksum = checksum(block), timeoutMs = 10_000)
            onProgress(minOf(image.size, (image.size.toLong() * (seq + 1) / blocks).toInt()), image.size)
        }
        onPhase(Phase.VERIFY)
        val want = MessageDigest.getInstance("MD5").digest(image).joinToString("") { "%02x".format(it) }
        val got = md5(offset, image.size)
        if (!got.equals(want, ignoreCase = true)) throw EspException(Phase.VERIFY, "MD5 $got, expected $want")
        // stay in the loader; the caller resets into the new firmware
        command(FLASH_DEFL_END, le(1), Phase.VERIFY)
    }

    private fun md5(offset: Int, size: Int): String {
        val data = command(SPI_FLASH_MD5, le(offset) + le(size) + le(0) + le(0), Phase.VERIFY,
            timeoutMs = maxOf(8_000, size / 1024 * 20))
        // the ROM answers with 32 ASCII hex digits (the stub with 16 raw bytes)
        return if (data.size >= 32) String(data, 0, 32, Charsets.US_ASCII)
        else data.take(16).joinToString("") { "%02x".format(it) }
    }

    /** Send, wait for the matching answer, check the ROM's status bytes; returns the answer's data without them. */
    private fun command(op: Int, data: ByteArray, phase: Phase, checksum: Int = 0, timeoutMs: Int = 3000): ByteArray {
        send(op, data, checksum)
        val body = try { response(op, timeoutMs) } catch (e: IOException) { throw EspException(phase, "0x%02x: %s".format(op, e.message)) }
        if (body.size < STATUS_LEN) throw EspException(phase, "0x%02x: short answer".format(op))
        val failed = body[body.size - STATUS_LEN].toInt() and 0xFF
        val err = body[body.size - STATUS_LEN + 1].toInt() and 0xFF
        if (failed != 0) throw EspException(phase, "0x%02x failed, error 0x%02x".format(op, err))
        return body.copyOf(body.size - STATUS_LEN)
    }

    private fun send(op: Int, data: ByteArray, checksum: Int = 0) {
        val pkt = byteArrayOf(0x00, op.toByte()) + le16(data.size) + le(checksum) + data
        link.write(slip(pkt))
    }

    /** The data of the next answer to [op] (direction 1); other frames (late SYNC answers) are skipped. */
    private fun response(op: Int, timeoutMs: Int): ByteArray {
        val deadline = System.currentTimeMillis() + timeoutMs
        while (true) {
            val f = frame(deadline) ?: throw IOException("timeout")
            if (f.size < 8 || f[0].toInt() != 0x01 || (f[1].toInt() and 0xFF) != op) continue
            val size = (f[2].toInt() and 0xFF) or ((f[3].toInt() and 0xFF) shl 8)
            return f.copyOfRange(8, minOf(f.size, 8 + size))
        }
    }

    /** One SLIP frame, decoded, or null at the deadline. */
    private fun frame(deadline: Long): ByteArray? {
        while (true) {
            val buf = rx.toByteArray()
            val start = buf.indexOf(END)
            if (start >= 0) {
                val end = (start + 1 until buf.size).firstOrNull { buf[it] == END }
                if (end != null) {
                    rx.reset(); rx.write(buf, end + 1, buf.size - end - 1)
                    if (end == start + 1) { rx.reset(); rx.write(buf, end, buf.size - end); continue } // two ENDs: the second opens
                    return unslip(buf.copyOfRange(start + 1, end))
                }
            } else rx.reset() // noise before the first END (boot messages)
            val left = deadline - System.currentTimeMillis()
            if (left <= 0) return null
            val got = link.read(minOf(left, 200L).toInt())
            if (got.isNotEmpty()) rx.write(got)
        }
    }

    private fun drain() {
        while (link.read(30).isNotEmpty()) { /* drop */ }
        rx.reset()
    }

    companion object {
        const val SYNC = 0x08
        const val SPI_SET_PARAMS = 0x0B
        const val SPI_ATTACH = 0x0D
        const val CHANGE_BAUDRATE = 0x0F
        const val FLASH_DEFL_BEGIN = 0x10
        const val FLASH_DEFL_DATA = 0x11
        const val FLASH_DEFL_END = 0x12
        const val SPI_FLASH_MD5 = 0x13

        /** the ROM's flash write block */
        const val BLOCK = 0x400
        /** the ESP32-S3 ROM ends every answer with 4 status bytes (the stub with 2) */
        const val STATUS_LEN = 4
        private const val END: Byte = 0xC0.toByte()
        private const val ESC: Byte = 0xDB.toByte()

        val SYNC_DATA: ByteArray = byteArrayOf(0x07, 0x07, 0x12, 0x20) + ByteArray(32) { 0x55 }

        fun le(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte(), (v shr 16).toByte(), (v shr 24).toByte())
        fun le16(v: Int) = byteArrayOf(v.toByte(), (v shr 8).toByte())

        /** XOR of the data, seeded 0xEF. */
        fun checksum(data: ByteArray): Int = data.fold(0xEF) { a, b -> a xor (b.toInt() and 0xFF) }

        fun slip(b: ByteArray): ByteArray {
            val o = ByteArrayOutputStream(b.size + 8)
            o.write(0xC0)
            for (x in b) when (x) {
                END -> { o.write(0xDB); o.write(0xDC) }
                ESC -> { o.write(0xDB); o.write(0xDD) }
                else -> o.write(x.toInt())
            }
            o.write(0xC0)
            return o.toByteArray()
        }

        fun unslip(b: ByteArray): ByteArray {
            val o = ByteArrayOutputStream(b.size)
            var i = 0
            while (i < b.size) {
                if (b[i] == ESC && i + 1 < b.size) {
                    o.write(if (b[i + 1] == 0xDC.toByte()) 0xC0 else 0xDB); i += 2
                } else { o.write(b[i].toInt()); i++ }
            }
            return o.toByteArray()
        }

        /** zlib (with header), as esptool's compressed write expects. */
        fun deflate(b: ByteArray): ByteArray {
            val d = Deflater(9)
            d.setInput(b); d.finish()
            val o = ByteArrayOutputStream(b.size / 2)
            val buf = ByteArray(16384)
            while (!d.finished()) o.write(buf, 0, d.deflate(buf))
            d.end()
            return o.toByteArray()
        }
    }
}
