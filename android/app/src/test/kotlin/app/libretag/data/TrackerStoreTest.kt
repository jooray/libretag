package app.libretag.data

import app.libretag.keys.OwnerChain
import app.libretag.keys.TagWindow
import app.libretag.proto.Keys
import app.libretag.proto.LibreTag
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class TrackerStoreTest {
    private val now = 1_800_000_000_000L
    private fun pos(n: Long, lat: Double = 48.70) = Position(fixTime = 0, receivedAt = now + n * 1000, hasFix = true, lat = lat, lon = 21.25, altM = 0,
        battery = 80, mode = "IDLE", hops = null, snrDb = 0.0, via = "nostr", n = n)

    @Test fun historyBeforeANewKeyDoesNotMeetTheNewCounters() {
        val keys = Keys(ByteArray(32) { (it * 5 + 1).toByte() })
        val t = Tracker(name = "Car", keyHex = "00".repeat(32), lastN = 2999, positions = (2000L..2999L).map { pos(it) },
            wifiFixes = mapOf(2001L to WifiFixRec(48.70, 21.25, 30.0, 70.0, now, "beacondb")), silentAlerted = true,
            pending = PendingCommand(3, "", "00", kind = "INTERVAL")).rekeyed("11".repeat(32))
        assertEquals(1000, t.positions.size)
        assertTrue(t.positions.all { it.n < -1 })
        assertEquals((2000L..2999L).map { now + it * 1000 }, t.positions.map { it.receivedAt })
        assertEquals("beacondb", t.wifiFixes[t.positions[1].n]?.service)
        assertEquals(1, t.wifiFixes.size)
        assertEquals(-1L, t.lastN)
        assertNull(t.pending)
        assertFalse(t.silentAlerted)
        // the first report with the new key is opened and is the newest one
        val pt = ByteArray(LibreTag.REPORT_PT_LEN).also { it[0] = LibreTag.TYPE_REPORT.toByte(); it[3] = 80 }
        val w = TagWindow(OwnerChain(keys), t.lastN, t.positions.filter { !it.approx }.map { it.n }.filter { it >= 0 })
        assertNotNull(w.tryOpen(keys.sealReport(1, 0, pt)))
        val m = ReportMerge.merge(t.positions, pos(1, lat = 48.71), TrackerStore.MAX_HISTORY)
        assertEquals(1L, m.last().n)
        assertEquals(1000, m.size)
        // re-keyed once more, the numbers stay apart
        val again = t.copy(positions = m, lastN = 1).rekeyed("22".repeat(32))
        assertEquals(1000, again.positions.map { it.n }.toSet().size)
        assertTrue(again.positions.all { it.n < -1 })
    }

    @Test fun unreadableListIsKeptOnce() {
        val kept = mutableMapOf<String, String>()
        fun slot(raw: String?) = TrackerStore.badSlot(kept.keys, raw) { kept[it] }
        assertNull(slot(null)); assertNull(slot(""))
        assertEquals(TrackerStore.BAD, slot("[{"))
        kept[TrackerStore.BAD] = "[{"
        assertNull(slot("[{"))
        assertEquals(TrackerStore.BAD + "1", slot("[{{"))
    }
}
