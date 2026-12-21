package app.libretag.ble

import app.libretag.data.BleSightRec
import app.libretag.data.Tracker

/**
 * A console advert of one of our tags, heard by this phone (docs/design/tag-diagnosis.md 4.1):
 * kept as [Tracker.bleSight]. A new salt is a new console window; a window the app did not ask
 * for (no BLE_CONSOLE pending or confirmed in the last 15 min) means the tag restarted within the
 * last 3 minutes nearby, and its time goes to [Tracker.bleBoots]. Pure, unit tested.
 */
object BleBoots {
    const val OWN_WINDOW_MS = 15 * 60_000L
    const val HERE_WINDOW_MS = 15 * 60_000L
    /** Max duration of one tag console advertising window (~3 min; a sighting with the same salt later is a replay). */
    const val WINDOW_MAX_MS = 5 * 60_000L
    const val KEEP = 6
    const val KEEP_SALTS = 16
    /** a sighting is rewritten at most this often while the same window lasts */
    const val REFRESH_MS = 60_000L

    /** The app asked for this window: a BLE_CONSOLE command pending, or confirmed in the last 15 min. */
    fun ownWindow(t: Tracker, now: Long): Boolean {
        val p = t.pending
        if (p != null && p.kind == "BLE_CONSOLE" && (p.queuedAt == 0L || now - p.queuedAt < 24 * 3600_000L)) return true
        val l = t.lastCommand ?: return false
        return l.kind == "BLE_CONSOLE" && !l.refused && now - l.confirmedAt in 0..OWN_WINDOW_MS
    }

    /** [kind] "console" or "here"; [saltHex] the advert's salt; [asked]: the phone's wake advert asked for this window. The same tracker when nothing changes. */
    fun onAdvert(t: Tracker, kind: String, saltHex: String, rssi: Int, now: Long, asked: Boolean = false): Tracker {
        val prev = t.bleSight
        val sameSalt = prev != null && prev.salt == saltHex && prev.kind == kind
        val staleSameSalt = sameSalt && now - prev!!.firstAt > WINDOW_MAX_MS
        val newWindow = !sameSalt || staleSameSalt
        // Replay protection (Audit 2.4): a previously seen salt re-appearing after its window ended
        // (or after another salt) must never refresh bleSight or suppress SILENT.
        if (newWindow && saltHex.isNotEmpty() && saltHex in t.bleSeenSalts) return t
        if (!newWindow && now - prev!!.at < REFRESH_MS) return t
        val askedHere = asked || (t.hereAskAt != null && now - t.hereAskAt in 0..HERE_WINDOW_MS)
        val unasked = if (newWindow) {
            when (kind) {
                "console" -> !asked && !ownWindow(t, now)
                "here" -> !askedHere
                else -> true
            }
        } else {
            // Preserve unasked across the 60 s refresh of the same window (Audit 2.4)!
            prev!!.unasked
        }
        val sight = BleSightRec(now, kind, rssi, salt = saltHex, unasked = unasked, firstAt = if (newWindow) now else prev!!.firstAt)
        val boots = if (newWindow && kind == "console" && unasked) (t.bleBoots + now).takeLast(KEEP) else t.bleBoots
        val salts = if (saltHex.isNotEmpty() && saltHex !in t.bleSeenSalts) (t.bleSeenSalts + saltHex).takeLast(KEEP_SALTS) else t.bleSeenSalts
        return t.copy(bleSight = sight, bleBoots = boots, bleSeenSalts = salts,
            // the tag answered "Check if it's here"
            hereAskAt = if (newWindow) null else t.hereAskAt, notHereAt = if (newWindow) null else t.notHereAt)
    }

    /** "Check if it's here" ran out: not seen by the expected wake-up + 2 min. */
    fun notHere(t: Tracker, now: Long): Boolean {
        val ask = t.hereAskAt ?: return false
        if (now < ask + NOT_HERE_GRACE_MS) return false
        return t.bleSight?.let { it.at >= ask - 5 * 60_000L } != true
    }

    const val NOT_HERE_GRACE_MS = 2 * 60_000L
}
