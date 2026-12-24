package app.nostrmesh

import app.nostrmesh.bridge.Bridge
import app.nostrmesh.bridge.BridgeConfig
import app.nostrmesh.bridge.Caps
import app.nostrmesh.bridge.RxMeta
import app.nostrmesh.frames.Frames
import app.nostrmesh.libretag.Lt2
import app.nostrmesh.libretag.Market
import app.nostrmesh.nostr.NostrEvent
import app.nostrmesh.nostr.hex
import app.nostrmesh.nostr.unhex
import app.nostrmesh.relay.EoseHealth
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Base64
import kotlin.random.Random

/** The bridge against dead relays, a busy radio and notes of strangers (parity with host/tests/test_bridge_faults.py). */
@OptIn(ExperimentalCoroutinesApi::class)
class BridgeFaultsTest {
    private val pc = Json.parseToJsonElement(javaClass.classLoader!!.getResource("lt2.json")!!.readText())
        .jsonObject["commands"]!!.jsonArray[0].jsonObject["p"]!!.jsonPrimitive.content.unhex()!!
    private val t0 = 1_763_020_900_000L
    private val direct0 = RxMeta(hops = 0, path = ByteArray(0), pathHashSize = 1)
    private val hops1 = RxMeta(hops = 1, path = "ab".unhex(), pathHashSize = 1)
    private val group = "00112233445566aa"

    private class Rig(val b: Bridge, val m: FakeMesh, val r: FakeRelays, val clock: () -> Long)

    private fun TestScope.rig(cfg: BridgeConfig = BridgeConfig()): Rig {
        val m = FakeMesh(setOf(Caps.TX_PATH_DATA, Caps.RX_PATH))
        val r = FakeRelays()
        val clock = { t0 + testScheduler.currentTime }
        m.clock = clock
        return Rig(Bridge(this, m, r, cfg, emptyList(), clock = clock, random = Random(7), newKey = keySource(),
            bridgeKey = testKey(1), ephemeralKeys = true), m, r, clock)
    }

    private fun Rig.nowS() = clock() / 1000
    private fun Rig.cmds() = m.sent.filter { it.dataType == Frames.DATA_TYPE_LIBRETAG && it.payload.contentEquals(pc) }
    private suspend fun Rig.hear(p: ByteArray, meta: RxMeta = direct0) =
        b.onDatagram(Frames.CHANNEL_LIBRETAG, Frames.DATA_TYPE_LIBRETAG, p, meta)

    private fun anchor(sk: ByteArray, ys: List<String>, createdS: Long) = NostrEvent.sign(sk, createdS, Lt2.KIND_COMMAND,
        listOf(listOf("v", "3")) + ys.map { listOf("y", it) } + listOf(listOf("expiration", "${createdS + 26 * 3600}")), "")

    private fun entry(sk: ByteArray, ys: List<String>, createdS: Long, extra: List<List<String>> = emptyList(), payload: ByteArray = pc) =
        ownerEntry(createdS, listOf(listOf("v", "3"), listOf("route", "flood")) + ys.map { listOf("y", it) } + extra +
            listOf(listOf("expiration", "${createdS + 6 * 3600}")), Base64.getEncoder().encodeToString(payload), sk = sk)

    /** A second copy of report i (another x), committed to the same key. */
    private fun copy2(i: Int): ByteArray {
        val p = ByteArray(Lt2.REPORT_LEN) { (it * 17 + i + 3).toByte() }.also { it[0] = i.toByte(); it[1] = 0x77 }
        commitOf(NostrEvent.xonly(Synth.sk(i)), p).copyInto(p, 4)
        return p
    }

    // ------------------------------------------------------------------ relays

    @Test
    fun ownCommandGoesOutWithoutRelays() = runTest {
        for (online in listOf(true, false)) {
            val g = rig()
            g.r.eose = online
            val p = Synth.report(820)
            val y = Lt2.tag(p)
            g.b.onLocalEvent(anchor(Synth.sk(820), listOf(y), g.nowS()).toJson())
            advanceTimeBy(61_000)
            g.b.onLocalEvent(entry(Synth.sk(820), listOf(y), g.nowS()).toJson())
            advanceTimeBy(1000)
            g.hear(p)
            advanceUntilIdle()
            assertEquals("online=$online", 1, g.cmds().size)
        }
    }

    @Test
    fun relaysThatRefuseQueriesAreLeftOut() {
        val h = EoseHealth()
        h.ended(null); h.ended(null)
        assertFalse(h.refuses)
        h.ended("EOSE"); h.ended(null); h.ended(null); h.ended("")
        assertFalse("a lost connection says nothing", h.refuses)
        h.ended(null)
        assertTrue("three queries without an answer", h.refuses)
        h.ended("EOSE")
        assertFalse(h.refuses)
        h.ended("CLOSED")
        assertTrue(h.refuses)

        assertTrue(EoseHealth.answered(listOf(true to false, false to true)))
        assertFalse("one relay did not answer yet", EoseHealth.answered(listOf(true to false, false to false)))
        assertFalse("nobody answered", EoseHealth.answered(listOf(false to true)))
        assertFalse(EoseHealth.answered(emptyList()))
    }

    @Test
    fun deletionQueryNamesTheAuthor() = runTest {
        val g = rig()
        val p = Synth.report(823)
        val y = Lt2.tag(p)
        g.b.onRelayEvent(anchor(Synth.sk(823), listOf(y), g.nowS()).toJson(), "wss://a")
        advanceTimeBy(61_000)
        val e = entry(Synth.sk(823), listOf(y), g.nowS())
        g.b.onRelayEvent(e.toJson(), "wss://a")
        advanceTimeBy(1000)
        g.hear(p)
        advanceUntilIdle()
        val q = g.r.eoseQueries.filter { "#e" in it }
        assertTrue(q.isNotEmpty())
        for (f in q) {
            assertEquals(listOf(e.id), f["#e"]!!.jsonArray.map { it.jsonPrimitive.content })
            assertEquals(listOf(Synth.pk(823)), f["authors"]!!.jsonArray.map { it.jsonPrimitive.content })
        }
    }

    @Test
    fun localEventsDoNotMoveTheRelayCursor() = runTest {
        val g = rig()
        fun since() = g.b.subscriptions()["nm-cmd"]!![0]["since"]!!.jsonPrimitive.long
        val first = since()
        g.b.onLocalEvent(anchor(Synth.sk(822), listOf(Lt2.tag(Synth.report(822))), g.nowS()).toJson())
        assertEquals("no relay answered yet", first, since())
        g.b.onRelayEvent(anchor(Synth.sk(824), listOf(Lt2.tag(Synth.report(824))), g.nowS()).toJson(), "wss://a")
        assertEquals(g.nowS() - 600, since())
    }

    @Test
    fun aDeadRelayDoesNotHoldTheOutboxForMinutesPerEvent() = runTest {
        var full = 0
        var once = 0
        val m = FakeMesh()
        val r = FakeRelays()
        val pub = object : app.nostrmesh.bridge.Publisher by r {
            override suspend fun publish(event: kotlinx.serialization.json.JsonObject): Boolean { full++; kotlinx.coroutines.delay(155_000); return false }
            override suspend fun publishOneTry(event: kotlinx.serialization.json.JsonObject): Boolean { once++; kotlinx.coroutines.delay(5_000); return false }
        }
        val clock = { t0 + testScheduler.currentTime }
        val b = Bridge(this, m, pub, BridgeConfig(), emptyList(), clock = clock, random = Random(7), newKey = keySource(),
            bridgeKey = testKey(1), ephemeralKeys = true)
        for (i in 0 until 5) {
            val ev = NostrEvent.sign(testKey(60 + i), clock() / 1000, 4243, listOf(listOf("expiration", "${clock() / 1000 + 86400}")), "x$i")
            b.publishKept(ev.toJson(), "k$i", "libretag", "s")
        }
        advanceTimeBy(20 * 60_000L)
        assertEquals(5, full)
        val a = testScheduler.currentTime
        b.retryOutbox()
        assertTrue(once in 1..5)
        assertEquals(5, full)
        assertTrue(testScheduler.currentTime - a <= 25_000)
    }

    // ------------------------------------------------------------------ the radio

    @Test
    fun aRefusedCommandGoesOutOnTheNextCopy() = runTest {
        val g = rig()
        val sk = Synth.sk(821)
        val p1 = Synth.report(821)
        val p2 = copy2(821)
        val ys = listOf(Lt2.tag(p1), Lt2.tag(p2))
        g.b.onRelayEvent(anchor(sk, ys, g.nowS()).toJson(), "wss://a")
        advanceTimeBy(61_000)
        g.b.onRelayEvent(entry(sk, ys, g.nowS()).toJson(), "wss://a")
        advanceTimeBy(1000)
        g.m.fail = "busy"
        g.hear(p1)
        advanceTimeBy(8_000)
        g.m.fail = null
        assertEquals(0, g.cmds().size)
        g.hear(p2)
        advanceUntilIdle()
        assertEquals(1, g.cmds().size)
    }

    /**
     * The owner replaces a command while it is in its claim round (1.5 s): the replacement goes out for the same
     * report, whichever of the two events (the deletion, the new entry) arrives first, and without the deletion.
     */
    @Test
    fun aCommandReplacedInItsRoundGoesOut() = runTest {
        for (order in listOf(listOf(0, 1), listOf(1, 0), listOf(1))) {
            val g = rig()
            val sk = Synth.sk(826)
            val p = Synth.report(826)
            val y = listOf(Lt2.tag(p))
            val new = pc.copyOf().also { it[28] = (it[28] + 1).toByte() }
            g.b.onRelayEvent(anchor(sk, y, g.nowS()).toJson(), "wss://a")
            advanceTimeBy(61_000)
            val e1 = entry(sk, y, g.nowS())
            g.b.onRelayEvent(e1.toJson(), "wss://a")
            advanceTimeBy(1_000)
            g.hear(p)
            advanceTimeBy(700)
            assertEquals(0, g.m.sent.size)
            val events = listOf(
                NostrEvent.sign(sk, g.nowS(), Lt2.KIND_DELETION, listOf(listOf("e", e1.id), listOf("k", "4244")), ""),
                entry(sk, y, g.nowS() + 1, payload = new))
            for (i in order) {
                g.b.onRelayEvent(events[i].toJson(), "wss://a")
                advanceTimeBy(100)
            }
            advanceUntilIdle()
            assertEquals("order=$order", listOf(new.hex()), g.m.sent.map { it.payload.hex() })
        }
    }

    /** The old command waits because of a hint; its replacement goes out first, the deletion is lost. */
    @Test
    fun aReplacedCommandDoesNotFollowItsReplacement() = runTest {
        val g = rig()
        val sk = Synth.sk(827)
        val p = Synth.report(827)
        val y = listOf(Lt2.tag(p))
        val new = pc.copyOf().also { it[28] = (it[28] + 1).toByte() }
        g.b.onRelayEvent(NostrEvent.sign(testKey(90), g.nowS(), Market.ANNOUNCE_KIND, Market.announceTags("", g.nowS()), "{}").toJson(), "wss://a")
        g.b.onRelayEvent(anchor(sk, y, g.nowS()).toJson(), "wss://a")
        advanceTimeBy(61_000)
        val e1 = entry(sk, y, g.nowS())
        g.b.onRelayEvent(e1.toJson(), "wss://a")
        advanceTimeBy(1_000)
        g.hear(p)
        advanceTimeBy(500)
        g.b.onRelayEvent(NostrEvent.sign(testKey(90), g.nowS(), Lt2.KIND_CLAIM,
            listOf(listOf("y", y[0]), listOf("cmd", "1"), listOf("e", e1.id)), "").toJson(), "wss://a")
        advanceTimeBy(1_500)
        assertEquals(0, g.m.sent.size)
        g.b.onRelayEvent(entry(sk, y, g.nowS() + 1, payload = new).toJson(), "wss://a")
        advanceTimeBy(3_000)
        assertEquals(listOf(new.hex()), g.m.sent.map { it.payload.hex() })
        advanceUntilIdle()
        assertEquals(listOf(new.hex()), g.m.sent.map { it.payload.hex() })
    }

    @Test
    fun uncheckedDeletionsOfATimedEntryLeaveAMissNote() = runTest {
        val g = rig()
        g.r.eose = false
        val p = Synth.report(825)
        val via = Lt2.tag(p)
        g.b.onRelayEvent(anchor(Synth.sk(825), listOf(via), g.nowS()).toJson(), "wss://a")
        advanceTimeBy(61_000)
        g.hear(p)
        advanceTimeBy(1_000)
        val at = g.nowS() + 30
        val e = entry(Synth.sk(825), listOf("c0ffee01"), g.nowS(), listOf(listOf("at", "$at"), listOf("via", via)))
        g.b.onRelayEvent(e.toJson(), "wss://a")
        advanceTimeBy(at * 1000 - 5_000 - g.clock())
        g.b.timedTick()
        advanceUntilIdle()
        assertEquals(0, g.cmds().size)
        assertTrue(g.r.ofKind(Lt2.KIND_CLAIM).any { listOf("miss", "blocked") in it.tags && listOf("e", e.id) in it.tags })
    }

    // ------------------------------------------------------------------ "command sent" notes (PROTOCOL.md 4.1)

    private class Outcome(val sentAfterMs: Long?)

    /**
     * A command round heard over one repeater; the note of key 90 comes [note] ("before" the report, in the "round" or
     * null). [place] 1: peer 88 wins the round. [answer]: the tag's next report 3 s after the hearing;
     * [forged]: a false one from a relay instead.
     */
    private suspend fun TestScope.round(
        note: String?, place: Int = 0, peer: Boolean = false, named: Boolean = false, answer: Boolean = false, late: Boolean = false,
        forged: Boolean = false,
    ): Outcome {
        val g = rig(BridgeConfig(peers = listOf(testPub(88).hex()) + if (peer) listOf(testPub(90).hex()) else emptyList()))
        val p = Synth.report(830)
        val p2 = Synth.report(831)
        val y = Lt2.tag(p)
        g.b.onRelayEvent(NostrEvent.sign(testKey(90), g.nowS(), Market.ANNOUNCE_KIND, Market.announceTags("", g.nowS()), "{}").toJson(), "wss://a")
        g.b.onRelayEvent(anchor(Synth.sk(830), listOf(y), g.nowS()).toJson(), "wss://a")
        g.b.onRelayEvent(anchor(Synth.sk(831), listOf(Lt2.tag(p2)), g.nowS()).toJson(), "wss://a")
        advanceTimeBy(61_000)
        val ps = if (named) listOf(listOf("p", testPub(90).hex()), listOf("p", testPub(1).hex())) else emptyList()
        val e = entry(Synth.sk(830), listOf(y), g.nowS(), listOf(listOf("g", group)) + ps)
        val other = pc.copyOf().also { it[28] = (it[28] + 1).toByte() }
        g.b.onRelayEvent(entry(Synth.sk(831), listOf(Lt2.tag(p2)), g.nowS(), listOf(listOf("g", group)), other).toJson(), "wss://a")
        suspend fun sentNote() = g.b.onRelayEvent(NostrEvent.sign(testKey(90), g.nowS(), Lt2.KIND_CLAIM,
            listOf(listOf("y", y), listOf("cmd", "1"), listOf("e", e.id)), "").toJson(), "wss://a")
        if (!late) g.b.onRelayEvent(e.toJson(), "wss://a")
        if (note == "before") sentNote()
        if (place == 1) g.b.onRelayEvent(Lt2.claimEvent(y, 0, g.nowS(), testKey(88)).toJson(), "wss://a")
        advanceTimeBy(1_000)
        val heard = g.clock()
        g.hear(p, hops1)
        if (late) g.b.onRelayEvent(e.toJson(), "wss://a")
        advanceTimeBy(500)
        if (note == "round") sentNote()
        advanceTimeBy(2_500)
        if (answer) g.hear(p2, hops1)
        if (forged) g.b.onRelayEvent(NostrEvent.sign(testKey(77), g.nowS(), Lt2.KIND_REPORT, listOf(listOf("y", Lt2.tag(p2))),
            Base64.getEncoder().encodeToString(p2.copyOf(4) + ByteArray(57))).toJson(), "wss://a")
        advanceUntilIdle()
        return Outcome(g.cmds().firstOrNull()?.let { it.atMs - heard })
    }

    @Test
    fun aStrangersNoteBeforeTheReportIsWorthNothing() = runTest {
        val clean = round(null).sentAfterMs!!
        assertTrue(clean < 3_000)
        assertEquals(clean, round("before").sentAfterMs)
    }

    @Test
    fun aStrangersNoteInTheRoundOnlyDelays() = runTest {
        assertEquals(500 + Market.HINT_WAIT_MS, round("round").sentAfterMs)
        // the runner-up later: it must see the winner's send
        assertEquals(500 + Market.HINT_WAIT_MS + 4_000, round("round", place = 1).sentAfterMs)
    }

    @Test
    fun theTagsAnswerConfirmsAStrangersNote() = runTest {
        assertEquals(null, round("round", answer = true).sentAfterMs)
        assertEquals(null, round("round", place = 1, answer = true).sentAfterMs)
    }

    /** The y tags of the group's next entry are public: a stranger publishes a 4243 with such an x and random bytes. */
    @Test
    fun aForgedReportFromARelayDoesNotConfirmAHint() = runTest {
        assertEquals(500 + Market.HINT_WAIT_MS, round("round", forged = true).sentAfterMs)
        assertEquals(500 + Market.HINT_WAIT_MS + 4_000, round("round", place = 1, forged = true).sentAfterMs)
    }

    @Test
    fun aTrustedNoteInTheOwnRoundEndsIt() = runTest {
        for (place in 0..1) {
            assertEquals("peer, place $place", null, round("round", place, peer = true).sentAfterMs)
            assertEquals("named, place $place", null, round("round", place, named = true).sentAfterMs)
        }
    }

    @Test
    fun aLateEntryHasNoDelayedSend() = runTest {
        assertTrue(round("round", late = true).sentAfterMs!! < 3_000)
        assertEquals(null, round("round", place = 1, late = true).sentAfterMs)
    }
}
