package app.libretag.data

import app.libretag.usb.AnchorEntry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class KnownListTest {
    private val a = "AA:BB:CC:DD:EE:01"
    private val b = "AA:BB:CC:DD:EE:02"
    private fun irk(address: String?, i: Int) = AnchorEntry(i, address, null, null, kind = "irk", irkHex = "%02x".format(i).repeat(16))
    private val t = Tracker(name = "Bag", keyHex = "", type = "thing", knownDevices = listOf(KnownDevice(a, "Phone", "irk")), knownOnTag = true)

    @Test fun removedPhoneLeavesTheTag() {
        val r = KnownList.remove(t, a.lowercase())
        assertTrue(r.knownDevices.isEmpty())
        // an empty list still has to be written
        assertTrue(KnownList.waits(r))
        assertTrue(KnownList.plan(listOf(irk(a, 1)), r).keep.isEmpty())
    }

    @Test fun phoneTheAppDoesNotKnowStaysAndIsShown() {
        val onTag = listOf(irk(a, 1), irk(b, 2), AnchorEntry(3, "AA:BB:CC:DD:EE:03", null, null, kind = "addr"))
        val p = KnownList.plan(onTag, t)
        assertEquals(listOf(a, b), p.keep.map { it.address })
        assertEquals(listOf(b), p.adopt.map { it.address })
        val r = KnownList.adopted(t, p.adopt, 5L) { "Phone ${it.size + 1}" }
        assertEquals(listOf("Phone", "Phone 2"), r.knownDevices.map { it.name })
        assertEquals("irk", r.knownDevices[1].kind)
        // once shown, it is not added again
        assertTrue(KnownList.plan(onTag, r).adopt.isEmpty())
    }

    @Test fun addedAgainAfterARemoval() {
        val r = KnownList.add(KnownList.remove(t, a), KnownDevice(a, "Phone", "irk"))
        assertTrue(r.knownRemoved.isEmpty())
        assertEquals(1, KnownList.plan(listOf(irk(a, 1)), r).keep.size)
    }

    @Test fun nothingWaits() {
        assertFalse(KnownList.waits(t))
        assertFalse(KnownList.waits(t.copy(knownDevices = emptyList(), knownOnTag = false)))
        assertFalse(KnownList.waits(KnownList.remove(t, a).copy(type = "person")))
    }
}
