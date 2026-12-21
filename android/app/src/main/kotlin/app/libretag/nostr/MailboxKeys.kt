package app.libretag.nostr

import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json
import java.io.File

/**
 * The command mailbox events (kind 4244) this app published, so a pending command can be
 * cancelled with a NIP-09 deletion signed by the same key (PROTOCOL.md 4). That key is sk_n of
 * report [MailboxKey.n] (the signed mailbox, 4.2), derived again when needed, so nothing secret is
 * stored. Kept in the app's
 * private no-backup storage while the command is pending; dropped when the command is
 * acknowledged, after its deletions reached a relay, or when the event has expired anyway.
 */
@Serializable
data class MailboxKey(
    val tracker: String,
    val seq: Int,
    /** id of the 4244 event */
    val id: String,
    /** the event's NIP-40 expiration (unix s) */
    val exp: Long,
    /** cancelled: the deletion still has to reach a relay */
    val cancelled: Boolean = false,
    /** the event's y tags: a bridge claim (kind 24244) with one of them means a bridge is sending it */
    val ys: List<String> = emptyList(),
    /**
     * The report the entry is sealed for: report n (untimed) or the report whose checks it targets
     * (timed). -1: unknown, never treated as obsolete.
     */
    val n: Long = -1,
    /** a timed entry's `at` (unix s); null for an untimed one */
    val at: Long? = null,
    /** a relay accepted it: the entry is out and is not published again while it lives */
    val out: Boolean = false,
)

class MailboxKeys(private val file: File?) {
    private val json = Json { ignoreUnknownKeys = true }
    private val list = mutableListOf<MailboxKey>()

    init {
        file?.takeIf { it.exists() }?.let { f ->
            runCatching { json.decodeFromString(ListSerializer(MailboxKey.serializer()), f.readText()) }
                .getOrNull()?.let { list.addAll(it) }
        }
    }

    /** The key stored for event [id], or null. */
    @Synchronized
    fun byId(id: String): MailboxKey? = list.firstOrNull { it.id == id }

    @Synchronized
    fun add(k: MailboxKey, nowS: Long) {
        list.removeAll { it.exp <= nowS }
        list.add(k)
        save()
    }

    /** Mark every key of command (tracker, seq) as cancelled; returns them. */
    @Synchronized
    fun cancel(tracker: String, seq: Int): List<MailboxKey> {
        var changed = false
        for (i in list.indices) {
            val k = list[i]
            if (k.tracker == tracker && k.seq == seq && !k.cancelled) { list[i] = k.copy(cancelled = true); changed = true }
        }
        if (changed) save()
        return list.filter { it.tracker == tracker && it.seq == seq }
    }

    /**
     * Report [lastN] came in while command (tracker, seq) still waits: mark the entries that can no
     * longer reach the tag as cancelled and return them, so their deletions go out. An untimed entry
     * sealed for an older report waits for a report that is past (a reboot or a long quiet stretch
     * makes the counter jump). A timed entry targets a slot of the grid of the report that signs it
     * (PROTOCOL.md 2.6), which is older than the newest report as long as the tag keeps its anchor:
     * it is obsolete only when the app no longer holds that grid ([grids]: anchor counters and the
     * counters that sign their timed entries). [grids] null: every entry for an older report goes
     * (timed ACKs, which answer one report). The entries for [lastN] itself stay: a bridge may be
     * sending one in this report's window right now, and a deletion arriving during its claim would
     * stop it.
     */
    @Synchronized
    fun obsolete(tracker: String, seq: Int, lastN: Long, grids: Set<Long>? = null): List<MailboxKey> {
        val out = mutableListOf<MailboxKey>()
        for (i in list.indices) {
            val k = list[i]
            val old = if (grids != null && k.at != null) k.n >= 0 && k.n !in grids else k.n in 0 until lastN
            if (k.tracker == tracker && k.seq == seq && !k.cancelled && old) {
                list[i] = k.copy(cancelled = true)
                out += list[i]
            }
        }
        if (out.isNotEmpty()) save()
        return out
    }

    /** Mark the keys of these events of (tracker, seq) as cancelled (a replaced timed ACK); returns them. */
    @Synchronized
    fun cancelIds(tracker: String, seq: Int, ids: Set<String>): List<MailboxKey> {
        val out = mutableListOf<MailboxKey>()
        for (i in list.indices) {
            val k = list[i]
            if (k.tracker == tracker && k.seq == seq && k.id in ids && !k.cancelled) {
                list[i] = k.copy(cancelled = true)
                out += list[i]
            }
        }
        if (out.isNotEmpty()) save()
        return out
    }

    /** A relay took event [id]. */
    @Synchronized
    fun markOut(id: String) {
        val i = list.indexOfFirst { it.id == id }
        if (i >= 0 && !list[i].out) { list[i] = list[i].copy(out = true); save() }
    }

    /**
     * An entry of command (tracker, seq) with all of [ys] is out already (a relay took it, not cancelled, alive
     * for at least another minute): publishing it again would only pile up copies (PROTOCOL.md 4).
     */
    @Synchronized
    fun isOut(tracker: String, seq: Int, ys: Collection<String>, nowS: Long): Boolean = ys.isNotEmpty() &&
        list.any { it.tracker == tracker && it.seq == seq && it.out && !it.cancelled && it.exp > nowS + 60 && it.ys.containsAll(ys) }

    /** Cancelled keys whose deletion has not reached a relay yet and whose event has not expired. */
    @Synchronized
    fun toDelete(nowS: Long): List<MailboxKey> = list.filter { it.cancelled && it.exp > nowS }

    /** Forget the keys of command (tracker, seq): acknowledged, or its deletions are out. */
    @Synchronized
    fun remove(tracker: String, seq: Int, ids: Set<String>? = null) {
        if (list.removeAll { it.tracker == tracker && it.seq == seq && (ids == null || it.id in ids) }) save()
    }

    @Synchronized
    fun prune(nowS: Long) {
        if (list.removeAll { it.exp <= nowS }) save()
    }

    @Synchronized
    fun all(): List<MailboxKey> = list.toList()

    /** y tags of the events of commands still pending (not cancelled), for the claim subscription */
    @Synchronized
    fun pendingYs(nowS: Long): Set<String> = list.filter { !it.cancelled && it.exp > nowS }.flatMap { it.ys }.toSet()

    /** The pending (not cancelled) mailbox key a bridge claim or ACK note for tag [y] belongs to. */
    @Synchronized
    fun keyFor(y: String): MailboxKey? = list.lastOrNull { !it.cancelled && y in it.ys }

    /** The pending (not cancelled) command a bridge claim for tag [y] belongs to. */
    @Synchronized
    fun commandFor(y: String): Pair<String, Int>? = keyFor(y)?.let { it.tracker to it.seq }

    private fun save() {
        val f = file ?: return
        val tmp = File(f.parentFile, f.name + ".tmp")
        tmp.writeText(json.encodeToString(ListSerializer(MailboxKey.serializer()), list))
        tmp.renameTo(f)
    }

    companion object {
        const val KIND_DELETION = 5
        const val KIND_CLAIM = 24244

        /**
         * NIP-09 deletion of one mailbox event, signed by the event's own key: tags
         * ["e", id], ["k", "4244"] and the event's own ["expiration"], so relays drop the deletion
         * together with the event it removes (strfry keeps kind 5 otherwise).
         */
        fun deletion(k: MailboxKey, nowS: Long, commandKind: Int = 4244, derived: ByteArray? = null): NostrEvent? {
            val sk = derived?.takeIf { it.size == 32 } ?: return null
            val tags = listOf(listOf("e", k.id), listOf("k", commandKind.toString()), listOf("expiration", k.exp.toString()))
            return NostrEvent.sign(sk, nowS, KIND_DELETION, tags, "")
        }
    }
}
