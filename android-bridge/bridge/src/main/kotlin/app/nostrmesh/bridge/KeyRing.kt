package app.nostrmesh.bridge

import app.nostrmesh.nostr.NostrEvent
import app.nostrmesh.nostr.hex
import app.nostrmesh.nostr.unhex
import java.io.File
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.ListSerializer
import kotlinx.serialization.json.Json

/**
 * The bridge's own Nostr keys (PROTOCOL.md 4.1 "Bridge key" and "Ephemeral bridge keys").
 *
 * Fixed mode ([ephemeral] false): one stable key signs claims, notes, receipts and announcements.
 *
 * Ephemeral mode (a bridge that moves with its owner, e.g. LibreTag on a phone): every receipt gets a fresh key,
 * and so does every announcement (hourly). A claim, "ack sent" or "miss" note for an entry is signed with the key
 * the entry names in `p` when it names one of ours, else with the current announcement key, which apps and
 * other bridges can check. Every key used stays ours for [KEEP_MS], so an app that addressed an older key still reaches
 * this bridge, and an "ack sent" note's author (the `p` of the next routed entries) stays valid. Nothing links
 * two keys on the relays: a tag owner who reads receipts and claims for his own tags learns where *a* key was,
 * not where the same bridge went next.
 */
class KeyRing(
    private val fixed: ByteArray?,
    val ephemeral: Boolean,
    private val newKey: () -> ByteArray,
    private val clock: () -> Long,
    private val file: File? = null,
) {
    @Serializable
    private data class Stored(val sk: String, val usedMs: Long, val y: String? = null, val ann: Boolean = false)

    private class Key(val sk: ByteArray, val pub: String, var usedMs: Long, val y: String?, val ann: Boolean)

    private val lock = Any()
    private val keys = LinkedHashMap<String, Key>()
    /** report tag y -> pubkey of its receipt key */
    private val byY = HashMap<String, String>()
    @Volatile private var announceKey: Key? = null
    private val json = Json { ignoreUnknownKeys = true }

    init {
        if (fixed != null && !ephemeral) add(fixed, null, ann = true, now = 0L)
        if (ephemeral && fixed != null) load()
    }

    /** Whether this bridge has any key at all (without one: no receipts, no announcement, claims count nowhere). */
    val enabled: Boolean get() = fixed != null

    /** The stable pubkey in fixed mode; null in ephemeral mode (no key stays the bridge's identity). */
    val stablePubkey: String? = if (!ephemeral && fixed != null) NostrEvent.xonly(fixed).hex() else null

    fun isMine(pub: String): Boolean = synchronized(lock) { pub in keys }

    /** The first of [pubs] that is ours, with its index, or null. */
    fun firstMine(pubs: List<String>): String? = synchronized(lock) { pubs.firstOrNull { it in keys } }

    /** Every pubkey of ours (for skipping our own events coming back from the relays). */
    fun pubkeys(): Set<String> = synchronized(lock) { keys.keys.toSet() }

    /** The key for a receipt of report [y]: fresh in ephemeral mode (kept for [KEEP_MS]), else the stable key. */
    fun receiptKey(y: String): ByteArray? {
        if (fixed == null) return null
        if (!ephemeral) return fixed
        val now = clock()
        return synchronized(lock) {
            byY[y]?.let { keys[it] }?.also { it.usedMs = now }?.sk ?: add(newKey(), y, ann = false, now).sk
        }.also { save() }
    }

    /** The key for an announcement: a fresh one each time in ephemeral mode. */
    fun nextAnnounceKey(): ByteArray? {
        if (fixed == null) return null
        if (!ephemeral) return fixed
        val k = synchronized(lock) { add(newKey(), null, ann = true, clock()) }
        announceKey = k
        save()
        return k.sk
    }

    /** The key a claim or a note for an entry naming [p] is signed with (class doc); [y] is kept for the log. */
    @Suppress("UNUSED_PARAMETER")
    fun signingKey(y: String?, p: List<String> = emptyList()): ByteArray? {
        if (fixed == null) return null
        if (!ephemeral) return fixed
        val now = clock()
        val k = synchronized(lock) {
            firstMineLocked(p)?.let { keys[it] } ?: announceKey ?: currentAnnounceLocked()
        } ?: return nextAnnounceKey()
        synchronized(lock) { k.usedMs = now }
        return k.sk
    }

    private fun firstMineLocked(p: List<String>) = p.firstOrNull { it in keys }

    private fun currentAnnounceLocked(): Key? = keys.values.lastOrNull { it.ann }

    /** Drops keys unused for [KEEP_MS] (never the current announcement key). */
    fun prune(now: Long = clock()) {
        if (!ephemeral) return
        var changed = false
        synchronized(lock) {
            val it = keys.values.iterator()
            while (it.hasNext()) {
                val k = it.next()
                if (now - k.usedMs > KEEP_MS && k !== announceKey) {
                    it.remove(); k.y?.let { y -> if (byY[y] == k.pub) byY.remove(y) }; changed = true
                }
            }
            while (keys.size > MAX_KEYS) {
                val k = keys.values.first { it !== announceKey }
                keys.remove(k.pub); k.y?.let { y -> if (byY[y] == k.pub) byY.remove(y) }; changed = true
            }
        }
        if (changed) save()
    }

    private fun add(sk: ByteArray, y: String?, ann: Boolean, now: Long): Key {
        val k = Key(sk, NostrEvent.xonly(sk).hex(), now, y, ann)
        keys[k.pub] = k
        if (y != null) byY[y] = k.pub
        return k
    }

    private fun load() {
        val f = file ?: return
        val list = runCatching { json.decodeFromString(ListSerializer(Stored.serializer()), f.readText()) }.getOrNull() ?: return
        synchronized(lock) {
            for (s in list) {
                val sk = runCatching { s.sk.unhex() }.getOrNull()?.takeIf { it.size == 32 } ?: continue
                add(sk, s.y, s.ann, s.usedMs)
            }
            announceKey = currentAnnounceLocked()
        }
        prune()
    }

    private fun save() {
        val f = file ?: return
        if (!ephemeral) return
        val list = synchronized(lock) { keys.values.map { Stored(it.sk.hex(), it.usedMs, it.y, it.ann) } }
        runCatching {
            f.parentFile?.mkdirs()
            val tmp = File(f.parentFile, f.name + ".tmp")
            tmp.writeText(json.encodeToString(ListSerializer(Stored.serializer()), list))
            tmp.setReadable(false, false); tmp.setReadable(true, true)
            if (!tmp.renameTo(f)) { f.delete(); tmp.renameTo(f) }
        }
    }

    companion object {
        /** A receipt lives 48 h, an entry naming its key a little longer: keys stay ours this long after their last use. */
        const val KEEP_MS = 50 * 3600_000L
        /** Receipts are capped at 120 an hour: 50 h of them, plus announcements. */
        const val MAX_KEYS = 6_200
    }
}
