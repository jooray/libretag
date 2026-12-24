package app.libretag.data

import app.libretag.usb.AnchorEntry

/**
 * Known devices in the app and on the tag. The tag also holds phones it paired with itself (`blepair`, an identity
 * key): the app has no key for them, only the address, so a write reads them from the tag first ([plan]).
 */
object KnownList {
    private fun same(a: String, b: String) = a.equals(b, ignoreCase = true)

    /** the address the app knows an identity-key entry by */
    fun addressOf(a: AnchorEntry): String = a.address ?: "phone"

    /** [d] is known from now on (in place of an entry with the same address). */
    fun add(t: Tracker, d: KnownDevice): Tracker = t.copy(knownDevices = t.knownDevices.filterNot { same(it.address, d.address) } + d,
        knownRemoved = t.knownRemoved.filterNot { same(it, d.address) }, knownOnTag = false)

    /** The device at [address] is not known any more; the tag forgets it at the next write. */
    fun remove(t: Tracker, address: String): Tracker = t.copy(knownDevices = t.knownDevices.filterNot { same(it.address, address) },
        knownRemoved = t.knownRemoved.filterNot { same(it, address) } + address, knownOnTag = false)

    /** The list on the tag differs from the app's: something was added or removed since the last write. */
    fun waits(t: Tracker): Boolean = !t.people && !t.knownOnTag && (t.knownDevices.isNotEmpty() || t.knownRemoved.isNotEmpty())

    /** [keep]: identity keys to write back; [adopt]: those of them the app does not list yet. */
    data class Plan(val keep: List<AnchorEntry>, val adopt: List<AnchorEntry>)

    /** What happens to the identity keys on the tag: one the owner removed in the app goes, every other stays and is shown. */
    fun plan(onTag: List<AnchorEntry>, t: Tracker): Plan {
        val keep = onTag.filter { a -> a.kind == "irk" && a.irkHex != null && t.knownRemoved.none { same(it, addressOf(a)) } }
        val adopt = keep.filter { a -> t.knownDevices.none { it.kind == "irk" && same(it.address, addressOf(a)) } }.distinctBy { addressOf(it).uppercase() }
        return Plan(keep, adopt)
    }

    /** [t] with the phones of [adopt] in its list, named by [name] from the names already taken. */
    fun adopted(t: Tracker, adopt: List<AnchorEntry>, nowMs: Long, name: (List<KnownDevice>) -> String): Tracker =
        adopt.fold(t) { cur, a ->
            if (cur.knownDevices.any { it.kind == "irk" && same(it.address, addressOf(a)) }) cur
            else cur.copy(knownDevices = cur.knownDevices + KnownDevice(addressOf(a), name(cur.knownDevices), "irk", null, nowMs))
        }
}
