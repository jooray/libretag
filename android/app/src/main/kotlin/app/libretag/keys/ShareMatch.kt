package app.libretag.keys

import app.libretag.data.Tracker
import app.libretag.proto.LibreTag

/**
 * Whether a share link belongs to a tag the app already has. A link carries the keys of the epoch it was made in, and
 * the key of a later epoch follows from an earlier one, so two links of one tag meet at the later of their epochs.
 */
object ShareMatch {
    /** epochs apart (64 reports each) a link is still compared over; more is not a real link */
    const val MAX_STEPS = 50_000L

    private fun hex(b: ByteArray?) = b?.let { LibreTag.bytesToHex(it) }

    /** [t] is a shared tag and [sh] shares the same one. */
    fun sameShared(t: Tracker, sh: ShareLink.Shared): Boolean {
        if (!t.isShared || kotlin.math.abs(sh.epoch - t.sharedEpoch) > MAX_STEPS) return false
        if (sh.epoch >= t.sharedEpoch) return hex(SharedChain.of(t)?.view(sh.epoch)).equals(sh.view, ignoreCase = true)
        val v = LibreTag.hexToBytes(sh.view) ?: return false
        return hex(SharedChain(sh.epoch, v, null).view(t.sharedEpoch)).equals(t.sharedViewHex, ignoreCase = true)
    }

    /** [sh] shares a tag of ours with the keys [own]. */
    fun ownTag(own: OwnerChain, sh: ShareLink.Shared): Boolean = sh.epoch <= MAX_STEPS && hex(own.view(sh.epoch)).equals(sh.view, ignoreCase = true)

    /**
     * [t] with what [sh] adds: control or full access it did not have, or an earlier epoch. Rights are never lowered:
     * a view link for a tag we control changes nothing, since whoever gave control can't take it back with a link.
     */
    fun merged(t: Tracker, sh: ShareLink.Shared): Tracker {
        val had = t.sharedControl && t.sharedCmdHex.isNotEmpty()
        // the two keys belong to one epoch, so they are taken together: the link's when it brings control the tag
        // lacks, or when it reaches further back without costing control
        val take = if (sh.control) !had || sh.epoch <= t.sharedEpoch else !had && sh.epoch < t.sharedEpoch
        val keys = if (!take) t else t.copy(sharedEpoch = sh.epoch, sharedViewHex = sh.view, sharedCmdHex = sh.cmd ?: "", sharedControl = sh.control)
        return if (sh.usb == null || sh.id == null) keys else keys.copy(sharedUsbHex = sh.usb, sharedIdHex = sh.id)
    }
}
