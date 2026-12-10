package app.libretag.data

import app.libretag.keys.OwnerChain
import app.libretag.keys.TagWindow
import app.libretag.nostr.Announcement
import app.libretag.proto.Keys
import app.libretag.proto.LibreTag
import app.libretag.proto.QuietMesh
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Test

/** The app's quiet mesh rules (SPEC.md 3.2, the contract's App section): ACK choice, hygiene, silence, notices. */
class QuietPlanTest {
    private val now = 1_800_000_000_000L
    private val min = 60_000L
    private val h = 3600_000L

    private fun pos(n: Long, agoMs: Long, j: Int = 9, via: String = "nostr", fix: Boolean = true, lat: Double = 48.70, lon: Double = 21.25,
                    mode: String = "IDLE", nextInS: Long? = 3 * 3600L, cmdAck: Boolean = false, cmdSeq: Int = 0, lowBatt: Boolean = false,
                    battery: Int? = 80, nodeDirect: Boolean = false, boot: Boolean = false, anchorDelta: Int = 0) = Position(
        fixTime = 0, receivedAt = now - agoMs, hasFix = fix, lat = lat, lon = lon, altM = 0, battery = battery, mode = mode,
        hops = null, snrDb = 0.0, via = via, n = n, haccM = 6, nextInS = nextInS, j = j, cmdAck = cmdAck, cmdSeq = cmdSeq,
        lowBatt = lowBatt, nodeDirect = nodeDirect, boot = boot, anchorDelta = anchorDelta)

    private fun tag(vararg p: Position, ack: AckRec? = null) = Tracker(name = "Car", keyHex = "00", positions = p.toList(),
        lastN = p.maxOf { it.n }, intervalMin = 60, reportEvery = 3, lastAck = ack)

    // ---------------------------------------------------------------- ACK sender

    @Test fun ackChoice() {
        fun c(newest: Boolean = true, approx: Boolean = false, cmd: Boolean = true, j: Int = 9, node: Boolean = false, direct: Boolean = false,
              meta: Boolean = true, zero: Boolean = true, age: Long = 2_000) =
            QuietPlan.ackChoice(newest, approx, cmd, j, node, direct, meta, zero, age)
        assertEquals(QuietPlan.AckWay.NOSTR, c().way)
        assertEquals(QuietMesh.Form.NEAR, c().form)
        assertEquals(QuietMesh.Form.BOTH, c(j = 0).form)
        assertEquals(QuietMesh.Form.BOTH, c(j = 10).form)
        assertEquals(QuietMesh.Form.ROUTED, c(j = 11).form)
        // from the own node only for a copy it heard directly and only with rx_meta, near form, zero-hop
        assertEquals(QuietPlan.AckWay.NODE, c(node = true, direct = true).way)
        assertEquals(QuietMesh.Form.NEAR, c(node = true, direct = true, j = 0).form)
        assertEquals(QuietPlan.AckWay.SKIP, c(node = true, direct = true, meta = false).way)
        assertEquals(QuietPlan.AckWay.SKIP, c(node = true, direct = true, zero = false).way)
        assertEquals(QuietPlan.AckWay.SKIP, c(node = true, direct = false).way) // waits for a relay copy
        assertEquals(QuietPlan.AckWay.SKIP, c(node = true, direct = true, j = 11).way) // never a path from the node
        // late: timed; older, approximate, view-only: none
        assertEquals(QuietPlan.AckWay.TIMED, c(age = 40_000).way)
        assertEquals(QuietPlan.AckWay.SKIP, c(newest = false).way)
        assertEquals(QuietPlan.AckWay.SKIP, c(approx = true).way)
        assertEquals(QuietPlan.AckWay.SKIP, c(cmd = false).way)
    }

    @Test fun more() {
        assertTrue(QuietPlan.more(pending = true, screenOpen = false, notifiedAt = null, now = now))
        assertTrue(QuietPlan.more(false, true, null, now))
        assertTrue(QuietPlan.more(false, false, now - 20_000, now))
        assertFalse(QuietPlan.more(false, false, now - 31_000, now))
    }

    @Test fun timedAcksTwoNearOneRouted() {
        val g = CheckPlan(100, now - 30 * min, 60, listOf(1200L, 4800L, 8400L))
        val g2 = CheckPlan(101, now - 10 * min, 60, listOf(3600L, 7200L))
        val near = QuietPlan.timedAckSlots(listOf(g, g2), QuietMesh.Form.NEAR, now)
        assertEquals(listOf(100L to 2, 100L to 3, 101L to 1, 101L to 2), near.map { it.first.n to it.second })
        assertEquals(listOf(100L to 2, 101L to 1), QuietPlan.timedAckSlots(listOf(g, g2), QuietMesh.Form.ROUTED, now).map { it.first.n to it.second })
        // P2.11: timed ACKs past 25 h - 60 s from anchor t0 are dropped
        val stale = CheckPlan(90, now - 25 * h, 60, listOf(25 * 3600L + 600L, 26 * 3600L))
        assertTrue(QuietPlan.timedAckSlots(listOf(stale), QuietMesh.Form.NEAR, now).isEmpty())
    }

    @Test fun keepAnchorBitAndHonestCandidateSchedule() {
        val grid = CheckPlan(100, now - 2 * h, 60, listOf(3 * 3600L, 4 * 3600L), vias = listOf("aabbccdd"))
        val cand = CheckPlan(101, now - h, 60, listOf(2 * 3600L), vias = listOf("11223344"))
        val prev = pos(100, h, j = 0, lat = 48.7000)
        val cur = pos(101, 0, j = 9, lat = 48.7001)
        val t = tag(prev, cur).copy(anchor = AnchorState(a = grid, cands = emptyList(), lastN = 100, known = true))
        assertTrue(QuietPlan.shouldKeepAnchor(t, 9, cur, now))
        // LT3: no firmware gate any more, every LT3 tag takes the bit
        assertTrue(QuietPlan.shouldKeepAnchor(t.copy(firmware = null), 9, cur, now))
        assertTrue(QuietPlan.shouldKeepAnchor(t, QuietMesh.J_ROUTED, cur.copy(j = QuietMesh.J_ROUTED), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 0, cur.copy(j = 0), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 10, cur.copy(j = 10), now))
        // the tag says it floods without an ACK, or its grid runs an old config: move the anchor
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(mustFlood = true), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(schedMismatch = true), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(boot = true), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t.copy(anchor = t.anchor.copy(a = grid.copy(t0 = now - 7 * h))), 9, cur, now))
        assertFalse(QuietPlan.shouldKeepAnchor(t.copy(anchor = t.anchor.copy(a = grid.copy(vias = emptyList()))), 9, cur, now))
        assertFalse(QuietPlan.shouldKeepAnchor(t.copy(anchor = t.anchor.copy(known = false)), 9, cur, now))
        assertFalse(QuietPlan.shouldKeepAnchor(t.copy(anchor = t.anchor.copy(a = null)), 9, cur, now))
        // never on CMD_ACK, a non-IDLE mode, or when a 24 h next_in would push the anchor past 20 h
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(cmdAck = true), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(mode = "TRACK"), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(mode = "LOST"), now))
        assertFalse(QuietPlan.shouldKeepAnchor(t, 9, cur.copy(nextInS = 24 * 3600), now))
        // Audit 2.1 C & D: refreshAnchorVias switches viaN and vias atomically to the latest hello (matching sk_n) without moving n or t0
        val refreshed = QuietPlan.refreshAnchorVias(t.anchor, 101L, "deadbeef")
        assertEquals(100L, refreshed.a?.n)
        assertEquals(101L, refreshed.a?.signingN)
        assertEquals(listOf("deadbeef"), refreshed.a?.vias)
        val sameN = QuietPlan.refreshAnchorVias(refreshed, 101L, "cafebabe")
        assertEquals(listOf("deadbeef", "cafebabe"), sameN.a?.vias)
        // Honest schedule display: with an unconfirmed candidate, checkPlan is null & scheduleUnknown is true, while sendGrids still keeps both
        val ambig = t.copy(anchor = AnchorState(a = grid, cands = listOf(cand), lastN = 101, known = true))
        assertNull(Status.checkPlan(ambig, now))
        assertTrue(Status.scheduleUnknown(ambig, now))
        assertEquals(listOf(100L, 101L), Status.sendGrids(ambig, now).map { it.n })
        assertNotNull(Status.checkPlan(t, now))
        assertFalse(Status.scheduleUnknown(t, now))
        // the shown schedule expires once the announced report is overdue by more than half an interval
        // (a missed flood may have moved the anchor); sends (BLE beacon, scan wake-ups) keep the grid
        val nextAt = Status.nextAt(t, now)!!
        assertNotNull(Status.checkPlan(t, nextAt + 30 * min))
        assertNull(Status.checkPlan(t, nextAt + 30 * min + 1))
        assertTrue(Status.scheduleUnknown(t, nextAt + 30 * min + 1))
        assertNotNull(Status.gridPlan(t, nextAt + 30 * min + 1))

        // Post-report ordering: after a live ACK puts n=22 in cands, report n=23 with anchor_delta 1 confirms it
        // before KEEP_ANCHOR is decided, so KEEP_ANCHOR is possible right away (no candidate churn)
        val gridFn = { gn: Long, gt: Long -> CheckPlan(gn, gt, 60, listOf(3600L)) }
        val anc = AnchorState(a = CheckPlan(10, now - 13 * h, 60, listOf(3600L), vias = listOf("aa")),
            cands = listOf(CheckPlan(22, now - h, 60, listOf(3600L), vias = listOf("bb"))), lastN = 22, known = true)
        val post23 = QuietPlan.anchorAfter(anc, 23, 9, now, anchorDelta = 1, liveAck = false, schedMismatch = false, x = "cc", grid = gridFn)
        assertEquals(22L, post23.a?.n)
        assertTrue(post23.cands.isEmpty())
        assertTrue(QuietPlan.shouldKeepAnchor(t.copy(anchor = post23), 9, cur.copy(n = 23), now))
        // anchor_delta naming a report the app never got: unknown, KEEP_ANCHOR off so the live ACK re-anchors
        val postGap = QuietPlan.anchorAfter(post23, 26, 9, now + 3 * h, anchorDelta = 2, liveAck = false, schedMismatch = false, x = "dd", grid = gridFn)
        assertFalse(postGap.known)
        assertFalse(QuietPlan.shouldKeepAnchor(t.copy(anchor = postGap), 9, cur.copy(n = 26), now + 3 * h))
        // after a gap anchor_delta still names the grid exactly: A stays 22, known
        val postGap2 = QuietPlan.anchorAfter(post23, 26, 9, now + 3 * h, anchorDelta = 4, liveAck = false, schedMismatch = false, x = "dd", grid = gridFn)
        assertEquals(22L, postGap2.a?.n)
        assertTrue(postGap2.known)
        // SCHED_MISMATCH: unknown whatever anchor_delta says
        assertFalse(QuietPlan.anchorAfter(post23, 24, 9, now + h, anchorDelta = 2, liveAck = false, schedMismatch = true, x = null, grid = gridFn).known)
    }

    /** LT3: an anchor_delta past the anchor's own memory finds its t0 among the reports the app kept. */
    @Test fun anchorDeltaReachesThePositionsKept() {
        val gridFn = { gn: Long, gt: Long -> CheckPlan(gn, gt, 60, listOf(3600L)) }
        val ps = listOf(pos(50, 60 * h, j = 9), pos(51, 57 * h, j = 9, via = "usb"), pos(52, 54 * h, j = 9).copy(approxUntil = now))
        val seen = QuietPlan.seenOf(ps)
        assertEquals(mapOf(50L to now - 60 * h), seen)
        val s = AnchorState(lastN = 99, seen = mapOf(99L to now - h))
        val a = QuietPlan.anchorAfter(s, 100, 9, now, anchorDelta = 50, liveAck = false, schedMismatch = false, x = "ee", seen = seen, grid = gridFn)
        assertEquals(50L to now - 60 * h, a.a?.let { it.n to it.t0 })
        assertTrue(a.known)
        // without the positions: unknown
        assertFalse(QuietPlan.anchorAfter(s, 100, 9, now, 50, false, false, "ee", grid = gridFn).known)
    }

    /** LT3 config sync: sched_cfg, check_s and ack_patience of a report. */
    @Test fun configFromReport() {
        val p = pos(5, 0)
        assertNull(QuietPlan.configFromReport(p))
        val c = QuietPlan.configFromReport(p.copy(schedIntervalMin = 30, schedReportEvery = 4, checkS = 45, ackPatience = 2))!!
        assertEquals(QuietPlan.ReportConfig(30, 4, 45, true), c)
        assertEquals(QuietPlan.ReportConfig(60, 1, null, null), QuietPlan.configFromReport(p.copy(schedIntervalMin = 60, schedReportEvery = 0)))
        assertEquals(false, QuietPlan.configFromReport(p.copy(schedIntervalMin = 60, schedReportEvery = 1, ackPatience = 1))?.reportAtOnce)
        // a shared tag knows its interval once a report states it
        val shared = tag(p).copy(sharedBy = "x", sharedControl = true)
        assertFalse(shared.intervalKnown)
        assertTrue(shared.copy(positions = listOf(p.copy(schedIntervalMin = 60, schedReportEvery = 1))).intervalKnown)
    }

    // ---------------------------------------------------------------- hygiene (P12)

    /** R5: an old report with a matching number does not confirm. */
    @Test fun oldReportDoesNotConfirm() {
        val body = app.libretag.proto.Command.buzz(0x35, 5)
        val p = PendingCommand(0x35, "beep", LibreTag.bytesToHex(body.encode()), kind = "BEEP", queuedAtN = 40)
        val fp = body.fp()
        assertFalse(QuietPlan.confirms(p, 40, newest = true, cmdAck = true, cmdSeq = 0x35, cmdFp = fp))   // queued after it
        assertFalse(QuietPlan.confirms(p, 39, newest = false, cmdAck = true, cmdSeq = 0x35, cmdFp = fp))  // late copy
        assertTrue(QuietPlan.confirms(p, 41, newest = true, cmdAck = true, cmdSeq = 0x35, cmdFp = fp))
        assertFalse(QuietPlan.confirms(p, 41, newest = true, cmdAck = false, cmdSeq = 0x35, cmdFp = fp))
        // LT3: all 8 bits of cmd_seq count (the low nibble alone no longer confirms)
        assertFalse(QuietPlan.confirms(p, 41, newest = true, cmdAck = true, cmdSeq = 0x05, cmdFp = fp))
        assertFalse(QuietPlan.confirms(p, 41, newest = true, cmdAck = true, cmdSeq = 0x36, cmdFp = fp))
        // P1.6: delayed report whose radio time precedes queuedAt by more than 15 s must not confirm
        val timed = p.copy(queuedAt = 1_000_000L)
        assertFalse(QuietPlan.confirms(timed, 41, true, true, 0x35, fp, receivedAtMs = 980_000L))
        assertTrue(QuietPlan.confirms(timed, 41, true, true, 0x35, fp, receivedAtMs = 990_000L))
        assertTrue(QuietPlan.confirms(timed, 41, true, true, 0x35, fp, receivedAtMs = 1_005_000L))
    }

    /** LT3 cmd_fp: two clients that picked the same cmd_seq for different commands; only the fingerprint tells them apart. */
    @Test fun cmdFpTellsSameSeqApart() {
        val lost = app.libretag.proto.Command.setMode(0x45, app.libretag.proto.Mode.LOST)
        val track = app.libretag.proto.Command.setMode(0x45, app.libretag.proto.Mode.TRACK, 120, 60)
        assertNotEquals(lost.fp(), track.fp())
        val clientBLost = PendingCommand(0x45, "lost", LibreTag.bytesToHex(lost.encode()), kind = "LOST", queuedAt = 1_000_000L, queuedAtN = 40)
        assertEquals(lost.fp(), QuietPlan.pendingFp(clientBLost))
        // the tag ran client A's TRACK: same seq, other fingerprint, not confirmed
        assertFalse(QuietPlan.confirms(clientBLost, 41, newest = true, cmdAck = true, cmdSeq = 0x45, cmdFp = track.fp(), receivedAtMs = 1_005_000L))
        assertTrue(QuietPlan.confirms(clientBLost, 41, newest = true, cmdAck = true, cmdSeq = 0x45, cmdFp = lost.fp(), receivedAtMs = 1_005_000L))
        // a pending command without a readable body never confirms
        assertNull(QuietPlan.pendingFp(clientBLost.copy(body = "")))
        assertFalse(QuietPlan.confirms(clientBLost.copy(body = ""), 41, true, true, 0x45, lost.fp(), 1_005_000L))
        // the fingerprint is SHA-256("LT3-cfp" || pt)[0] (lt2.json `commands`)
        val v = kotlinx.serialization.json.Json.parseToJsonElement(java.io.File("../../host/tests/vectors/lt2.json").readText())
        for (c in (v as kotlinx.serialization.json.JsonObject)["commands"]!!.let { it as kotlinx.serialization.json.JsonArray }) {
            val o = c as kotlinx.serialization.json.JsonObject
            val pt = LibreTag.hexToBytes((o["pt"] as kotlinx.serialization.json.JsonPrimitive).content)!!
            assertEquals((o["fp"] as kotlinx.serialization.json.JsonPrimitive).content.toInt(), LibreTag.commandFp(pt))
        }
    }

    /** R6: a restored device does not reuse the tag's last cmd_seq (nor its own previous one). */
    @Test fun restoredDeviceDoesNotReuseTheTagsSeq() {
        val r = java.util.Random(7)
        repeat(500) {
            // a restored phone counts from 0; the tag's newest report says it last ran seq 0x31
            val s = QuietPlan.pickSeq(tagSeq = 0x31, prevSeq = 0) { r.nextInt(it) }
            assertTrue(s in 1..255)
            assertNotEquals(0x31, s)
            val s2 = QuietPlan.pickSeq(tagSeq = 0x31, prevSeq = s) { r.nextInt(it) }
            assertNotEquals(s, s2)
            assertNotEquals(0x31, s2)
        }
        // LT3: only the full 8 bits are avoided, so a seq with the same low nibble is fine
        assertEquals(0x11, QuietPlan.pickSeq(0x01, 0) { 0x10 })
        // a degenerate random source still ends with a valid choice
        assertNotEquals(1, QuietPlan.pickSeq(1, 0) { 0 })
    }

    /** R7: an expired Beep posts one notice: expiry is a lifetime check, the notice latch is the command's seq. */
    @Test fun expiredBeepEndsOnce() {
        val p = PendingCommand(9, "beep", "", kind = "BEEP", queuedAt = now - 2 * h, expiresAt = now - h)
        assertTrue(QuietPlan.expired(p, now))
        assertFalse(QuietPlan.expired(p.copy(expiresAt = now + 1), now))
        assertFalse(QuietPlan.expired(p.copy(expiresAt = 0), now))
        assertEquals(3600L, app.libretag.CommandKind.BEEP.mailboxTtlS)
        assertEquals(4 * 3600L, app.libretag.CommandKind.BLE_CONSOLE.mailboxTtlS)
        assertEquals(48 * 3600L, app.libretag.CommandKind.LOST.mailboxTtlS)
        assertEquals(12 * 3600L, app.libretag.CommandKind.BLE_SCAN.mailboxTtlS)
    }

    /** P8: a relay copy then a node copy: the second is a second sighting, offered once; the first never opens again. */
    @Test fun secondSightingOnce() {
        val keys = Keys(ByteArray(32) { it.toByte() })
        val pt = ByteArray(LibreTag.REPORT_PT_LEN).also { it[0] = LibreTag.TYPE_REPORT.toByte() }
        val n = 300L
        val relayCopy = keys.sealReport(n, 0, pt)
        val nodeCopy = keys.sealReport(n, QuietMesh.J_NEAR, pt)
        var clock = now
        val w = TagWindow(OwnerChain(keys), n - 1).also { it.now = { clock } }
        assertEquals(n to 0, w.tryOpen(relayCopy)?.let { it.first to it.second })
        assertNull(w.tryOpen(nodeCopy))          // not a new report
        assertNull(w.tryOpen(relayCopy))
        assertEquals(n to QuietMesh.J_NEAR, w.trySecond(nodeCopy)?.let { it.first to it.second })
        clock += TagWindow.SECOND_MS + 1
        assertNull(w.trySecond(nodeCopy))        // only within 120 s
    }

    // ---------------------------------------------------------------- anchor in the app

    @Test fun anchorKeepsGridsAndVias() {
        var built = 0
        val grid = { n: Long, t0: Long -> built++; CheckPlan(n, t0, 60, listOf(3600L)) }
        var a = QuietPlan.anchorAfter(AnchorState(), 100, 0, 0, anchorDelta = 0, liveAck = false, schedMismatch = false, x = "aa", grid = grid)
        assertEquals(100L, a.a?.n); assertEquals(listOf("aa"), a.a?.vias)
        a = QuietPlan.anchorAfter(a, 101, 9, 3 * h, 1, liveAck = true, schedMismatch = false, x = "bb", grid = grid)
        assertEquals(listOf(101L), a.cands.map { it.n })
        a = QuietPlan.anchorAfter(a, 102, 9, 6 * h, anchorDelta = 1, liveAck = true, schedMismatch = false, x = "cc", grid = grid)
        assertEquals(101L, a.a?.n); assertEquals(listOf("bb"), a.a?.vias)
        assertEquals(3, built) // the existing grid of 101 was kept, not built again
        assertEquals(101L, QuietPlan.confirmed(a, 101).a?.n)
    }

    @Test fun liveAckOnTheSecondSightingAddsTheCandidateAtTheFirstCopy() {
        val grid = { n: Long, t0: Long -> CheckPlan(n, t0, 60, listOf(3600L)) }
        var a = QuietPlan.anchorAfter(AnchorState(), 100, 0, 0, anchorDelta = 0, liveAck = false, schedMismatch = false, x = "aa", grid = grid)
        // hello 101 from the node without rx_meta: no ACK, no candidate
        a = QuietPlan.anchorAfter(a, 101, 9, 3 * h, 1, liveAck = false, schedMismatch = false, x = "bb", grid = grid)
        assertTrue(a.cands.isEmpty())
        // its relay copy 2 s later gets the live ACK entry: the tag anchors on the hello's time
        a = QuietPlan.liveAckOnSecond(a, 101, 9, 3 * h + 2_000, anchorDelta = 1, schedMismatch = false, grid = grid)
        assertEquals(listOf(101L to 3 * h), a.cands.map { it.n to it.t0 })
        assertEquals(100L, a.a?.n)
        // an older report changes nothing
        assertEquals(a, QuietPlan.liveAckOnSecond(a, 99, 9, 4 * h, anchorDelta = 0, schedMismatch = false, grid = grid))
    }

    @Test fun foreignAckNoteIsALiveNoteForAnotherEntry() {
        val own = { e: String -> e == "aaaa" }
        assertTrue(QuietPlan.foreignAckNote(listOf(listOf("ack", "1"), listOf("y", "x"), listOf("e", "bbbb")), own))
        assertTrue(QuietPlan.foreignAckNote(listOf(listOf("ack", "2"), listOf("y", "x"), listOf("e", "bbbb"), listOf("via", "v")), own))
        assertFalse(QuietPlan.foreignAckNote(listOf(listOf("ack", "1"), listOf("y", "x"), listOf("e", "aaaa")), own))
        // a timed ACK (sent at a slot) never moves the anchor
        assertFalse(QuietPlan.foreignAckNote(listOf(listOf("ack", "1"), listOf("y", "x"), listOf("e", "bbbb"), listOf("at", "123")), own))
        // a claim is no ACK note
        assertFalse(QuietPlan.foreignAckNote(listOf(listOf("y", "x"), listOf("hops", "1")), own))
        // without e it cannot be shown to be ours: it counts as re-anchoring
        assertTrue(QuietPlan.foreignAckNote(listOf(listOf("ack", "1"), listOf("y", "x")), own))
    }

    /** Formal model `foreign_ack_without_own_ack_counterexample`: another controller ACKs hello n, this app did not. */
    @Test fun foreignAckMakesTheNewestReportTheCandidateAtTheFirstCopy() {
        val grid = { n: Long, t0: Long -> CheckPlan(n, t0, 60, listOf(3600L)) }
        var a = QuietPlan.anchorAfter(AnchorState(), 100, 0, 0, anchorDelta = 0, liveAck = false, schedMismatch = false, x = "aa", grid = grid)
        a = QuietPlan.anchorAfter(a, 101, 9, 3 * h, 1, liveAck = false, schedMismatch = false, x = "bb", grid = grid)
        assertEquals(100L, a.a?.n)
        assertTrue(a.cands.isEmpty())
        assertTrue(QuietPlan.claimsSchedule(a, 3 * h, 3600, 3600, 3 * h))
        val f = QuietPlan.onForeignAck(a, 101, "cc", grid)
        assertEquals(listOf(101L to 3 * h), f.cands.map { it.n to it.t0 })
        assertEquals(listOf("cc"), f.cands.single().vias)
        assertEquals(100L, f.a?.n)
        assertFalse(QuietPlan.claimsSchedule(f, 3 * h, 3600, 3600, 3 * h))
        // the same as a live ACK on a second sighting (AppAnchor.on_report(n, j, t, live_ack=True))
        assertEquals(f.cands.map { it.n to it.t0 }, QuietPlan.liveAckOnSecond(a, 101, 9, 3 * h + 5_000, 1, false, grid = grid).cands.map { it.n to it.t0 })
        // idempotent; not for an older report; not when the anchor is already on n
        assertSame(f, QuietPlan.onForeignAck(f, 101, "cc", grid))
        assertSame(a, QuietPlan.onForeignAck(a, 100, "aa", grid))
        val flooded = QuietPlan.anchorAfter(a, 101, 0, 3 * h + 12_000, 0, liveAck = false, schedMismatch = false, x = "dd", grid = grid)
        assertSame(flooded, QuietPlan.onForeignAck(flooded, 101, "cc", grid))
        // report 102 resolves it through anchor_delta
        val next = QuietPlan.anchorAfter(f, 102, 9, 4 * h, anchorDelta = 1, liveAck = false, schedMismatch = false, x = "ee", grid = grid)
        assertEquals(101L to 3 * h, next.a?.let { it.n to it.t0 })
        assertTrue(next.cands.isEmpty())
    }

    @Test fun mustFloodHelloMakesTheCandidate() {
        val grid = { n: Long, t0: Long -> CheckPlan(n, t0, 60, listOf(3600L)) }
        var a = QuietPlan.anchorAfter(AnchorState(), 100, 0, 0, anchorDelta = 0, liveAck = false, schedMismatch = false, x = "aa", grid = grid)
        a = QuietPlan.anchorAfter(a, 101, 9, 3 * h, 1, liveAck = false, schedMismatch = false, x = "bb", mustFlood = true, grid = grid)
        assertEquals(100L, a.a?.n)
        assertEquals(listOf(101L to 3 * h), a.cands.map { it.n to it.t0 })
        assertEquals(listOf("bb"), a.cands.single().vias)
    }

    @Test fun stillNeedsTwoFixes() {
        val a = pos(1, h, lat = 48.7000)
        assertTrue(QuietPlan.still(a, pos(2, 0, lat = 48.7010)))           // 111 m
        assertFalse(QuietPlan.still(a, pos(2, 0, lat = 48.7100)))          // 1.1 km
        assertFalse(QuietPlan.still(a, pos(2, 0, fix = false)))
        assertFalse(QuietPlan.still(a, pos(2, 0, boot = true)))
        assertFalse(QuietPlan.still(null, pos(2, 0)))
    }

    // ---------------------------------------------------------------- silence by link (4.4, 9.3)

    @Test fun linkFromTheLastCopy() {
        // without a note in the window: the tag's own reported link (a FAR tag sends its hello too)
        assertEquals(QuietPlan.Link.NEAR_BRIDGE, QuietPlan.link(tag(pos(5, 0, j = 9).copy(link = LibreTag.LINK_NEAR))))
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(5, 0, j = 9).copy(link = LibreTag.LINK_FAR))))
        assertEquals(QuietPlan.Link.ROUTED, QuietPlan.link(tag(pos(5, 0, j = 9).copy(link = LibreTag.LINK_ROUTED))))
        assertEquals(QuietPlan.Link.NEAR_NODE, QuietPlan.link(tag(pos(5, 0, j = 9, via = "mesh", nodeDirect = true))))
        assertEquals(QuietPlan.Link.ROUTED, QuietPlan.link(tag(pos(5, 0, j = 11))))
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(5, 0, j = 0))))
        // a live ACK the app published is no evidence until a bridge says it sent it
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(5, 0, j = 0), ack = AckRec(5, now, 4, "both", "nostr"))))
        assertEquals(QuietPlan.Link.UNKNOWN, QuietPlan.link(tag(pos(5, 0, j = -1))))
        // F8: a flood answered only by a routed ACK over 3 repeaters is evidence only: the tag stored no path, stays FAR
        val far3 = AckRec(5, now, 4, "both", "nostr", noteAt = now + 500, noteHops = 3)
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(5, 0, j = 0), ack = far3)))
        // a routed ACK over 1 or 2 repeaters left a path on the tag: ROUTED; a near one: NEAR
        assertEquals(QuietPlan.Link.ROUTED, QuietPlan.link(tag(pos(5, 0, j = 0), ack = far3.copy(noteHops = 2))))
        assertEquals(QuietPlan.Link.NEAR_BRIDGE, QuietPlan.link(tag(pos(5, 0, j = 0), ack = far3.copy(noteHops = 0))))
        // finding 11: an unACKed copy 9 of a FAR tag after a 3-hop note for the previous report is not NEAR
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(4, 600_000, j = 0), pos(5, 0, j = 9).copy(link = LibreTag.LINK_FAR),
            ack = far3.copy(n = 4))))
        // a note whose hops was malformed (noteHops null) says nothing about the path: the tag's link
        val noted = AckRec(5, now, 4, "both", "nostr", noteAt = now + 500)
        assertEquals(QuietPlan.Link.FAR, QuietPlan.link(tag(pos(5, 0, j = 0), ack = noted)))
    }

    @Test fun ackNoteHopsAndEvidenceOnly() {
        fun note(vararg t: Pair<String, String>) = listOf(listOf("y", "00".repeat(4))) + t.map { listOf(it.first, it.second) }
        assertEquals(0, QuietPlan.ackNoteHops("1", note("ack" to "1")))
        assertEquals(3, QuietPlan.ackNoteHops("2", note("ack" to "2", "hops" to "3")))
        assertEquals(2, QuietPlan.ackNoteHops("2", note("ack" to "2", "hops" to "2", "via" to "a1b2c3d4")))
        // an older bridge's routed note (no hops): today's behaviour, a path the tag stored
        assertEquals(1, QuietPlan.ackNoteHops("2", note("ack" to "2", "via" to "a1b2c3d4")))
        // present but malformed or out of range: null, the note is ignored for the path
        assertNull(QuietPlan.ackNoteHops("2", note("ack" to "2", "hops" to "9")))
        assertNull(QuietPlan.ackNoteHops("2", note("ack" to "2", "hops" to "x")))
        assertNull(QuietPlan.ackNoteHops("2", note("ack" to "2", "hops" to "0")))
        assertNull(QuietPlan.ackNoteHops("2", listOf(listOf("ack", "2"), listOf("hops"))))
        assertTrue(QuietPlan.ackNoteStoresPath(2))
        assertFalse(QuietPlan.ackNoteStoresPath(3))

        fun on(a: AckRec?, e: String?, keyN: Long, hops: Int?, timed: Boolean = false, form: String = "2", via: String? = null, by: String = "B") =
            QuietPlan.applyAckNote(a, e, keyN, timed, now + 500, form, hops, via, by)
        val sent = AckRec(10, now, 4, "both", "nostr", eventId = "e1", entryIds = listOf("e1"))
        val first = on(sent, "e1", 10, 3, via = "a1b2c3d4").ack!!
        assertEquals(now + 500, first.noteAt)
        assertEquals("e1", first.settledBy)
        assertTrue(QuietPlan.evidenceOnly(first))
        // a 3-hop note gives no route
        assertNull(on(sent, "e1", 10, 3, via = "a1b2c3d4").route)
        // a near ACK from another bridge for the same report: the tag heard it zero-hop
        val second = on(first, "e1", 10, 0, form = "1").ack!!
        assertEquals(now + 500, second.noteAt)
        assertEquals(0, second.noteHops)
        assertFalse(QuietPlan.evidenceOnly(second))
        // a note for another entry (another report) changes nothing
        val other = on(first, "e9", 9, 0, form = "1")
        assertFalse(other.matched)
        assertEquals(first, other.ack)
        assertFalse(QuietPlan.evidenceOnly(sent))
        assertNull(on(null, "e1", 10, 0).ack)
        // a malformed hops: the note settles the ACK but says nothing about the path
        val bad = on(sent, "e1", 10, null, via = "a1b2c3d4")
        assertTrue(bad.matched)
        assertEquals(now + 500, bad.ack!!.noteAt)
        assertNull(bad.ack!!.noteHops)
        assertNull(bad.route)
    }

    @Test fun ackNoteMatchingByEntryAndWindow() {
        val live = AckRec(11, now, 4, "both", "nostr", eventId = "L", entryIds = listOf("L"))
        // finding 11: a late timed note for report 10's timed entry must not alter the newer live record of 11
        assertFalse(QuietPlan.ackNoteMatches(live, "T10", keyN = 9, timedNote = true))
        val r = QuietPlan.applyAckNote(live, "T10", 9, true, now + 500, "1", 0, null, "B")
        assertFalse(r.matched)
        assertEquals(live, r.ack)
        // a timed note without e matches nothing; a live one without e only by the counter
        assertFalse(QuietPlan.ackNoteMatches(live, null, keyN = 11, timedNote = true))
        assertTrue(QuietPlan.ackNoteMatches(live, null, keyN = 11, timedNote = false))
        assertFalse(QuietPlan.ackNoteMatches(live, null, keyN = 10, timedNote = false))
        // a timed note for one of the record's own timed entries does match
        val timed = AckRec(11, now, 4, "near", "nostr", timed = true, entryIds = listOf("T1", "T2"))
        assertTrue(QuietPlan.ackNoteMatches(timed, "T2", keyN = 8, timedNote = true))
    }

    @Test fun routedBridgeAndViaAsAPair() {
        val sent = AckRec(10, now, 4, "both", "nostr", eventId = "e1", entryIds = listOf("e1", "e2"))
        // bridge A answers over 1 hop with its via: the pair (A, viaA)
        val a = QuietPlan.applyAckNote(sent, "e1", 10, false, now + 500, "2", 1, "aaaa1111", "A")
        assertEquals("A" to "aaaa1111", a.route)
        // a delayed 2-hop note from B for the same report: more hops, the pair stays A's
        val b = QuietPlan.applyAckNote(a.ack, "e2", 10, false, now + 900, "2", 2, "bbbb2222", "B")
        assertTrue(b.matched)
        assertNull(b.route)
        assertEquals(1, b.ack!!.noteHops)
        // a routed note without via: no pair at all (its bridge is not combined with another note's via)
        assertNull(QuietPlan.applyAckNote(sent, "e1", 10, false, now + 500, "2", 1, null, "A").route)
        // a note for an entry of another report: no pair
        assertNull(QuietPlan.applyAckNote(sent, "zz", 10, false, now + 500, "2", 1, "cccc3333", "C").route)
    }

    @Test fun siblingAcks() {
        // finding 1: copy 0 ACKed live (x0), then copy 10 arrives with another x: a second entry
        val x0 = "00000000"; val x10 = "10101010"
        val first = QuietPlan.recordLiveAck(null, AckRec(7, now, 4, "both", "nostr", eventId = "e0",
            tries = listOf(AckTry(x0, "both", "e0")), entryIds = listOf("e0")))
        assertTrue(QuietPlan.siblingAckAllowed(first, 7, x10, "both"))
        // the same copy in the same form again: no
        assertFalse(QuietPlan.siblingAckAllowed(first, 7, x0, "both"))
        // the same x in another form is another attempt
        assertTrue(QuietPlan.siblingAckAllowed(first, 7, x0, "near"))
        val second = QuietPlan.recordLiveAck(first, AckRec(7, now + 12_000, 4, "both", "nostr", eventId = "e10",
            tries = listOf(AckTry(x10, "both", "e10")), entryIds = listOf("e10")))
        assertEquals(listOf("e0", "e10"), second.entryIds)
        assertEquals(2, second.tries.size)
        assertEquals("e10", second.eventId)
        // a note for either entry settles n: no third entry (copy 9 or copy 1 arriving later)
        val noted = QuietPlan.applyAckNote(second, "e0", 7, false, now + 13_000, "2", 3, null, "A").ack!!
        assertEquals("e0", noted.settledBy)
        assertFalse(QuietPlan.siblingAckAllowed(noted, 7, "09090909", "near"))
        assertFalse(QuietPlan.siblingAckAllowed(noted, 7, "01010101", "both"))
        // a new report starts over
        assertTrue(QuietPlan.siblingAckAllowed(noted, 8, x0, "both"))
        // a timed record without a note does not block a live sibling
        val timed = QuietPlan.recordTimedAck(first, AckRec(7, now, 4, "both", "nostr", timed = true), listOf("t1"))
        assertFalse(timed.timed)   // the live record stays, the timed ids join it
        assertEquals(listOf("e0", "t1"), timed.entryIds)
        assertTrue(QuietPlan.siblingAckAllowed(timed, 7, x10, "both"))
        val onlyTimed = QuietPlan.recordTimedAck(null, AckRec(7, now, 4, "both", "nostr", timed = true), listOf("t1"))
        assertTrue(QuietPlan.siblingAckAllowed(onlyTimed, 7, x10, "both"))
    }

    @Test fun ackClaimIsNoCommandClaim() {
        assertTrue(QuietPlan.isAckClaim(listOf(listOf("y", "aabbccdd"), listOf("hops", "2"), listOf("a", "1"))))
        assertFalse(QuietPlan.isAckClaim(listOf(listOf("y", "aabbccdd"), listOf("hops", "2"))))
        assertFalse(QuietPlan.isAckClaim(listOf(listOf("y", "aabbccdd"), listOf("a"))))
    }

    @Test fun nearTagWaitsForHold() {
        // a hello 4 h ago, ACKed: hold 12 h, period 3 h -> silent only after t_ack + 12 h + 3 h + 30 min
        // a NEAR tag's hello (LT3 link NEAR; a FAR tag's hello is no sign of a hold, see linkFromTheLastCopy)
        val p = pos(5, 4 * h, j = 9).copy(link = LibreTag.LINK_NEAR)
        val t = tag(p, ack = AckRec(5, now - 4 * h, 4, "near", "nostr"))
        val base = now - h // the plain schedule would say silent an hour ago
        assertEquals(now - 4 * h + 15 * h + 30 * min, QuietPlan.silentDeadline(t, base, now))
        assertEquals(StatusKind.OK, Status.of(t.copy(alerts = t.alerts), now).kind.let { if (it == StatusKind.LOW_BATTERY) StatusKind.OK else it })
        // hold 0 (guarded): the plain deadline
        assertEquals(base, QuietPlan.silentDeadline(t.copy(lastAck = AckRec(5, now - 4 * h, 0, "near", "nostr")), base, now))
        // LT3: a hello this phone did not ACK: the hold the tag says it has left (hold_left_q, 15 min units)
        val other = tag(p.copy(holdLeftQ = 40))
        assertEquals(now - 4 * h + 10 * h + 3 * h + 30 * min, QuietPlan.silentDeadline(other, base, now))
        // no hold left stated (255 on air): the plain deadline
        assertEquals(base, QuietPlan.silentDeadline(tag(p), base, now))
    }

    @Test fun farAndRoutedAndViewOnly() {
        val far = tag(pos(5, h, j = 0))
        assertEquals(1000L, QuietPlan.silentDeadline(far, 1000L, now))
        val routed = tag(pos(5, h, j = 11))
        assertEquals(1000L + 60 * min, QuietPlan.silentDeadline(routed, 1000L, now))
        val view = tag(pos(5, h, j = 9, nextInS = 3600)).copy(sharedBy = "x", sharedControl = false)
        assertEquals(now - h + 3600_000L + 24 * h, QuietPlan.silentDeadline(view, 1000L, now))
    }

    /** R8: an out-of-order report does not clear the silent latch (handleReport keeps it unless the report is new). */
    @Test fun outOfOrderReportKeepsTheLatch() {
        val t = tag(pos(10, 5 * h, j = 0, nextInS = 3600)).copy(silentAlerted = true)
        assertEquals(StatusKind.SILENT, Status.of(t, now).kind)
        // an older report merged into the history changes neither the newest report nor the status
        val old = pos(8, 10 * h, j = 0)
        val merged = t.copy(positions = ReportMerge.merge(t.positions, old, 100))
        assertEquals(10L, merged.last?.n)
        assertEquals(StatusKind.SILENT, Status.of(merged, now).kind)
    }

    // ---------------------------------------------------------------- notices (A3)

    @Test fun reportsLimited() {
        val floods = (1..8).map { pos(it.toLong(), (9 - it) * h, j = 0, nextInS = 6 * 3600L) }
        val t = tag(*floods.toTypedArray())
        val until = QuietPlan.limitedUntil(t, now)
        assertEquals(floods.last().receivedAt + 6 * h, until)
        // seven floods, or command answers among them: not limited
        assertNull(QuietPlan.limitedUntil(tag(*floods.drop(1).toTypedArray()), now))
        assertNull(QuietPlan.limitedUntil(tag(*(floods.dropLast(1) + pos(8, h, j = 0, cmdAck = true, nextInS = 6 * 3600L)).toTypedArray()), now))
    }

    @Test fun modeEndedOnce() {
        val p = pos(5, 2 * h, mode = "LOST", nextInS = 600)
        val t = tag(p).copy(modeUntil = now - min)
        assertEquals(now - min, QuietPlan.modeEnded(t, now))
        assertNull(QuietPlan.modeEnded(t.copy(modeEndNotified = now - min), now))
        assertNull(QuietPlan.modeEnded(t.copy(modeUntil = now + min), now))
        // after the end the next report is due on the IDLE schedule, not 10 min after the last Lost report
        assertEquals(now - min + 3 * h, Status.nextAt(t, now))
    }

    @Test fun noAnswers() {
        assertTrue(QuietPlan.noAnswers(tag(pos(5, 0)).copy(acksNoNote = 2)))
        assertFalse(QuietPlan.noAnswers(tag(pos(5, 0)).copy(acksNoNote = 1)))
        // floods from the same place after an ACK: the downlink is broken
        val r = (6..8).map { pos(it.toLong(), (9 - it) * h, j = 0) }
        assertTrue(QuietPlan.noAnswers(tag(*r.toTypedArray(), ack = AckRec(8, now - h, 4, "both", "nostr", noteAt = now - h + 3000))))
        // the note is still on its way: no warning yet (a missing note is the acksNoNote case)
        assertFalse(QuietPlan.noAnswers(tag(*r.toTypedArray(), ack = AckRec(8, now - h, 4, "both", "nostr"))))
        assertFalse(QuietPlan.noAnswers(tag(*r.toTypedArray(), ack = AckRec(5, now - 5 * h, 4, "near", "nostr"))))
        assertFalse(QuietPlan.noAnswers(tag(*r.toTypedArray())))
        // F8: a standing tag 3 hops away, answered by a routed ACK every time, keeps flooding from one place by design
        val ack3 = AckRec(8, now - h, 4, "both", "nostr", noteAt = now - h + 3000, noteHops = 3)
        assertFalse(QuietPlan.noAnswers(tag(*r.toTypedArray(), ack = ack3)))
        // answered over 1 or 2 hops (or by an older bridge) and still flooding: the ACKs do not reach it
        assertTrue(QuietPlan.noAnswers(tag(*r.toTypedArray(), ack = ack3.copy(noteHops = 2))))
        assertFalse(QuietPlan.noAnswers(tag(pos(5, 0)).copy(acksNoNote = 3, sharedBy = "x", sharedControl = false)))
    }

    @Test fun earlyAckNotePreservedAcrossPublish() {
        val prev = AckRec(9, now - 15 * min, 4, "near", "nostr", noteAt = now - 15 * min + 500)
        val sent = AckRec(10, now, 4, "near", "nostr")
        // pre-recording before publish lets an early kind 24244 note attach while slower relays are still in publishCount()
        val recorded = QuietPlan.recordLiveAck(prev, sent)
        assertEquals(10L, recorded.n)
        assertNull(recorded.noteAt)
        assertTrue(QuietPlan.ackNoteMatches(recorded, null, keyN = 10, timedNote = false))
        assertFalse(QuietPlan.ackNoteMatches(recorded, null, keyN = 9, timedNote = false))
        assertFalse(QuietPlan.ackNoteMatches(recorded, null, keyN = 9, timedNote = true))

        val noted = recorded.copy(noteAt = now + 80)
        // a second sighting or rollback when a note already arrived must keep noteAt
        assertEquals(noted, QuietPlan.recordLiveAck(noted, sent.copy(at = now + 200)))
        assertEquals(noted, QuietPlan.rollbackLiveAck(noted, sent, prev))
        // if no relay accepted and no note arrived, rollback restores previous lastAck
        assertEquals(prev, QuietPlan.rollbackLiveAck(recorded, sent, prev))
    }

    @Test fun batteryProbablyEmpty() {
        val t = tag(pos(5, 30 * h, lowBatt = true, battery = 9, nextInS = 3600))
        assertEquals(now - 30 * h, QuietPlan.batteryEmptySince(t))
        val d = Diagnosis.of(t, Status.of(t, now), DiagContext(), now)
        assertEquals(Diagnosis.Cause.BATTERY_EMPTY, d?.cause)
        assertNull(QuietPlan.batteryEmptySince(tag(pos(5, 30 * h, battery = 60))))
    }

    @Test fun nodeOff() {
        val p = pos(5, 4 * h, via = "mesh", nodeDirect = true, nextInS = 3 * 3600L)
        val t = tag(p, ack = AckRec(5, now - 4 * h, 4, "near", "node"))
        assertEquals(now - 4 * h + 12 * h, QuietPlan.nodeOffBy(t, nodeDown = true, now = now))
        assertNull(QuietPlan.nodeOffBy(t, nodeDown = false, now = now))
        assertNull(QuietPlan.nodeOffBy(tag(p.copy(via = "nostr")), nodeDown = true, now = now))
        val d = Diagnosis.of(t, Status.of(t, now), DiagContext(mesh = MeshLink.DOWN, meshUpAt = now - 5 * h), now)
        assertEquals(Diagnosis.Cause.NODE_DOWN, d?.cause)
        assertEquals(now - 4 * h + 12 * h, d?.facts?.deadline)
    }

    @Test fun bridgeOffline() {
        val nowS = now / 1000
        val fresh = Announcement("ab".repeat(32), "sk", true, true, nowS + 86400, createdAt = nowS - 600, radioUp = true, radioSince = nowS - 9000)
        assertNull(fresh.offlineSince(nowS))
        assertEquals(nowS - 9000, fresh.copy(radioUp = false).offlineSince(nowS))
        assertEquals(nowS - 3 * 3600, fresh.copy(createdAt = nowS - 3 * 3600).offlineSince(nowS))
        // the diagnosis names the bridge before it raises "silent"
        val t = tag(pos(5, 8 * h, j = 0, nextInS = 3600))
        val c = DiagContext(bridgeDown = BridgeDownSeen(now - 7 * h, "Bridge A", radioDown = true))
        val d = Diagnosis.of(t, Status.of(t, now), c, now)
        assertEquals(Diagnosis.Cause.BRIDGE_OFFLINE, d?.cause)
        assertEquals(Diagnosis.Level.NOTE, d?.level)
        assertEquals(SilentNotify.Out.NONE, SilentNotify.decide(false, true, Status.of(t, now), d))
    }

    /** W: next_in says the period only for a hello or the first flood after a move; backoff floods are expected. */
    @Test fun scheduleMismatchOnlyForHellos() {
        val flood = tag(pos(4, 30 * h, j = 0, nextInS = 6 * 3600L), pos(5, 26 * h, j = 0, nextInS = 12 * 3600L))
        val d = Diagnosis.of(flood, Status.of(flood, now), DiagContext(), now)
        assertNotEquals(Diagnosis.Cause.SCHEDULE_MISMATCH, d?.cause)
        val hello = tag(pos(5, 30 * h, j = 9, nextInS = 6 * 3600L))
        assertEquals(Diagnosis.Cause.SCHEDULE_MISMATCH, Diagnosis.of(hello, Status.of(hello, now), DiagContext(), now)?.cause)
    }

    @Test fun slotCountAndTagLen() {
        assertNotNull(QuietPlan.slotCount(60).takeIf { it >= 50 })
        assertEquals(LibreTag.TAG_LEN, 4)
    }
}
