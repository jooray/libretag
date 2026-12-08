package app.libretag.nostr

import app.libretag.proto.Keys
import app.libretag.proto.LibreTag
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Anchors and signed entries (PROTOCOL.md 4.2). */
class AnchorsTest {
    private val keys = Keys(ByteArray(32) { it.toByte() })

    /** P9 and 4.3 A: 16 ahead (24 moving), the two reboot checkpoints (multiples of 16) and the next epoch, each once. */
    @Test fun wantedAheadCheckpointsAndTheNextEpoch() {
        assertEquals((101L..116L).toList() + 128L, AnchorPlan.wanted(100))
        assertEquals((60L..75L).toList() + 80L, AnchorPlan.wanted(59))
        assertEquals((0L..15L).toList() + 16L + 32L + 64L, AnchorPlan.wanted(-1))
        assertEquals((101L..124L).toList() + 128L, AnchorPlan.wanted(100, moving = true))
    }

    @Test fun ttlCoversTheCountersAheadWithinBounds() {
        assertEquals(16 * 3600L, AnchorPlan.ttlS(3600))
        assertEquals(3 * 3600L, AnchorPlan.ttlS(3600, ahead = 3))
        assertEquals(AnchorPlan.TTL_MIN_S, AnchorPlan.ttlS(120))           // TRACK every 2 min
        assertEquals(50 * 3600L, AnchorPlan.ttlS(24 * 3600))               // at most 50 h
        assertEquals(AnchorPlan.TTL_UNKNOWN_S, AnchorPlan.ttlS(null))
    }

    @Test fun dueWhenMissingOrPastHalfItsLife() {
        val now = 1_000_000L
        val ttl = 6 * 3600L
        val published = mapOf(101L to now + ttl, 102L to now + ttl / 2 - 1, 103L to now + ttl / 2 + 1)
        assertEquals(listOf(102L, 104L), AnchorPlan.due(listOf(101L, 102L, 103L, 104L), published, now, ttl))
    }

    @Test fun anchorIsSignedWithSkNAndCarriesTheTags() {
        val n = 205L
        val e = LibreTag.epoch(n)
        val targets = Targets(listOf("ab".repeat(32)), "sk")
        val ev = AnchorPlan.event(keys.cmd(e), keys.view(e), n, 1_763_200_000, 1_763_210_000, targets)
        assertTrue(ev.verify())
        assertEquals(LibreTag.mailboxPk(keys.cmd(e), n).hex(), ev.pubkey)
        assertEquals("", ev.content)
        assertEquals(listOf(listOf("v", "3")) +
            listOf(0, 1, 9, 10, 11).map { j -> listOf("y", LibreTag.bytesToHex(LibreTag.reportTag(keys.view(e), n, j))) } + listOf(
            listOf("expiration", "1763210000"), listOf("p", "ab".repeat(32)), listOf("r", "sk")), ev.tags)
        // and the report n the tag seals commits to exactly this key
        val p = keys.sealReport(n, 0, ByteArray(LibreTag.REPORT_PT_LEN).also { it[0] = LibreTag.TYPE_REPORT.toByte() })
        assertTrue(LibreTag.commitMatches(NostrEvent.xonly(LibreTag.mailboxSk(keys.cmd(e), n)), p))
        assertTrue(!LibreTag.commitMatches(LibreTag.mailboxPk(keys.cmd(e), n + 1), p))
    }

    @Test fun bookRenewsAndForgets() {
        val f = File.createTempFile("anchors", ".json").also { it.delete() }
        val b = AnchorBook(f)
        b.record("t", 5, 2_000, 1_000, emptyList())
        b.record("t", 6, 3_000, 1_000, listOf("a"))
        b.record("t", 5, 4_000, 1_000, listOf("b"))
        assertEquals(mapOf(5L to 4_000L, 6L to 3_000L), AnchorBook(f).published("t", 1_000))
        assertEquals(mapOf(5L to listOf("b"), 6L to listOf("a")), AnchorBook(f).publishedP("t", 1_000))
        assertEquals(mapOf(5L to 4_000L), b.published("t", 3_000))
        b.forget("t")
        assertTrue(AnchorBook(f).published("t", 0).isEmpty())
        f.delete()
    }

    @Test fun deletionWithTheDerivedKey() {
        val n = 70L
        val sk = LibreTag.mailboxSk(keys.cmd(LibreTag.epoch(n)), n)
        val k = MailboxKey("t", 1, "ab".repeat(32), 5_000, n = n)
        val del = MailboxKeys.deletion(k, 2_000, 4244, sk)!!
        assertTrue(del.verify())
        assertEquals(NostrEvent.xonly(sk).hex(), del.pubkey)
        assertEquals(null, MailboxKeys.deletion(k, 2_000, 4244, null)) // no key: nothing to sign with
    }

    /** 0.16.2: a stable bridge newly hearing the tag gets the anchors again; new ephemeral keys and open anchors do not. */
    @Test fun retargetWhenAStableBridgeIsMissing() {
        val heltec = "9313"; val eph = "010e"; val other = "34ec"
        val stable = { pk: String -> pk == heltec || pk == other }
        val out = mapOf(1L to listOf(eph), 2L to listOf(eph, heltec), 3L to emptyList())
        val wanted = listOf(1L, 2L, 3L, 4L, 5L)
        // the morning of 2026-12-06: anchors named one-off keys, the Heltec started hearing the tag
        assertEquals(listOf(1L), AnchorPlan.retarget(wanted, out, Targets(listOf(heltec, eph), null), stable))
        // a new one-off key alone changes nothing
        assertEquals(emptyList<Long>(), AnchorPlan.retarget(wanted, mapOf(1L to listOf(heltec)), Targets(listOf(heltec, "0aaa"), null), stable))
        // nobody heard any more: targeted anchors go out open; open ones stay
        assertEquals(listOf(1L, 2L), AnchorPlan.retarget(wanted, out, Targets.OPEN, stable))
        assertEquals(listOf(1L, 2L), AnchorPlan.retarget(wanted, out, Targets(listOf(other), null), stable))
    }
}
