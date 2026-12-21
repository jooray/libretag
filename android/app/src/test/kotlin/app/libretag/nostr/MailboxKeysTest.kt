package app.libretag.nostr

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class MailboxKeysTest {
    @get:Rule val tmp = TemporaryFolder()

    private fun sk(i: Int) = ByteArray(32) { (i + it + 1).toByte() }

    private fun mailboxEvent(i: Int, exp: Long) =
        NostrEvent.sign(sk(i), 1_000, 4244, listOf(listOf("y", "aabbccdd"), listOf("expiration", exp.toString())), "AAAA")

    @Test
    fun deletionIsSignedBySameKeyAndReferencesTheEvent() {
        val ev = mailboxEvent(1, 5_000)
        val k = MailboxKey("t1", 7, ev.id, 5_000)
        val del = MailboxKeys.deletion(k, 2_000, derived = sk(1))!!
        assertTrue(del.verify())
        assertEquals(5, del.kind)
        assertEquals(ev.pubkey, del.pubkey)
        assertEquals(listOf(listOf("e", ev.id), listOf("k", "4244"), listOf("expiration", "5000")), del.tags)
        assertEquals("", del.content)
        assertNull(MailboxKeys.deletion(k, 2_000, derived = ByteArray(5)))
    }

    @Test
    fun claimTagsMapToThePendingCommand() {
        val a = MailboxKeys(null)
        a.add(MailboxKey("t1", 7, "e1", 5_000, ys = listOf("aabbccdd", "11223344")), 1_000)
        a.add(MailboxKey("t2", 9, "e2", 5_000, ys = listOf("55667788")), 1_000)
        assertEquals(setOf("aabbccdd", "11223344", "55667788"), a.pendingYs(1_000))
        assertEquals("t1" to 7, a.commandFor("11223344"))
        a.cancel("t1", 7) // a cancelled command is no longer watched
        assertNull(a.commandFor("11223344"))
        assertEquals(setOf("55667788"), a.pendingYs(1_000))
        assertEquals(emptySet<String>(), a.pendingYs(5_000))
    }

    @Test
    fun keysPersistCancelAndForget() {
        val f = tmp.root.resolve("mailbox_keys.json")
        val a = MailboxKeys(f)
        val e1 = mailboxEvent(1, 5_000)
        val e2 = mailboxEvent(2, 5_000)
        val e3 = mailboxEvent(3, 1_500)
        a.add(MailboxKey("t1", 7, e1.id, 5_000), 1_000)
        a.add(MailboxKey("t1", 7, e2.id, 5_000), 1_000)
        a.add(MailboxKey("t2", 3, e3.id, 1_500), 1_000)

        val b = MailboxKeys(f) // survives a restart
        assertEquals(3, b.all().size)
        val cancelled = b.cancel("t1", 7)
        assertEquals(setOf(e1.id, e2.id), cancelled.map { it.id }.toSet())
        assertTrue(cancelled.all { it.cancelled })
        assertEquals(2, MailboxKeys(f).toDelete(1_000).size)

        b.remove("t1", 7, setOf(e1.id)) // e1's deletion reached a relay, e2's did not
        assertEquals(listOf(e2.id), b.toDelete(1_000).map { it.id })
        assertEquals(emptyList<MailboxKey>(), b.toDelete(5_000)) // expired: nothing left to delete

        b.prune(2_000) // e3 expired
        assertEquals(listOf(e2.id), MailboxKeys(f).all().map { it.id })
        b.remove("t1", 7) // acknowledged
        assertEquals(0, MailboxKeys(f).all().size)
    }

    @Test
    fun entriesForOlderReportsBecomeObsolete() {
        // 2026-11-18: Track queued just before report 968 came in (the tag had rebooted: 935 -> 968)
        val f = tmp.root.resolve("mailbox_keys.json")
        val a = MailboxKeys(f)
        for (n in 936L..939L) a.add(MailboxKey("h", 1, "u$n", 5_000, n = n), 1_000)
        a.add(MailboxKey("h", 1, "t935", 5_000, n = 935), 1_000) // a check after report 935
        for (n in 969L..972L) a.add(MailboxKey("h", 1, "u$n", 5_000, n = n), 1_000)
        a.add(MailboxKey("h", 1, "t968", 5_000, n = 968), 1_000) // a check after report 968
        a.add(MailboxKey("h", 1, "old", 5_000), 1_000)            // n unknown
        a.add(MailboxKey("w", 1, "w900", 5_000, n = 900), 1_000)  // another tag

        val gone = a.obsolete("h", 1, 968)
        assertEquals(setOf("u936", "u937", "u938", "u939", "t935"), gone.map { it.id }.toSet())
        assertTrue(gone.all { it.cancelled })
        assertEquals(gone.map { it.id }.toSet(), MailboxKeys(f).toDelete(1_000).map { it.id }.toSet())
        assertEquals(emptyList<MailboxKey>(), a.obsolete("h", 1, 968)) // once
        // the next report: the entry for 969 itself stays (a bridge may be sending it in this report's window)
        assertEquals(setOf("t968"), a.obsolete("h", 1, 969).map { it.id }.toSet())
        assertEquals(setOf("u969"), a.obsolete("h", 1, 970).map { it.id }.toSet())
        assertTrue(!a.all().first { it.id == "old" }.cancelled)
        assertTrue(!a.all().first { it.id == "w900" }.cancelled)
    }

    @Test
    fun timedEntriesOfTheCurrentGridSurviveANewerReport() {
        // the anchor is report 960 (grid signed by 960, or 962 after a KEEP_ANCHOR hello); report 968 comes in
        val a = MailboxKeys(null)
        a.add(MailboxKey("h", 1, "u967", 5_000, n = 967), 1_000)
        a.add(MailboxKey("h", 1, "u968", 5_000, n = 968), 1_000)
        a.add(MailboxKey("h", 1, "g960", 5_000, n = 960, at = 4_000), 1_000)
        a.add(MailboxKey("h", 1, "g962", 5_000, n = 962, at = 4_100), 1_000)
        a.add(MailboxKey("h", 1, "g950", 5_000, n = 950, at = 4_200), 1_000) // a grid the app no longer holds
        val gone = a.obsolete("h", 1, 968, setOf(960L, 962L))
        assertEquals(setOf("u967", "g950"), gone.map { it.id }.toSet())
        // the anchor moves to 968: the old grid's entries go too
        assertEquals(setOf("u968", "g960", "g962"), a.obsolete("h", 1, 969, setOf(968L)).map { it.id }.toSet())
    }

    @Test
    fun anEntryARelayTookIsNotPublishedAgain() {
        val a = MailboxKeys(null)
        a.add(MailboxKey("h", 1, "e1", 5_000, ys = listOf("aa", "bb")), 1_000)
        assertTrue(!a.isOut("h", 1, listOf("aa", "bb"), 1_000)) // no relay took it yet
        a.markOut("e1")
        assertTrue(a.isOut("h", 1, listOf("aa", "bb"), 1_000))
        assertTrue(a.isOut("h", 1, listOf("bb"), 1_000))
        assertTrue(!a.isOut("h", 1, listOf("aa", "cc"), 1_000))
        assertTrue(!a.isOut("h", 2, listOf("aa"), 1_000))           // another command
        assertTrue(!a.isOut("h", 1, listOf("aa"), 4_950))           // expires within a minute: publish again
        a.cancel("h", 1)
        assertTrue(!a.isOut("h", 1, listOf("aa"), 1_000))           // deleted: not out any more
    }

    @Test
    fun keyForReturnsCounterAndSkipsCancelled() {
        val f = tmp.root.resolve("mailbox_keys.json")
        val a = MailboxKeys(f)
        a.add(MailboxKey("t1", -1, "e1", 5_000, ys = listOf("aabbccdd"), n = 8374), 1_000)
        a.add(MailboxKey("t1", -1, "e2", 5_000, ys = listOf("11223344"), n = 8375), 1_000)
        assertEquals(8374L, a.keyFor("aabbccdd")?.n)
        assertEquals(8375L, a.keyFor("11223344")?.n)
        a.obsolete("t1", -1, 8375)
        assertNull(a.keyFor("aabbccdd"))
        assertEquals(8375L, a.keyFor("11223344")?.n)
    }
}
