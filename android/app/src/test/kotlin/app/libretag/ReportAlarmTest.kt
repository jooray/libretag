package app.libretag

import app.libretag.data.Position
import app.libretag.data.Tracker
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ReportAlarmTest {
    private val now = 1_800_000_000_000L
    private val min = 60_000L

    private fun tag(agoMin: Long, everyMin: Int = 60, nextInS: Long = everyMin * 60L) = Tracker(name = "Car", keyHex = "00".repeat(32), intervalMin = everyMin, lastN = 1,
        positions = listOf(Position(fixTime = 0, receivedAt = now - agoMin * min, hasFix = true, lat = 48.70, lon = 21.25, altM = 0, battery = 80,
            mode = "IDLE", hops = null, snrDb = 0.0, n = 1, nextInS = nextInS)))

    @Test fun beforeTheNextReport() {
        assertEquals(now + 30 * min - ReportAlarm.AHEAD_MS, ReportAlarm.nextAt(listOf(tag(30)), now))
    }

    @Test fun oneLostReportDoesNotEndTheAlarms() {
        assertEquals(now + 50 * min - ReportAlarm.AHEAD_MS, ReportAlarm.nextAt(listOf(tag(70)), now))
        // a tag gone for days no longer wakes the phone
        assertNull(ReportAlarm.nextAt(listOf(tag(60 * 50)), now))
    }

    @Test fun aLateTagThatReportsOftenWakesThePhoneRarely() {
        val at = ReportAlarm.nextAt(listOf(tag(60, everyMin = 2)), now)!!
        assertTrue(at - now > 5 * min)
        assertTrue(at - now <= ReportAlarm.LATE_STEP_MS + 2 * min)
    }
}
