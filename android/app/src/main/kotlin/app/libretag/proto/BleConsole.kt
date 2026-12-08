package app.libretag.proto

import java.security.MessageDigest
import java.util.UUID

/**
 * The console over Bluetooth (PROTOCOL.md 6.2, LT3). After a reboot (or a BLE_CONSOLE command, a wake advert,
 * a local `blecon open`) a paired tag advertises for 3 minutes: manufacturer data 0xFFFF, type 0x35, `flags`
 * (the reason), `left`, a salt and a 6 B tag only a holder of its usb_key recognises. A window the phone's wake
 * advert opened is bound to that advert's salt. The app connects, the tag sends HELLO with a fresh nonce, the
 * app answers AUTH with its own nonce and a proof, the tag proves itself in READY, then every console byte
 * travels in sealed DATA frames. No Bluetooth pairing.
 */
object BleConsole {
    val SERVICE: UUID = UUID.fromString("4c540001-7a1e-4b0c-9d2f-6c6962726574")
    val RX: UUID = UUID.fromString("4c540002-7a1e-4b0c-9d2f-6c6962726574")
    val TX: UUID = UUID.fromString("4c540003-7a1e-4b0c-9d2f-6c6962726574")
    /** Client Characteristic Configuration descriptor */
    val CCC: UUID = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")

    const val COMPANY = 0xFFFF
    /** console advert: type, flags, left, salt 6, tag 6 */
    const val ADV_TYPE = 0x35
    const val ADV_LEN = 15
    /** flags bits 0..1: why the window is open; bits 2..7 are reserved (0) */
    const val REASON_BOOT = 0
    const val REASON_CMD = 1
    const val REASON_WAKE = 2
    const val REASON_LOCAL = 3
    const val SALT_LEN = 6
    const val VER = 0x01
    const val HELLO = 0x01
    const val AUTH = 0x02
    const val READY = 0x03
    const val DATA = 0x10
    const val NONCE_LEN = 16
    const val PROOF_LEN = 16
    const val MAC_LEN = 8
    /** console bytes in one DATA frame at ATT MTU 247 */
    const val DATA_MAX = 235
    const val MTU = 247
    const val A2T = 0
    const val T2A = 1
    /** the window after a boot, seconds */
    const val WINDOW_S = 180

    /** HMAC(usb_key, "LT3-bcon-adv" || flags || left || salt [|| wake_salt])[0:6]; wake_salt only with reason WAKE. */
    fun advTag(usbKey: ByteArray, flags: Int, left: Int, salt: ByteArray, wakeSalt: ByteArray? = null): ByteArray {
        var msg = byteArrayOf(flags.toByte(), left.toByte()) + salt
        if (flags and 0x03 == REASON_WAKE) {
            require(wakeSalt != null && wakeSalt.size == SALT_LEN) { "a wake-opened console advert needs the 6 B wake_salt" }
            msg += wakeSalt
        }
        return LibreTag.hmac(usbKey, "LT3-bcon-adv".toByteArray(), msg).copyOf(6)
    }

    /** `left`: seconds until the window closes / 2, rounded up, 255 = more than 508 s */
    fun left(leftS: Int): Int = minOf(255, (maxOf(0, leftS) + 1) / 2)

    /** The 15 B after company id 0xFFFF (what the tag advertises; for the tests and a fake tag). */
    fun adv(usbKey: ByteArray, salt: ByteArray, leftS: Int, reason: Int = REASON_BOOT, wakeSalt: ByteArray? = null): ByteArray {
        require(salt.size == SALT_LEN)
        val flags = reason and 0x03
        val l = left(leftS)
        return byteArrayOf(ADV_TYPE.toByte(), flags.toByte(), l.toByte()) + salt + advTag(usbKey, flags, l, salt, wakeSalt)
    }

    /**
     * A console advert of the tag with this usb_key. A WAKE-reason advert only matches with the [wakeSalt] of
     * the phone's wake advert that opened it; flags with a reserved bit set never match.
     */
    fun advMatch(usbKey: ByteArray, payload: ByteArray, wakeSalt: ByteArray? = null): Boolean {
        if (!isConsoleAdvert(payload)) return false
        val flags = payload[1].toInt() and 0xFF
        if (flags and 0x03.inv() != 0) return false
        if (flags and 0x03 == REASON_WAKE && (wakeSalt == null || wakeSalt.size != SALT_LEN)) return false
        return MessageDigest.isEqual(advTag(usbKey, flags, payload[2].toInt() and 0xFF, payload.copyOfRange(3, 9), wakeSalt),
            payload.copyOfRange(9, 15))
    }

    /** a console advert of some tag (no key needed): the scan filter */
    fun isConsoleAdvert(payload: ByteArray?): Boolean = payload != null && payload.size == ADV_LEN && payload[0] == ADV_TYPE.toByte()

    /** why the window is open (flags bits 0..1) */
    fun reason(payload: ByteArray): Int = payload[1].toInt() and 0x03

    /** the advert's salt (random per window) */
    fun salt(payload: ByteArray): ByteArray = payload.copyOfRange(3, 9)

    /** seconds until the window closes, from the advert's `left` byte (255: more than 508 s) */
    fun leftSeconds(payload: ByteArray): Int = (payload[2].toInt() and 0xFF) * 2

    // ------------------------------------------------------------ the wake advert

    /** the phone's wake advert: type byte, op, wake_salt[6] and t[6] */
    const val WAKE_TYPE = 0x36
    const val WAKE_LEN = 14
    /** op 0: open the console; op 1: ping "here" */
    const val WAKE_OP_CONSOLE = 0
    const val WAKE_OP_HERE = 1

    private fun wakeTag(usbKey: ByteArray, op: Int, salt: ByteArray): ByteArray =
        LibreTag.hmac(usbKey, "LT3-bcon-wake".toByteArray(), byteArrayOf(op.toByte()), salt).copyOf(6)

    /**
     * The 14 B after company id 0xFFFF that the phone advertises to open the console of the tag
     * with this usb_key at its next wake-up that scans: `0x36 || op || wake_salt || t`,
     * t = HMAC-SHA256(usb_key, "LT3-bcon-wake" || op || wake_salt)[0:6]. Not bound to a report counter, so it
     * works when the app has missed the tag's reports. [salt]: 6 random bytes, new per advertising
     * session; the phone keeps it to check the console advert the tag answers with (reason WAKE).
     */
    fun wakePayload(usbKey: ByteArray, salt: ByteArray, op: Int = WAKE_OP_CONSOLE): ByteArray {
        require(salt.size == SALT_LEN)
        return byteArrayOf(WAKE_TYPE.toByte(), op.toByte()) + salt + wakeTag(usbKey, op, salt)
    }

    /** a wake advert for the tag with this usb_key (what the tag checks; for the tests): op 0 or 1 only */
    fun wakeMatch(usbKey: ByteArray, payload: ByteArray): Boolean {
        if (payload.size != WAKE_LEN || payload[0] != WAKE_TYPE.toByte()) return false
        val op = payload[1].toInt() and 0xFF
        if (op != WAKE_OP_CONSOLE && op != WAKE_OP_HERE) return false
        return MessageDigest.isEqual(wakeTag(usbKey, op, payload.copyOfRange(2, 8)), payload.copyOfRange(8, 14))
    }

    /**
     * The whole AD structure on air: length, 0xFF (manufacturer specific data), company id 0xFFFF
     * little-endian, then [wakePayload]. 18 B of the 31 B legacy advert. Android builds it from
     * AdvertiseData.addManufacturerData(COMPANY, payload); this is the reference for tests.
     */
    fun wakeAd(usbKey: ByteArray, salt: ByteArray, op: Int = WAKE_OP_CONSOLE): ByteArray {
        val body = byteArrayOf(0xFF.toByte(), (COMPANY and 0xFF).toByte(), (COMPANY shr 8).toByte()) + wakePayload(usbKey, salt, op)
        return byteArrayOf(body.size.toByte()) + body
    }

    /** who = 'a' (AUTH) or 't' (READY) */
    fun proof(usbKey: ByteArray, who: Char, tagNonce: ByteArray, appNonce: ByteArray): ByteArray {
        require(who == 'a' || who == 't')
        return LibreTag.hmac(usbKey, "LT3-bcon-$who".toByteArray(), tagNonce, appNonce).copyOf(PROOF_LEN)
    }

    fun auth(usbKey: ByteArray, tagNonce: ByteArray, appNonce: ByteArray): ByteArray =
        byteArrayOf(AUTH.toByte()) + appNonce + proof(usbKey, 'a', tagNonce, appNonce)

    /** the tag nonce from a HELLO frame, null when it is not one */
    fun helloNonce(f: ByteArray): ByteArray? =
        if (f.size == 2 + NONCE_LEN && f[0] == HELLO.toByte() && f[1] == VER.toByte()) f.copyOfRange(2, f.size) else null

    /** READY carries the tag's proof: true when it is the tag with this key */
    fun readyOk(usbKey: ByteArray, f: ByteArray, tagNonce: ByteArray, appNonce: ByteArray): Boolean =
        f.size == 1 + PROOF_LEN && f[0] == READY.toByte() &&
            MessageDigest.isEqual(f.copyOfRange(1, f.size), proof(usbKey, 't', tagNonce, appNonce))

    /** console bytes per DATA frame at this ATT MTU */
    fun chunk(mtu: Int): Int = minOf(DATA_MAX, mtu - 3 - 1 - MAC_LEN).coerceAtLeast(1)

    /** Session keys and frame counters of one connection. */
    class Session(usbKey: ByteArray, tagNonce: ByteArray, appNonce: ByteArray) {
        val kd: Array<ByteArray>
        val ctr = longArrayOf(0, 0)

        init {
            val ks = LibreTag.hmac(usbKey, "LT3-bcon-k".toByteArray(), tagNonce, appNonce)
            kd = arrayOf(LibreTag.hmac(ks, "LT3-bcon-a2t".toByteArray()), LibreTag.hmac(ks, "LT3-bcon-t2a".toByteArray()))
        }

        private fun mac(d: Int, c: Long, ct: ByteArray) =
            LibreTag.hmac(kd[d].copyOfRange(16, 32), LibreTag.u32(c), ct).copyOf(MAC_LEN)

        private fun iv(c: Long) = LibreTag.u32(c) + ByteArray(4)

        /** A DATA frame: 0x10 || ct || mac. Advances the counter of [d]. */
        fun seal(d: Int, pt: ByteArray): ByteArray {
            require(pt.isNotEmpty())
            val c = ctr[d]
            val ct = LibreTag.ctr(kd[d].copyOf(16), iv(c), pt)
            ctr[d] = (c + 1) and 0xFFFFFFFFL
            return byteArrayOf(DATA.toByte()) + ct + mac(d, c, ct)
        }

        /** The plaintext of the next frame of [d], or null (the connection ends). */
        fun open(d: Int, f: ByteArray): ByteArray? {
            if (f.size < 2 + MAC_LEN || f[0] != DATA.toByte()) return null
            val c = ctr[d]
            val ct = f.copyOfRange(1, f.size - MAC_LEN)
            if (!MessageDigest.isEqual(f.copyOfRange(f.size - MAC_LEN, f.size), mac(d, c, ct))) return null
            ctr[d] = (c + 1) and 0xFFFFFFFFL
            return LibreTag.ctr(kd[d].copyOf(16), iv(c), ct)
        }

        /** [bytes] as DATA frames for an ATT MTU */
        fun frames(bytes: ByteArray, mtu: Int): List<ByteArray> {
            val n = chunk(mtu)
            return (bytes.indices step n).map { seal(A2T, bytes.copyOfRange(it, minOf(bytes.size, it + n))) }
        }
    }
}
