package app.libretag.keys

import app.libretag.data.Tracker
import app.libretag.proto.Keys
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ShareMatchTest {
    private val k = Keys(ByteArray(32) { (it * 7 + 3).toByte() })
    private val other = Keys(ByteArray(32) { (it * 5 + 1).toByte() })
    private fun link(k: Keys, epoch: Long, control: Boolean = false) =
        ShareLink.parse(ShareLink.build("Car", "vehicle", "red-dot", epoch, k.view(epoch), if (control) k.cmd(epoch) else null))!!
    private fun tag(s: ShareLink.Shared) = Tracker(name = s.name, keyHex = "", sharedBy = "Alice", sharedControl = s.control, sharedEpoch = s.epoch,
        sharedViewHex = s.view, sharedCmdHex = s.cmd ?: "")

    @Test fun sameTagFromAnotherEpoch() {
        for ((have, got) in listOf(2L to 2L, 2L to 40L, 40L to 2L)) assertTrue(ShareMatch.sameShared(tag(link(k, have)), link(k, got)))
        assertFalse(ShareMatch.sameShared(tag(link(k, 2)), link(other, 2)))
        assertFalse(ShareMatch.sameShared(tag(link(k, 2)), link(other, 3)))
        // a made-up epoch does not keep the phone busy
        assertFalse(ShareMatch.sameShared(tag(link(k, 2)), link(k, 3).copy(epoch = Long.MAX_VALUE)))
    }

    @Test fun ourOwnTag() {
        assertTrue(ShareMatch.ownTag(OwnerChain(k), link(k, 9)))
        assertFalse(ShareMatch.ownTag(OwnerChain(k), link(other, 9)))
    }

    @Test fun controlIsAddedAndNeverLost() {
        val view = tag(link(k, 2)); val full = link(k, 5, control = true)
        val r = ShareMatch.merged(view, full)
        assertTrue(r.sharedControl)
        assertEquals(listOf<Any>(5L, full.view, full.cmd!!), listOf<Any>(r.sharedEpoch, r.sharedViewHex, r.sharedCmdHex))
        // a view link, older or newer, for a tag we control
        for (e in listOf(1L, 9L)) assertEquals(r, ShareMatch.merged(r, link(k, e)))
        // a view link reaching further back
        assertEquals(1L, ShareMatch.merged(view, link(k, 1)).sharedEpoch)
        assertEquals(view, ShareMatch.merged(view, link(k, 7)))
    }
}
