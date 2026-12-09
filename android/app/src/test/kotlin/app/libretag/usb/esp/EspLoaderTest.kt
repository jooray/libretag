package app.libretag.usb.esp

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.security.MessageDigest
import java.util.zip.Inflater

/** A fake ESP32-S3 ROM loader: answers like the ROM (4 status bytes), inflates and "writes" the image. */
private class FakeRom(private val syncAfterResets: Int = 1, private val corrupt: Boolean = false) : EspLoader.EspLink {
    val flash = ByteArray(2 * 1024 * 1024) { 0xFF.toByte() }
    var rate = 115200
    var resets = 0
    var inLoader = false
    var ended = false
    private val out = ArrayDeque<Byte>()
    private val inBuf = ByteArrayOutputStream()
    private var deflOffset = 0
    private val inflater = Inflater()
    private var lastDtr = false
    private var lastRts = false
    var seqs = mutableListOf<Int>()

    override fun setLines(dtr: Boolean, rts: Boolean) {
        // EN back high while IO0 is low: the chip boots into the loader
        if (lastRts && !rts) { resets++; inLoader = dtr && resets >= syncAfterResets; if (!dtr) inLoader = false }
        lastDtr = dtr; lastRts = rts
    }
    override fun setBaud(baud: Int) { rate = baud }
    override fun sleep(ms: Long) {}

    override fun read(timeoutMs: Int): ByteArray {
        if (out.isEmpty()) return ByteArray(0)
        val n = minOf(out.size, 64)
        return ByteArray(n) { out.removeFirst() }
    }

    override fun write(bytes: ByteArray) {
        inBuf.write(bytes)
        val b = inBuf.toByteArray()
        var start = b.indexOf(0xC0.toByte())
        while (start >= 0) {
            val end = (start + 1 until b.size).firstOrNull { b[it] == 0xC0.toByte() } ?: break
            if (end > start + 1) handle(EspLoader.unslip(b.copyOfRange(start + 1, end)))
            inBuf.reset(); inBuf.write(b, end + 1, b.size - end - 1)
            start = -1
        }
    }

    private fun reply(op: Int, data: ByteArray = ByteArray(0), ok: Boolean = true) {
        val body = data + byteArrayOf(if (ok) 0 else 1, if (ok) 0 else 0x05, 0, 0)
        val pkt = byteArrayOf(0x01, op.toByte()) + EspLoader.le16(body.size) + EspLoader.le(0) + body
        EspLoader.slip(pkt).forEach { out.addLast(it) }
    }

    private fun handle(p: ByteArray) {
        val op = p[1].toInt() and 0xFF
        val size = (p[2].toInt() and 0xFF) or ((p[3].toInt() and 0xFF) shl 8)
        val chk = le32(p, 4)
        val d = p.copyOfRange(8, 8 + size)
        if (!inLoader) return
        when (op) {
            EspLoader.SYNC -> repeat(3) { reply(op) }
            EspLoader.SPI_ATTACH, EspLoader.SPI_SET_PARAMS, EspLoader.CHANGE_BAUDRATE -> reply(op)
            EspLoader.FLASH_DEFL_BEGIN -> { deflOffset = le32(d, 12); inflater.reset(); reply(op) }
            EspLoader.FLASH_DEFL_DATA -> {
                val len = le32(d, 0); seqs += le32(d, 4)
                val block = d.copyOfRange(16, 16 + len)
                if (EspLoader.checksum(block) != chk) { reply(op, ok = false); return }
                inflater.setInput(block)
                val buf = ByteArray(65536)
                while (true) { val n = inflater.inflate(buf); if (n == 0) break; System.arraycopy(buf, 0, flash, deflOffset, n); deflOffset += n }
                reply(op)
            }
            EspLoader.SPI_FLASH_MD5 -> {
                val off = le32(d, 0); val n = le32(d, 4)
                val md = MessageDigest.getInstance("MD5").digest(flash.copyOfRange(off, off + n))
                if (corrupt) md[0] = (md[0] + 1).toByte()
                reply(op, md.joinToString("") { "%02x".format(it) }.toByteArray(Charsets.US_ASCII))
            }
            EspLoader.FLASH_DEFL_END -> { ended = true; reply(op) }
            else -> reply(op, ok = false)
        }
    }

    private fun le32(b: ByteArray, o: Int) = (b[o].toInt() and 0xFF) or ((b[o + 1].toInt() and 0xFF) shl 8) or
        ((b[o + 2].toInt() and 0xFF) shl 16) or ((b[o + 3].toInt() and 0xFF) shl 24)
}

class EspLoaderTest {
    private fun image(n: Int) = ByteArray(n) { i -> ((i * 31) xor (i shr 7)).toByte() }

    @Test fun slipRoundTrip() {
        val b = byteArrayOf(1, 0xC0.toByte(), 2, 0xDB.toByte(), 3)
        val s = EspLoader.slip(b)
        assertEquals(0xC0.toByte(), s.first()); assertEquals(0xC0.toByte(), s.last())
        assertTrue(s.copyOfRange(1, s.size - 1).none { it == 0xC0.toByte() })
        assertArrayEquals(b, EspLoader.unslip(s.copyOfRange(1, s.size - 1)))
    }

    @Test fun checksumSeedsWithEf() {
        assertEquals(0xEF, EspLoader.checksum(ByteArray(0)))
        assertEquals(0xEF xor 0x01 xor 0xFF, EspLoader.checksum(byteArrayOf(1, 0xFF.toByte())))
    }

    @Test fun flashesAndVerifies() {
        val rom = FakeRom()
        val l = EspLoader(rom)
        l.connect()
        l.spiAttach(); l.setFlashSize(8 * 1024 * 1024); l.changeBaud(460800)
        val img = image(300_000)
        var last = 0
        l.flash(img, 0, onProgress = { done, total -> last = done; assertEquals(img.size, total) })
        assertEquals(460800, rom.rate)
        assertEquals(img.size, last)
        assertArrayEquals(img, rom.flash.copyOf(img.size))
        assertEquals((0 until rom.seqs.size).toList(), rom.seqs)
        assertTrue(rom.ended)
        // untouched above the image
        assertEquals(0xFF.toByte(), rom.flash[img.size + 10])
    }

    @Test fun retriesResetUntilTheLoaderAnswers() {
        val rom = FakeRom(syncAfterResets = 3)
        EspLoader(rom).connect()
        assertEquals(3, rom.resets)
    }

    @Test fun badMd5Fails() {
        val rom = FakeRom(corrupt = true)
        val l = EspLoader(rom)
        l.connect()
        try { l.flash(image(5000), 0); fail("expected a verify error") } catch (e: EspLoader.EspException) {
            assertEquals(EspLoader.Phase.VERIFY, e.phase)
        }
        assertTrue(!rom.ended)
    }

    @Test fun noLoaderFailsInSync() {
        val rom = FakeRom(syncAfterResets = 99)
        try { EspLoader(rom).connect(attempts = 2); fail("expected a sync error") } catch (e: EspLoader.EspException) {
            assertEquals(EspLoader.Phase.SYNC, e.phase)
        }
    }
}
