package app.libretag.data

import app.libretag.data.SilentNotify.Out
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class SilentNotifyTest {
    private val now = 1_800_000_000_000L
    private val h = 3_600_000L
    private val silent = TagStatus(StatusKind.SILENT, now - 3 * h, null)
    private fun d(c: Diagnosis.Cause) = Diagnosis.Result(c, Diagnosis.Confidence.HIGH)

    @Test fun decisions() {
        assertEquals(Out.POST, SilentNotify.decide(false, true, silent, null))
        assertEquals(Out.POST, SilentNotify.decide(false, true, silent, d(Diagnosis.Cause.UNKNOWN)))
        assertEquals(Out.NONE, SilentNotify.decide(true, true, silent, d(Diagnosis.Cause.UNKNOWN)))
        assertEquals(Out.NONE, SilentNotify.decide(false, false, silent, null))
        // the phone was blind: held, posted later
        assertEquals(Out.HOLD, SilentNotify.decide(false, true, silent, d(Diagnosis.Cause.PHONE_OFFLINE)))
        assertEquals(Out.HOLD, SilentNotify.decide(false, true, silent, d(Diagnosis.Cause.JUST_BACK)))
        // evidence arrived after a post: taken back
        assertEquals(Out.CANCEL, SilentNotify.decide(true, true, silent, d(Diagnosis.Cause.WITH_YOU)))
        assertEquals(Out.CANCEL, SilentNotify.decide(true, true, silent, d(Diagnosis.Cause.BOOTLOADER)))
        assertEquals(Out.NONE, SilentNotify.decide(false, true, silent, d(Diagnosis.Cause.BOOTLOADER)))
        // not silent: nothing
        assertEquals(Out.NONE, SilentNotify.decide(false, true, silent.copy(kind = StatusKind.OK), null))
    }

    @Test fun waitsAsLongAsTheOwnerSet() {
        val unknown = d(Diagnosis.Cause.UNKNOWN)
        assertEquals(Out.NONE, SilentNotify.decide(false, true, silent, unknown, due = false))
        assertEquals(Out.POST, SilentNotify.decide(false, true, silent, unknown, due = true))
        // evidence takes a posted one back whatever the waiting time
        assertEquals(Out.CANCEL, SilentNotify.decide(true, true, silent, d(Diagnosis.Cause.WITH_YOU), due = false))

        val t = Tracker(name = "Keys", keyHex = "00", intervalMin = 60,
            positions = listOf(Position(fixTime = 0, receivedAt = now, hasFix = true, lat = 48.70, lon = 21.25, altM = 0, battery = 80,
                mode = "IDLE", hops = null, snrDb = 0.0, n = 1, nextInS = 3600L)))
        val silentAt = Status.silentAt(t, now)!!
        assertTrue(silentAt < now + 12 * h)
        assertEquals(now + 72 * h, SilentNotify.dueAt(t, now))
        fun after(hours: Int) = t.copy(alerts = t.alerts.copy(silentAfterH = hours))
        assertEquals(silentAt, SilentNotify.dueAt(after(0), now))
        assertEquals(now + 12 * h, SilentNotify.dueAt(after(12), now))
        // a guarded tag does not wait
        val g = t.copy(guardLat = 48.70, guardLon = 21.25)
        assertEquals(Status.silentAt(g, now), SilentNotify.dueAt(g, now))
        // never before the tag counts as silent
        val daily = after(12).copy(positions = t.positions.map { it.copy(nextInS = 86_400L) })
        assertEquals(Status.silentAt(daily, now), SilentNotify.dueAt(daily, now))
        assertNull(SilentNotify.dueAt(t.copy(positions = emptyList()), now))
    }

    @Test fun restartOncePerEpisode() {
        val t = Tracker(name = "Car", keyHex = "00", bleBoots = listOf(now - 40 * 60_000L, now - 20 * 60_000L, now - 5 * 60_000L))
        val start = SilentNotify.restartNotice(t, now)!!
        assertNull(SilentNotify.restartNotice(t.copy(restartNotified = start), now))
        // 6 h later a new episode
        val later = now + 7 * h
        val t2 = t.copy(restartNotified = start, bleBoots = listOf(later - 30 * 60_000L, later - 15 * 60_000L, later - 60_000L))
        assertTrue(SilentNotify.restartNotice(t2, later) != null)
    }

    @Test fun updateNoticeAfter30Min() {
        val t = Tracker(name = "Car", keyHex = "00", dfuStartedAt = now - 40 * 60_000L)
        val d = d(Diagnosis.Cause.UPDATE_UNFINISHED)
        assertTrue(SilentNotify.updateNotice(t, d, now))
        assertFalse(SilentNotify.updateNotice(t.copy(dfuNotified = true), d, now))
        assertFalse(SilentNotify.updateNotice(t.copy(dfuStartedAt = now - 10 * 60_000L), d, now))
    }

    @Test fun blindNoticeOnlyWithAGuardedTag() {
        val guarded = Tracker(name = "Car", keyHex = "00", guardLat = 48.70, guardLon = 21.25)
        val c = DiagContext(pathUpSince = null, blindFrom = now - 3 * h)
        assertTrue(SilentNotify.blindNotice(listOf(guarded), c, now, 0))
        assertFalse(SilentNotify.blindNotice(listOf(guarded), c, now, now - 3 * h))
        assertFalse(SilentNotify.blindNotice(listOf(guarded.copy(guardLat = null)), c, now, 0))
        assertFalse(SilentNotify.blindNotice(listOf(guarded), c.copy(blindFrom = now - h), now, 0))
    }
}
