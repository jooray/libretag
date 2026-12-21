package app.nostrmesh

import app.nostrmesh.bridge.Bridge
import app.nostrmesh.bridge.BridgeConfig
import app.nostrmesh.bridge.Caps
import app.nostrmesh.bridge.KeyRing
import app.nostrmesh.bridge.Route
import app.nostrmesh.bridge.RxMeta
import app.nostrmesh.frames.Frames
import app.nostrmesh.libretag.Lt2
import app.nostrmesh.nostr.NostrEvent
import app.nostrmesh.nostr.hex
import app.nostrmesh.nostr.unhex
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.advanceUntilIdle
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Base64
import kotlin.random.Random

/**
 * Ephemeral bridge keys and local entries (PROTOCOL.md 4.1 "Ephemeral bridge keys", 3.4 "The owner's node"):
 * a phone bridge signs every receipt and announcement with a fresh key and still answers to older ones in `p`;
 * the owner's own entries reach its node without the relays and go zero-hop to a tag it heard directly.
 */
@OptIn(ExperimentalCoroutinesApi::class)
class EphemeralLocalTest {
    private val lt2 = Json.parseToJsonElement(javaClass.classLoader!!.getResource("lt2.json")!!.readText()).jsonObject
    private val pc = lt2["commands"]!!.jsonArray[0].jsonObject["p"]!!.jsonPrimitive.content.unhex()!!
    private val t0 = 1_763_020_900_000L
    private val direct0 = RxMeta(hops = 0, path = ByteArray(0), pathHashSize = 1)
    private val hops2 = RxMeta(hops = 2, path = "aabb".unhex(), pathHashSize = 1)

    // ------------------------------------------------------------------ KeyRing

    @Test
    fun everyReceiptAndAnnouncementHasItsOwnKey() {
        var now = t0
        val ring = KeyRing(testKey(1), ephemeral = true, newKey = keySource(), clock = { now })
        val a = ring.receiptKey("aa000001")!!
        val b = ring.receiptKey("aa000002")!!
        assertFalse(a.contentEquals(b))
        assertArrayEquals(a, ring.receiptKey("aa000001")) // the same report keeps its key
        val ann1 = ring.nextAnnounceKey()!!
        val ann2 = ring.nextAnnounceKey()!!
        assertFalse(ann1.contentEquals(ann2))
        assertEquals(null, ring.stablePubkey)
        // a claim for an entry naming an older key of ours is signed with that key; else with the latest announcement key
        val oldPub = NostrEvent.xonly(ann1).hex()
        assertArrayEquals(ann1, ring.signingKey(null, listOf(testPub(9).hex(), oldPub)))
        assertArrayEquals(ann2, ring.signingKey("aa000001"))
        assertTrue(ring.isMine(NostrEvent.xonly(a).hex()))
        // past 50 h unused a key is gone, the current announcement key stays
        now += KeyRing.KEEP_MS + 1
        ring.prune(now)
        assertFalse(ring.isMine(oldPub))
        assertFalse(ring.isMine(NostrEvent.xonly(a).hex()))
        assertTrue(ring.isMine(NostrEvent.xonly(ann2).hex()))
    }

    @Test
    fun keysSurviveARestart() {
        val f = java.io.File.createTempFile("bridge-keys", ".json").also { it.deleteOnExit() }
        val ring = KeyRing(testKey(1), ephemeral = true, newKey = keySource(), clock = { t0 }, file = f)
        val pub = NostrEvent.xonly(ring.receiptKey("aa000001")!!).hex()
        val again = KeyRing(testKey(1), ephemeral = true, newKey = keySource(5000), clock = { t0 + 1000 }, file = f)
        assertTrue(again.isMine(pub))
    }

    @Test
    fun fixedModeKeepsOneKey() {
        val ring = KeyRing(testKey(1), ephemeral = false, newKey = keySource(), clock = { t0 })
        assertArrayEquals(testKey(1), ring.receiptKey("aa000001"))
        assertArrayEquals(testKey(1), ring.nextAnnounceKey())
        assertArrayEquals(testKey(1), ring.signingKey("aa000001"))
        assertEquals(testPub(1).hex(), ring.stablePubkey)
    }

    @Test
    fun ephemeralReceiptsAreTaggedAndUnlinked() = runTest {
        val m = FakeMesh(setOf(Caps.TX_PATH_DATA, Caps.RX_PATH))
        val r = FakeRelays()
        val clock = { t0 + testScheduler.currentTime }
        val b = Bridge(this, m, r, BridgeConfig(), emptyList(), clock = clock, random = Random(3), newKey = keySource(),
            bridgeKey = testKey(1), ephemeralKeys = true)
        b.onDatagram(Frames.CHANNEL_LIBRETAG, Frames.DATA_TYPE_LIBRETAG, Synth.report(801), direct0)
        b.onDatagram(Frames.CHANNEL_LIBRETAG, Frames.DATA_TYPE_LIBRETAG, Synth.report(802), direct0)
        advanceUntilIdle()
        val receipts = r.ofKind(app.nostrmesh.libretag.Market.RECEIPT_KIND)
        assertEquals(2, receipts.size)
        assertNotEquals(receipts[0].pubkey, receipts[1].pubkey)
        assertTrue(receipts.all { ev -> ev.tags.any { it == listOf("ephemeral", "1") } })
        assertTrue(receipts.none { it.pubkey == testPub(1).hex() })
    }

    // ------------------------------------------------------------------ local entries

    private class Rig(val b: Bridge, val m: FakeMesh, val r: FakeRelays, val clock: () -> Long, val tx: MutableList<String>)

    private fun TestScope.rig(): Rig {
        val m = FakeMesh(setOf(Caps.TX_PATH_DATA, Caps.RX_PATH))
        val r = FakeRelays()
        val clock = { t0 + testScheduler.currentTime }
        m.clock = clock
        val b = Bridge(this, m, r, BridgeConfig(), emptyList(), clock = clock, random = Random(7), newKey = keySource(),
            bridgeKey = testKey(1), ephemeralKeys = true)
        val tx = mutableListOf<String>()
        b.onLocalTx = { id, _, how, ok, _ -> if (ok) tx += "$id $how" }
        return Rig(b, m, r, clock, tx)
    }

    private fun Rig.nowS() = clock() / 1000

    private fun anchor(i: Int, createdS: Long) = NostrEvent.sign(Synth.sk(i), createdS, Lt2.KIND_COMMAND,
        listOf(listOf("v", "3"), listOf("y", Lt2.tag(Synth.report(i))), listOf("expiration", "${createdS + 26 * 3600}")), "")

    private fun floodEntry(y: String, createdS: Long) = ownerEntry(createdS,
        listOf(listOf("v", "3"), listOf("route", "flood"), listOf("y", y), listOf("expiration", "${createdS + 6 * 3600}")),
        Base64.getEncoder().encodeToString(pc))

    @Test
    fun ownEntryGoesZeroHopToATagTheNodeHeardDirectly() = runTest {
        val g = rig()
        val p = Synth.report(820)
        val y = Lt2.tag(p)
        g.b.onLocalEvent(anchor(820, g.nowS()).toJson())
        advanceTimeBy(61_000)
        val e = floodEntry(y, g.nowS())
        g.b.onLocalEvent(e.toJson())
        advanceTimeBy(1000)
        g.b.onDatagram(Frames.CHANNEL_LIBRETAG, Frames.DATA_TYPE_LIBRETAG, p, direct0)
        advanceUntilIdle()
        val first = g.m.sent.filter { it.dataType == Frames.DATA_TYPE_LIBRETAG }
        assertEquals(listOf(pc.hex()), first.map { it.payload.hex() })
        // the owner's-node rule: a flood route in the entry, still zero-hop from the own node
        assertEquals(Route.ZeroHop, first.single().route)
        assertEquals(1, g.tx.size)
        assertTrue(g.tx.single().startsWith(e.id))
        // the local entry was never a relay's to share
        assertTrue(g.r.ofKind(Lt2.KIND_COMMAND).isEmpty())
    }

    @Test
    fun ownEntryStaysOffAirForATagHeardThroughRepeaters() = runTest {
        val g = rig()
        val p = Synth.report(821)
        val y = Lt2.tag(p)
        g.b.onLocalEvent(anchor(821, g.nowS()).toJson())
        advanceTimeBy(61_000)
        g.b.onLocalEvent(floodEntry(y, g.nowS()).toJson())
        advanceTimeBy(1000)
        g.b.onDatagram(Frames.CHANNEL_LIBRETAG, Frames.DATA_TYPE_LIBRETAG, p, hops2)
        advanceUntilIdle()
        // a bridge near the tag sends it from the relays; this node does not flood it
        assertTrue(g.m.sent.none { it.payload.hex() == pc.hex() })
        assertTrue(g.tx.isEmpty())
    }

    private fun timedEntry(i: Int, createdS: Long, at: Long) = NostrEvent.sign(Synth.sk(i), createdS, Lt2.KIND_COMMAND,
        listOf(listOf("v", "3"), listOf("route", "flood"), listOf("y", "c0ffee01"), listOf("at", "$at"),
            listOf("via", Lt2.tag(Synth.report(i))), listOf("g", "00112233445566ff"), listOf("expiration", "${createdS + 6 * 3600}")),
        Base64.getEncoder().encodeToString(pc))

    @Test
    fun ownTimedEntryGoesZeroHopAtItsSlotWithoutTheReport() = runTest {
        val g = rig()
        g.b.onLocalEvent(anchor(822, g.nowS()).toJson())
        advanceTimeBy(61_000)
        val at = g.nowS() + 30
        val e = timedEntry(822, g.nowS(), at)
        g.b.onLocalEvent(e.toJson())
        g.b.timedTick()
        advanceTimeBy(at * 1000 - 5_000 - g.clock())
        g.b.timedTick()
        advanceTimeBy(4_000)
        assertTrue("waits for at", g.m.sent.isEmpty())
        advanceUntilIdle()
        // this node never heard report `via`: still one zero-hop packet at the slot, no claim, no flood
        val sent = g.m.sent.filter { it.payload.hex() == pc.hex() }
        assertEquals(1, sent.size)
        assertEquals(Route.ZeroHop, sent.single().route)
        assertTrue(g.clock() >= at * 1000)
        // no claim; only the "command sent" note after the radio took the frame
        assertTrue(g.r.ofKind(Lt2.KIND_CLAIM).all { c -> c.tags.any { it[0] == "cmd" } })
        assertTrue(g.tx.single().startsWith(e.id))
    }

    @Test
    fun aRelayTimedEntryForAnUnheardReportStaysOffAir() = runTest {
        val g = rig()
        g.b.onRelayEvent(anchor(823, g.nowS()).toJson())
        advanceTimeBy(61_000)
        val at = g.nowS() + 30
        g.b.onRelayEvent(timedEntry(823, g.nowS(), at).toJson())
        advanceTimeBy(at * 1000 - 5_000 - g.clock())
        g.b.timedTick()
        advanceUntilIdle()
        assertTrue(g.m.sent.none { it.payload.hex() == pc.hex() })
    }
}
