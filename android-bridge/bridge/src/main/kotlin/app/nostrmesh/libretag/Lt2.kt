package app.nostrmesh.libretag

import app.nostrmesh.nostr.NostrEvent
import app.nostrmesh.nostr.hex
import app.nostrmesh.nostr.isLowerHex
import app.nostrmesh.nostr.sha256
import app.nostrmesh.nostr.unhex
import kotlinx.serialization.Serializable
import java.util.Base64

/**
 * What a bridge needs of LibreTag LT3 (PROTOCOL.md section 4): nothing secret. Reports and commands
 * are opaque bytes found by their 4-byte tag `x` = `P[0:4]`; the bridge never holds a tracker key.
 */
object Lt2 {
    const val REPORT_LEN = 61
    /** Wi-Fi packet (PROTOCOL.md 2.4, copy j = 4): published as kind 4243 like a report. */
    const val WIFI_LEN = 45
    const val COMMAND_LEN = 29
    /** BLE packet (PROTOCOL.md 2.3, copies j = 5..8): published as kind 4243 like a report. */
    const val BLE_LEN = 141
    const val TAG_LEN = 4

    const val KIND_REPORT = 4243
    const val KIND_COMMAND = 4244
    const val KIND_CLAIM = 24244

    const val REPORT_TTL_S = 14L * 86400
    const val COMMAND_MAX_TTL_MS = 48 * 3600_000L
    /** NIP-09 deletion; with `#k` 4244 it cancels a mailbox entry. */
    const val KIND_DELETION = 5
    const val MAX_DELETE_IDS = 64

    /** LT3 report sealing (PROTOCOL.md 2): the 4 B commitment c to the mailbox key pk_n sits at P[4:8]. */
    const val COMMIT_OFF = 4
    const val COMMIT_LEN = 4

    /**
     * Does the event key [pubkeyHex] fit the commitment of report [p] (PROTOCOL.md 4.2)?
     * c = SHA-256("LT3-mbc" || pk || P[0:4] || P[8:])[0:4] == P[4:8]. One hash per stored key.
     */
    fun commitMatches(pubkeyHex: String, p: ByteArray): Boolean {
        if (p.size != REPORT_LEN) return false
        val pk = pubkeyHex.unhex()?.takeIf { it.size == 32 } ?: return false
        val h = sha256("LT3-mbc".toByteArray() + pk + p.copyOfRange(0, TAG_LEN) + p.copyOfRange(COMMIT_OFF + COMMIT_LEN, p.size))
        return h.copyOf(COMMIT_LEN).contentEquals(p.copyOfRange(COMMIT_OFF, COMMIT_OFF + COMMIT_LEN))
    }

    /** Datagram lengths on #libretag that go up as kind 4243. */
    fun isUplinkPacket(size: Int) = size == REPORT_LEN || size == WIFI_LEN || size == BLE_LEN

    fun tag(p: ByteArray): String = p.copyOf(TAG_LEN).hex()

    /**
     * Variant B report event (also a BLE packet): fresh random key per event, tag `y`, expiration [REPORT_TTL_S].
     * [nowS] is when the radio heard it. When only a range is known, [nowS] is its end (the latest
     * possible time, so apps that query with `since` still see the event) and [approxFromS] its start,
     * sent as `["approx", "<earliest>"]` (PROTOCOL.md 4).
     */
    fun reportEvent(p: ByteArray, nowS: Long, sk: ByteArray, approxFromS: Long? = null): NostrEvent = NostrEvent.sign(
        sk, nowS, KIND_REPORT,
        listOf(listOf("y", tag(p)), listOf("expiration", (nowS + REPORT_TTL_S).toString())) +
            (approxFromS?.let { listOf(listOf("approx", minOf(it, nowS).toString())) } ?: emptyList()),
        Base64.getEncoder().encodeToString(p),
    )

    /**
     * When a kind 4243 was heard: (earliest, latest) unix s, latest null for an exact report. With
     * `["approx", v]` the time lies between v and created_at; a missing or malformed v gives an empty
     * range at created_at that is still approximate. Order-insensitive.
     */
    fun reportTime(ev: NostrEvent): Pair<Long, Long?> {
        val t = ev.tags.firstOrNull { it.isNotEmpty() && it[0] == "approx" } ?: return ev.createdAt to null
        val v = t.getOrNull(1)?.takeIf { it.length in 1..12 && it.all { c -> c in '0'..'9' } }?.toLong() ?: ev.createdAt
        return minOf(v, ev.createdAt) to maxOf(v, ev.createdAt)
    }

    /**
     * Ephemeral "I take x, heard it over h hops" (bridge coordination). An untimed claim of a bridge
     * with a key carries [proof] = SHA-256(P || pubkey) (PROTOCOL.md 4.1, [Market.claimProof]).
     */
    /** A claim; [ack]: for a routed ACK (["a", "1"], no proof), never part of a command's election. */
    fun claimEvent(y: String, hops: Int, nowS: Long, sk: ByteArray, proof: String? = null, ack: Boolean = false): NostrEvent =
        NostrEvent.sign(sk, nowS, KIND_CLAIM,
            listOf(listOf("y", y), listOf("hops", hops.toString())) + listOfNotNull(
                if (ack) listOf("a", "1") else null, proof?.takeIf { !ack }?.let { listOf("proof", it) }), "")

    data class ParsedClaim(val y: String, val hops: Int, val proof: String?, val ack: Boolean = false) {
        /** Claims are kept per (y, ACK or command): an ACK claim never meets a command claim. */
        val key get() = claimKey(y, ack)
    }

    fun claimKey(y: String, ack: Boolean) = if (ack) "a:$y" else y

    /** y, hops, proof and the ACK flag (["a", "1"]) of a claim event, or null. */
    fun parseClaim(ev: NostrEvent): ParsedClaim? {
        if (ev.kind != KIND_CLAIM) return null
        val y = ev.tags.firstOrNull { it.size >= 2 && it[0] == "y" }?.get(1)?.takeIf { isLowerHex(it, TAG_LEN) } ?: return null
        val h = ev.tags.firstOrNull { it.size >= 2 && it[0] == "hops" }?.get(1)?.toIntOrNull()?.takeIf { it in 0..255 } ?: return null
        val proof = ev.tags.firstOrNull { it.size >= 2 && it[0] == "proof" }?.get(1)?.takeIf { isLowerHex(it, 32) }
        val ack = ev.tags.any { it.size >= 2 && it[0] == "a" && it[1] == "1" }
        return ParsedClaim(y, h, proof, ack)
    }

    /** (y, content) of a report event seen on a relay, or null. */
    fun parseReport(ev: NostrEvent): Pair<String, String>? {
        if (ev.kind != KIND_REPORT) return null
        val y = ev.tags.firstOrNull { it.size >= 2 && it[0] == "y" }?.get(1)?.takeIf { isLowerHex(it, TAG_LEN) } ?: return null
        return y to ev.content
    }
}

/**
 * Bridge election (PROTOCOL.md 4, 4.1): the lowest (index in the entry's p, hops, SHA-256(pubkey || x))
 * wins. [wins] gets only the claims that count (the caller filters them); [index] is 0 for everyone
 * on an open entry and len(p) for a bridge the entry does not name.
 */
object Election {
    data class Claim(val pubkey: String, val hops: Int, val proof: String? = null)

    private data class Rank(val index: Int, val hops: Int, val hash: String)

    private fun rank(c: Claim, y: String, index: (String) -> Int) =
        Rank(index(c.pubkey), c.hops, sha256((c.pubkey.unhex() ?: ByteArray(32)) + (y.unhex() ?: ByteArray(4))).hex())

    private val order = compareBy<Rank>({ it.index }, { it.hops }, { it.hash })

    fun wins(mine: Claim, others: Collection<Claim>, y: String, index: (String) -> Int = { 0 }): Boolean =
        place(mine, others, y, index) == 0

    /** This bridge's place among the counted claims: 0 won, 1 the runner-up (an ACK takeover), ... */
    fun place(mine: Claim, others: Collection<Claim>, y: String, index: (String) -> Int = { 0 }): Int {
        val me = rank(mine, y, index)
        return others.filter { it.pubkey != mine.pubkey }.count { order.compare(rank(it, y, index), me) < 0 }
    }
}

/** Claims heard from other bridges, per y, for a couple of minutes. */
class Claims(private val ttlMs: Long = 120_000, private val cap: Int = 5_000) {
    private val byY = LinkedHashMap<String, MutableList<Pair<Long, Election.Claim>>>()

    @Synchronized
    fun add(y: String, claim: Election.Claim, now: Long) {
        prune(now)
        val l = byY.getOrPut(y) { mutableListOf() }
        if (l.none { it.second.pubkey == claim.pubkey }) l.add(now to claim)
        while (byY.size > cap) byY.remove(byY.keys.first())
    }

    @Synchronized
    fun of(y: String, now: Long): List<Election.Claim> {
        prune(now)
        return byY[y].orEmpty().map { it.second }
    }

    private fun prune(now: Long) {
        val it = byY.entries.iterator()
        while (it.hasNext()) {
            val e = it.next()
            e.value.removeAll { now - it.first > ttlMs }
            if (e.value.isEmpty()) it.remove()
        }
    }
}

/**
 * Uplink dedup (SPEC 6.2 "B with dedup in the gateway"): which relays already carry a report event
 * with this y **and** this content. Content too, or a forged event under a stolen tag would
 * silence honest bridges.
 */
class UplinkDedup(private val ttlMs: Long = 3600_000L, private val cap: Int = 50_000) {
    private class Seen(val firstMs: Long, val relays: MutableSet<String> = mutableSetOf())
    private val seen = LinkedHashMap<String, Seen>()

    private fun key(y: String, content: String) = "$y:$content"

    @Synchronized
    fun saw(y: String, content: String, relay: String, now: Long) {
        prune(now)
        seen.getOrPut(key(y, content)) { Seen(now) }.relays.add(relay)
        while (seen.size > cap) seen.remove(seen.keys.first())
    }

    @Synchronized
    fun relays(y: String, content: String, now: Long): Int {
        prune(now)
        return seen[key(y, content)]?.relays?.size ?: 0
    }

    private fun prune(now: Long) {
        val it = seen.entries.iterator()
        while (it.hasNext()) {
            if (now - it.next().value.firstMs > ttlMs) it.remove() else break
        }
    }
}

@Serializable
data class StoredCommand(
    val id: String,
    val ys: List<String>,
    val flood: Boolean,
    val payload: String,
    val knownAtMs: Long,
    val expiresAtMs: Long,
    val createdAt: Long,
    val at: Long? = null,
    val via: String? = null,
    val pubkey: String = "",
    val relay: String? = null,
    val group: String? = null,
    /** PROTOCOL.md 4.1: binding route, named bridges, network. */
    val route: String = "flood",
    val p: List<String> = emptyList(),
    val r: String? = null,
    /** Every `via` of the entry (copies of the anchor, or the path record of a ROUTED tag). */
    val vias: List<String> = emptyList(),
    /** ACK entry (`["a", "1"]`, PROTOCOL.md 4.3). */
    val ack: Boolean = false,
    /** `["fb", "0"]`: no flood fallback. */
    val fb: Boolean = true,
    /** `["blind", "1"]`: a timed LOST entry flooded without `via` heard. */
    val blind: Boolean = false,
)

/** Untimed entry [id] of group [g] named report tag [y] (R34: an answer is a y of another entry). */
@Serializable
data class StoredGroupY(val g: String, val y: String, val id: String, val atMs: Long)

@Serializable
data class StoredSent(val pubkey: String, val atMs: Long)

/** An anchor (PROTOCOL.md 4.2): key [pubkey] named report tag [y] first at [knownAtMs]. */
@Serializable
data class StoredAnchor(val y: String, val pubkey: String, val id: String, val knownAtMs: Long, val expiresAtMs: Long)

/** Key [pubkey] fitted the commitment of report [x] at [atMs]. */
@Serializable
data class StoredLock(val x: String, val pubkey: String, val atMs: Long)

@Serializable
data class StoredTimedTx(val via: String, val atMs: Long)

@Serializable
data class StoredMailbox(
    val commands: List<StoredCommand> = emptyList(),
    val done: Map<String, Long> = emptyMap(),
    /** "event id/deletion pubkey" -> when the NIP-09 deletion arrived. */
    val cancelled: Map<String, Long> = emptyMap(),
    /** Transmitted entries (a later deletion is too late). */
    val sent: Map<String, StoredSent> = emptyMap(),
    /** SHA-256 (hex) of every Pc transmitted or heard on air -> when: an identical Pc goes once. */
    val sentPayloads: Map<String, Long> = emptyMap(),
    /** Own timed transmissions (per-via gap, hourly cap). */
    val timedTx: List<StoredTimedTx> = emptyList(),
    /** Command groups whose tracker answered -> when. */
    val doneGroups: Map<String, Long> = emptyMap(),
    /** Signed mailbox (PROTOCOL.md 4.2): anchors and locked keys. */
    val anchors: List<StoredAnchor> = emptyList(),
    val locks: List<StoredLock> = emptyList(),
    val groupYs: List<StoredGroupY> = emptyList(),
    /** Blind LOST sends per `via` (at most [QuietMesh.BLIND_PER_DAY] in 24 h). */
    val blindTx: List<StoredTimedTx> = emptyList(),
)

/**
 * Pending LT2 commands by report tag (kind 4244). A command is sent only if the bridge knew it
 * before it heard the report (or as a late entry), only from a key the report locked (signed
 * mailbox, PROTOCOL.md 4.2: [lockCandidates], [lock], [locked]), once per report and key, and never
 * after its expiration (at most 48 h). Anchors (content "") are kept apart ([addAnchor]).
 *
 * Timed entries (0.7 checks, [Command.at] set) never answer a report: they go out at `at` along the
 * path stored for [Command.via] ([dueTimed]). A NIP-09 deletion signed by the event's own key
 * cancels an entry that has not gone out yet ([cancel]); the deletion is remembered, so the event
 * arriving later is not added again.
 *
 * Limits (PROTOCOL.md 4, "Limits", same as host/src/nostrmesh/ledger.py): at most [add]'s
 * `perViaMax` timed entries per `via` (earlier seen stay), one source relay holds at most
 * `relayShare` of [cap] tags, and a full mailbox evicts the oldest inserted. An identical Pc goes out once ([payloadSent]); groups whose tracker answered are closed
 * ([closeGroup]).
 */
class Mailbox(private val cap: Int = DEFAULT_CAP) {
    class Command(
        val id: String,
        val ys: List<String>,
        val flood: Boolean,
        val payload: ByteArray,
        val knownAtMs: Long,
        val expiresAtMs: Long,
        val createdAt: Long,
        /** Timed entry: transmit at this unix second. */
        val at: Long? = null,
        /** Timed entry: x of the report whose path to use. */
        val via: String? = null,
        /** Author of the 4244 event: the mailbox key of its report; a deletion must come from the same key. */
        val pubkey: String = "",
        /** The relay it came from first (per-relay quota). */
        val relay: String? = null,
        /** ["g"]: all entries of one command. */
        val group: String? = null,
        /** The most the entry asks for ("near", "direct", "flood"). */
        val route: String = "flood",
        /** Bridges that may send it, in order of preference; empty = open. */
        val p: List<String> = emptyList(),
        /** The tag's network. */
        val r: String? = null,
        /** Every `via` tag: copies of the anchor for a timed entry, the path record of a ROUTED tag. */
        val vias: List<String> = listOfNotNull(via),
        /** ACK entry: [payload] is the near form (13 B), near || routed (26 B), or the routed form. */
        val ack: Boolean = false,
        /** `["fb", "0"]` turns the flood fallback off. */
        val fb: Boolean = true,
        /** Blind LOST: flood at `at` without having heard `via` (it names this bridge in `p`). */
        val blind: Boolean = false,
    ) {
        val timed get() = at != null
        /** Any bridge may send it (no p). */
        val open get() = p.isEmpty()
        /** An anchor (PROTOCOL.md 4.2): content "", names the next reports' tags, carries no command. */
        val anchor get() = payload.isEmpty()

        fun withYs(ys: List<String>) = Command(id, ys, flood, payload, knownAtMs, expiresAtMs, createdAt, at, via, pubkey,
            relay, group, route, p, r, vias, ack, fb, blind)

        /**
         * The `done` key of tag [y]: keyed per report/slot tag AND author pubkey so a foreign
         * timed entry with the same `y` can never close the owner's slot; ACKs stay in their own
         * namespace (`a:`).
         */
        fun doneKey(y: String) = (if (ack) "a:" else "") + "$y:$pubkey"

        /** The forms of an ACK entry (near, both, routed), or null. */
        val ackForms: String? get() = if (ack) QuietMesh.ackForms(payload.size, route) else null
    }

    enum class Cancel { CANCELLED, SENT, OTHER_KEY, UNKNOWN }

    private val byId = LinkedHashMap<String, Command>()
    private val byY = HashMap<String, MutableList<Command>>()
    /** y -> when it was handled (sent, given up, sent by another bridge or heard on air): never twice. */
    private val done = LinkedHashMap<String, Long>()
    /**
     * Taken for delivery (claim or `at` pending), not transmitted yet: a deletion still stops it. Its tags are not in
     * [done] yet: the command that replaces it in that time is for the same report and must still go out.
     */
    private val inFlight = LinkedHashMap<String, Command>()
    private val sent = LinkedHashMap<String, StoredSent>()
    private val cancelled = LinkedHashMap<String, Long>()
    /** Deletions pushed out by the cap since start (a flood of deletions): the bridge then checks each entry. */
    var cancelEvicted = 0L
        @Synchronized get
        private set
    private val sentPayloads = LinkedHashMap<String, Long>()
    private val timedTx = ArrayDeque<StoredTimedTx>()
    private val doneGroups = LinkedHashMap<String, Long>()
    /** y -> (pubkey -> anchor), first seen first. */
    private val anchors = LinkedHashMap<String, LinkedHashMap<String, StoredAnchor>>()
    /** x -> (pubkey -> when locked, or last used: R33). */
    private val locks = LinkedHashMap<String, LinkedHashMap<String, Long>>()
    /** group -> (y -> untimed entry id): which entry of a group named which report tag (R34). */
    private val groupYs = LinkedHashMap<String, LinkedHashMap<String, Pair<String, Long>>>()
    private val blindTx = ArrayDeque<StoredTimedTx>()
    private var tags = 0

    val size: Int @Synchronized get() = byId.size
    val tagCount: Int @Synchronized get() = tags

    /** True when the entry is new and stays after the limits (see the class comment). */
    @Synchronized
    fun add(c: Command, now: Long, perViaMax: Int? = null, relayShare: Double? = null): Boolean {
        prune(now)
        if (byId.containsKey(c.id) || inFlight.containsKey(c.id) || sent.containsKey(c.id) || c.expiresAtMs <= now) return false
        if (isCancelled(c.id, c.pubkey)) return false
        if (c.ys.all { c.doneKey(it) in done }) return false
        byId[c.id] = c
        c.ys.forEach { byY.getOrPut(it) { mutableListOf() }.add(c) }
        tags += c.ys.size
        if (!c.timed && !c.ack && c.group != null) noteGroupYs(c.group, c.ys, c.id, now)
        if (c.timed && perViaMax != null && perViaMax > 0) {
            byId.values.filter { it.timed && it.via == c.via }
                .sortedWith(compareBy<Command>({ it.knownAtMs }, { it.id }))
                .drop(perViaMax).forEach { remove(it) }
        }
        if (c.relay != null && relayShare != null && relayShare > 0) evict((cap * relayShare).toInt()) { it.relay == c.relay }
        evict(cap) { true }
        return byId.containsKey(c.id)
    }

    /** Drops whole entries matching [which]: oldest inserted first, until at most [limit] tags remain. */
    private fun evict(limit: Int, which: (Command) -> Boolean) {
        var count = byId.values.filter(which).sumOf { it.ys.size }
        if (count <= limit) return
        for (c in byId.values.filter(which).sortedBy { it.knownAtMs }) {
            if (count <= limit) break
            remove(c)
            count -= c.ys.size
        }
    }

    @Synchronized
    fun relayTags(relay: String) = byId.values.filter { it.relay == relay }.sumOf { it.ys.size }

    // ------------------------------------------------------------------ signed mailbox (PROTOCOL.md 4.2)

    /**
     * Remembers that key [pubkey] named tag [y] in an anchor. The first time counts; a later anchor of the
     * same key only extends the expiration. At most [cap] anchors in all, the oldest go first. True if new.
     */
    @Synchronized
    fun addAnchor(y: String, pubkey: String, id: String, knownAtMs: Long, expiresAtMs: Long): Boolean {
        val m = anchors.getOrPut(y) { LinkedHashMap() }
        val old = m[pubkey]
        if (old != null) {
            if (expiresAtMs > old.expiresAtMs) m[pubkey] = old.copy(expiresAtMs = expiresAtMs)
            return false
        }
        m[pubkey] = StoredAnchor(y, pubkey, id, knownAtMs, expiresAtMs)
        var count = anchors.values.sumOf { it.size }
        while (count > cap) {
            val oldest = anchors.values.flatMap { it.values }.minByOrNull { it.knownAtMs } ?: break
            anchors[oldest.y]?.remove(oldest.pubkey)
            if (anchors[oldest.y]?.isEmpty() == true) anchors.remove(oldest.y)
            count--
        }
        return true
    }

    @Synchronized
    fun anchorCount() = anchors.values.sumOf { it.size }

    /** Distinct keys that named report tag [y] (anchors and untimed entries). */
    @Synchronized
    fun keysOfY(y: String): Set<String> =
        anchors[y].orEmpty().keys + byY[y].orEmpty().filter { !it.timed }.map { it.pubkey }

    /** Keys that named tag [x] at [beforeMs] or earlier (an anchor or an untimed entry): they may lock. */
    @Synchronized
    fun lockCandidates(x: String, beforeMs: Long, now: Long): Set<String> =
        anchors[x].orEmpty().values.filter { it.knownAtMs <= beforeMs && it.expiresAtMs > now }.map { it.pubkey }.toSet() +
            (byY[x].orEmpty() + inFlight.values.filter { x in it.ys }).filter { !it.timed && it.knownAtMs <= beforeMs }
                .map { it.pubkey }

    /** True when [pubkey] is newly locked for report [x]. */
    @Synchronized
    fun lock(x: String, pubkey: String, now: Long): Boolean {
        val m = locks.getOrPut(x) { LinkedHashMap() }
        if (m.containsKey(pubkey)) return false
        m[pubkey] = now
        while (locks.size > cap) locks.remove(locks.keys.first())
        return true
    }

    /** A use of the path record of [x] (an ACK or command along it) restarts the lifetime of its locks (R33). */
    @Synchronized
    fun touchLocks(x: String, now: Long) {
        locks[x]?.let { m -> m.keys.toList().forEach { m[it] = maxOf(m[it] ?: 0L, now) } }
    }

    private fun noteGroupYs(g: String, ys: List<String>, id: String, now: Long) {
        val m = groupYs.getOrPut(g) { LinkedHashMap() }
        ys.forEach { y -> if (y !in m) m[y] = id to now }
        while (groupYs.size > 20_000) groupYs.remove(groupYs.keys.first())
    }

    /** The untimed entry of group [g] that named report tag [y], or null. */
    @Synchronized
    fun groupEntryOf(g: String, y: String): String? = groupYs[g]?.get(y)?.first

    /** The report tags the untimed entries of group [g] named -> the entry. */
    @Synchronized
    fun groupYsOf(g: String): Map<String, String> = groupYs[g]?.mapValues { it.value.first }.orEmpty()

    /** Groups one of whose untimed entries named report tag [y] (sent or still waiting). */
    @Synchronized
    fun groupsNaming(y: String): List<String> = groupYs.filter { y in it.value }.keys.toList()

    @Synchronized
    fun addBlindTx(via: String, now: Long) {
        blindTx.addLast(StoredTimedTx(via, now))
        while (blindTx.size > 1000) blindTx.removeFirst()
    }

    @Synchronized
    fun blindTxSince(via: String, sinceMs: Long) = blindTx.count { it.via == via && it.atMs >= sinceMs }

    @Synchronized
    fun blindTxTotalSince(sinceMs: Long) = blindTx.count { !it.via.startsWith("pk:") && it.atMs >= sinceMs }

    @Synchronized
    fun locked(x: String): Set<String> = locks[x]?.keys?.toSet().orEmpty()

    /** After report [x] locked its keys: unsent entries for it from any key not in [keep] can never go out. */
    @Synchronized
    fun dropUnlocked(x: String, keep: Set<String>): Int {
        val drop = byId.values.filter { c -> ((!c.timed && x in c.ys) || (c.timed && x in c.vias)) && c.pubkey !in keep }
        drop.forEach { remove(it) }
        return drop.size
    }

    // ------------------------------------------------------------------ A6, A3/A4, groups

    @Synchronized
    fun payloadSent(payload: ByteArray) = sentPayloads.containsKey(sha256(payload).hex())

    @Synchronized
    fun markPayloadSent(payload: ByteArray, now: Long) {
        sentPayloads[sha256(payload).hex()] = now
        while (sentPayloads.size > cap) sentPayloads.remove(sentPayloads.keys.first())
    }

    @Synchronized
    fun addTimedTx(via: String, now: Long) {
        timedTx.addLast(StoredTimedTx(via, now))
        while (timedTx.size > 1000) timedTx.removeFirst()
    }

    @Synchronized
    fun lastTimedTx(via: String): Long? = timedTx.filter { it.via == via }.maxOfOrNull { it.atMs }

    @Synchronized
    fun timedTxSince(sinceMs: Long) = timedTx.count { it.atMs >= sinceMs }

    @Synchronized
    fun groupDone(g: String) = doneGroups.containsKey(g)

    /** Marks group [g] answered and drops its timed entries that have not gone out (also those waiting for `at`). */
    @Synchronized
    fun closeGroup(g: String, now: Long): Int {
        doneGroups[g] = now
        while (doneGroups.size > cap) doneGroups.remove(doneGroups.keys.first())
        val drop = (byId.values + inFlight.values).filter { it.timed && it.group == g }.distinctBy { it.id }
        drop.forEach { remove(it); inFlight.remove(it.id) }
        return drop.size
    }

    /** Groups with an untimed entry for tag [y] (a report with this x is the tracker's own). */
    @Synchronized
    fun groupsOfY(y: String): List<String> = byY[y].orEmpty().filter { !it.timed && !it.ack }.mapNotNull { it.group }.distinct()

    /** Timed entries of [g] still waiting (in the mailbox or in flight). */
    @Synchronized
    fun groupTimed(g: String): List<Command> = (byId.values + inFlight.values).filter { it.timed && it.group == g }.distinctBy { it.id }

    @Synchronized
    fun groupHasUntimedY(g: String, y: String) = groupEntryOf(g, y) != null

    /**
     * Per key in [keys] (the keys report [y] locked), the command for tag [y] heard at [heardAtMs], known
     * before then and one that [allowed] (its route) lets this bridge send; of several commands the newest (created_at),
     * then the one seen first.
     * A key already answered for [y] gets nothing. Timed entries never match.
     */
    @Synchronized
    fun match(
        y: String, heardAtMs: Long, now: Long, keys: Set<String>, ack: Boolean = false, allowed: (Command) -> Boolean = { true },
    ): List<Command> {
        val live = byY[y].orEmpty().filter {
            !it.timed && it.ack == ack && it.pubkey in keys && it.doneKey(y) !in done && !underWay(it, y) &&
                (ack || it.knownAtMs < heardAtMs) && it.expiresAtMs > now
        }
        // per key only its newest entries (highest created_at; PROTOCOL.md 4.2, F6): an older command left next to
        // its replacement (a lost deletion, a second phone) never goes first. ACK entries keep the first seen.
        val newest = live.groupBy { it.pubkey }.mapValues { (_, l) -> l.maxOf { it.createdAt } }
        return live.filter { (ack || it.createdAt == newest[it.pubkey]) && allowed(it) }
            .sortedWith(compareBy<Command>({ it.knownAtMs }, { it.id }))
            .distinctBy { it.pubkey }
    }

    /** An entry of the same key for tag [y] is being delivered, and [c] does not replace it (an ACK never does). */
    private fun underWay(c: Command, y: String) =
        inFlight.values.any { it.doneKey(y) == c.doneKey(y) && y in it.ys && (c.ack || it.createdAt >= c.createdAt) }

    /** An untimed entry waits under tag [y]. */
    @Synchronized
    fun hasUntimed(y: String) = byY[y].orEmpty().any { !it.timed && !it.ack }

    /** Drops [c] without closing its tags (an entry this bridge may not send: the y stays for a nearer bridge). */
    @Synchronized
    fun discard(c: Command) {
        remove(c)
    }

    /** The earliest `at` (ms) of an unexpired timed entry still waiting, or null. */
    @Synchronized
    fun nextTimedAtMs(now: Long): Long? =
        byId.values.filter { c -> c.at != null && c.expiresAtMs > now && c.ys.none { c.doneKey(it) in done } }.minOfOrNull { it.at!! * 1000 }

    /** How long before [t] the earliest of [keys] named [x] (field log `lead_s`), or null. */
    @Synchronized
    fun keyLeadMs(x: String, keys: Set<String>, t: Long): Long? {
        val known = anchors[x].orEmpty().values.filter { it.pubkey in keys }.map { it.knownAtMs } +
            (byY[x].orEmpty() + inFlight.values.filter { x in it.ys }).filter { !it.timed && it.pubkey in keys }.map { it.knownAtMs }
        return known.minOrNull()?.let { t - it }
    }

    /** Unexpired timed entries with `at` <= [untilMs] none of whose tags were answered, earliest first. */
    @Synchronized
    fun dueTimed(untilMs: Long, now: Long): List<Command> =
        byId.values.filter { c ->
            c.at != null && c.at * 1000 <= untilMs && c.expiresAtMs > now && c.ys.none { c.doneKey(it) in done || underWay(c, it) }
        }.sortedWith(compareBy<Command>({ it.at }, { -it.createdAt }, { it.id }))

    /**
     * Takes [c] out for delivery, with the older entries of its key for the same tags. It stays in flight until
     * [markSent], [release] or [reopen].
     */
    @Synchronized
    fun take(c: Command) {
        dropSiblings(c)
        remove(c)
        inFlight[c.id] = c
        while (inFlight.size > 1024) inFlight.remove(inFlight.keys.first())
    }

    /** A held or in-flight entry by id. */
    @Synchronized
    fun command(id: String): Command? = byId[id] ?: inFlight[id]

    /** Still waiting to be transmitted (not cancelled, not sent, not given up). */
    @Synchronized
    fun pending(id: String) = inFlight.containsKey(id) || byId.containsKey(id)

    @Synchronized
    fun wasSent(id: String) = sent.containsKey(id)

    @Synchronized
    fun markSent(c: Command, now: Long) {
        inFlight.remove(c.id)
        close(c, now)
        remove(c)
        sent[c.id] = StoredSent(c.pubkey, now)
        while (sent.size > cap) sent.remove(sent.keys.first())
    }

    /** Closes the tags of [c]: one downlink per x and key, so nothing else of the key goes out for them. */
    private fun close(c: Command, now: Long) {
        c.ys.forEach { done[c.doneKey(it)] = now }
        dropSiblings(c)
    }

    /** Other commands under the same tags from the same key are for the same report. */
    private fun dropSiblings(c: Command) =
        c.ys.flatMap { byY[it].orEmpty() }.distinct().filter { it.ack == c.ack && it.pubkey == c.pubkey }.forEach { remove(it) }

    /**
     * Delivery given up (lost the election, missed `at`) or settled by another bridge's send: closes the tags. Nothing
     * for an entry that was cancelled meanwhile: the one that replaced it still goes out.
     */
    @Synchronized
    fun release(c: Command, now: Long) {
        if (inFlight.remove(c.id) == null && !byId.containsKey(c.id)) return
        close(c, now)
    }

    /**
     * An untimed command that did not go out (radio refused, deletions unchecked, round lost without a note) waits for
     * the next copy of its report again (PROTOCOL.md 4.1), unless it was cancelled, sent or expired meanwhile.
     */
    @Synchronized
    fun reopen(c: Command, now: Long) {
        if (inFlight.remove(c.id) == null || c.expiresAtMs <= now || c.ys.all { c.doneKey(it) in done }) return
        byId[c.id] = c
        c.ys.forEach { byY.getOrPut(it) { mutableListOf() }.add(c) }
        tags += c.ys.size
    }

    /**
     * True when a newer untimed command of the same key for one of [c]'s tags came while [c] was under way, or its
     * tags were closed meanwhile (the newer one went out first): the owner replaced it, and only its deletion is
     * missing (PROTOCOL.md 4). [c] is dropped and its tags stay as they are for the newer one, which has its own
     * delivery. The own send of [c] closes the tags only afterwards ([markSent]).
     */
    @Synchronized
    fun dropReplaced(c: Command): Boolean {
        if (c.timed || c.ack) return false
        val replaced = c.ys.any { c.doneKey(it) in done } || (c.ys.flatMap { byY[it].orEmpty() } + inFlight.values).any { o ->
            !o.timed && !o.ack && o.pubkey == c.pubkey && o.createdAt > c.createdAt && o.ys.any { it in c.ys }
        }
        if (replaced) inFlight.remove(c.id)
        return replaced
    }

    /** Someone else's radio sent this command payload: drop it here. */
    @Synchronized
    fun heardOnAir(payload: ByteArray, now: Long): Command? {
        markPayloadSent(payload, now)
        val c = (byId.values + inFlight.values).firstOrNull { it.payload.contentEquals(payload) } ?: return null
        take(c)
        markSent(c, now)
        return c
    }

    @Synchronized
    fun isCancelled(id: String, pubkey: String) = cancelled.containsKey("$id/$pubkey")

    /**
     * Applies a NIP-09 deletion of event [id] signed by [pubkey] and remembers it (also when the
     * event has not arrived yet: [Cancel.UNKNOWN]).
     */
    @Synchronized
    fun cancel(id: String, pubkey: String, now: Long): Cancel {
        val c = byId[id] ?: inFlight[id]
        val author = c?.pubkey ?: sent[id]?.pubkey
        if (author != null && author != pubkey) return Cancel.OTHER_KEY
        cancelled["$id/$pubkey"] = now
        while (cancelled.size > cap) { cancelled.remove(cancelled.keys.first()); cancelEvicted++ }
        return when {
            sent.containsKey(id) -> Cancel.SENT
            c == null -> Cancel.UNKNOWN
            else -> {
                remove(c)
                inFlight.remove(id)
                Cancel.CANCELLED
            }
        }
    }

    private fun remove(c: Command) {
        if (byId.remove(c.id) == null) return
        tags -= c.ys.size
        c.ys.forEach { y -> byY[y]?.let { it.remove(c); if (it.isEmpty()) byY.remove(y) } }
    }

    @Synchronized
    fun prune(now: Long) {
        byId.values.filter { it.expiresAtMs <= now }.forEach { remove(it) }
        inFlight.values.removeAll { it.expiresAtMs <= now }
        val it = done.entries.iterator()
        while (it.hasNext()) if (now - it.next().value > Lt2.COMMAND_MAX_TTL_MS) it.remove()
        sent.entries.removeAll { now - it.value.atMs > Lt2.COMMAND_MAX_TTL_MS }
        cancelled.entries.removeAll { now - it.value > KEEP_DELETION_MS }
        sentPayloads.entries.removeAll { now - it.value > KEEP_CANCELLED_MS }
        doneGroups.entries.removeAll { now - it.value > KEEP_CANCELLED_MS }
        while (timedTx.isNotEmpty() && now - timedTx.first().atMs > 2 * 3600_000L) timedTx.removeFirst()
        anchors.values.forEach { m -> m.values.removeAll { it.expiresAtMs <= now } }
        anchors.values.removeAll { it.isEmpty() }
        locks.values.forEach { m -> m.values.removeAll { now - it > LOCK_TTL_MS } }
        locks.values.removeAll { it.isEmpty() }
        groupYs.values.forEach { m -> m.values.removeAll { now - it.second > Lt2.COMMAND_MAX_TTL_MS } }
        groupYs.values.removeAll { it.isEmpty() }
        while (blindTx.isNotEmpty() && now - blindTx.first().atMs > 86400_000L) blindTx.removeFirst()
    }

    @Synchronized
    fun export(): StoredMailbox = StoredMailbox(
        (byId.values + inFlight.values).map {
            StoredCommand(it.id, it.ys, it.flood, Base64.getEncoder().encodeToString(it.payload), it.knownAtMs,
                it.expiresAtMs, it.createdAt, it.at, it.via, it.pubkey, it.relay, it.group, it.route, it.p, it.r,
                it.vias, it.ack, it.fb, it.blind)
        },
        done.toMap(),
        cancelled.toMap(),
        sent.toMap(),
        sentPayloads.toMap(),
        timedTx.toList(),
        doneGroups.toMap(),
        anchors.values.flatMap { it.values },
        locks.flatMap { (x, m) -> m.map { (pk, t) -> StoredLock(x, pk, t) } },
        groupYs.flatMap { (g, m) -> m.map { (y, v) -> StoredGroupY(g, y, v.first, v.second) } },
        blindTx.toList(),
    )

    @Synchronized
    fun restore(s: StoredMailbox, now: Long) {
        byId.clear(); byY.clear(); done.clear(); inFlight.clear(); sent.clear(); cancelled.clear(); tags = 0
        sentPayloads.clear(); timedTx.clear(); doneGroups.clear(); anchors.clear(); locks.clear(); groupYs.clear(); blindTx.clear()
        s.groupYs.filter { now - it.atMs <= Lt2.COMMAND_MAX_TTL_MS }.sortedBy { it.atMs }.forEach { noteGroupYs(it.g, listOf(it.y), it.id, it.atMs) }
        s.blindTx.filter { now - it.atMs <= 86400_000L }.sortedBy { it.atMs }.forEach { blindTx.addLast(it) }
        s.anchors.filter { it.expiresAtMs > now }.sortedBy { it.knownAtMs }
            .forEach { addAnchor(it.y, it.pubkey, it.id, it.knownAtMs, it.expiresAtMs) }
        s.locks.filter { now - it.atMs <= LOCK_TTL_MS }.sortedBy { it.atMs }.forEach { lock(it.x, it.pubkey, it.atMs) }
        s.sentPayloads.filter { now - it.value <= KEEP_CANCELLED_MS }.forEach { (k, t) -> sentPayloads[k] = t }
        s.doneGroups.filter { now - it.value <= KEEP_CANCELLED_MS }.forEach { (k, t) -> doneGroups[k] = t }
        s.timedTx.filter { now - it.atMs <= 2 * 3600_000L }.sortedBy { it.atMs }.forEach { timedTx.addLast(it) }
        s.cancelled.filter { now - it.value <= KEEP_DELETION_MS }.forEach { (k, t) -> cancelled[k] = t }
        s.sent.filter { now - it.value.atMs <= Lt2.COMMAND_MAX_TTL_MS }.forEach { (k, v) -> sent[k] = v }
        s.done.filter { now - it.value <= Lt2.COMMAND_MAX_TTL_MS }.forEach { (y, t) -> done[y] = t }
        for (c in s.commands) {
            val p = runCatching { Base64.getDecoder().decode(c.payload) }.getOrNull() ?: continue
            // an entry in flight when the bridge stopped was not sent: it waits again
            add(Command(c.id, c.ys, c.flood, p, c.knownAtMs, c.expiresAtMs, c.createdAt, c.at, c.via, c.pubkey, c.relay, c.group,
                c.route, c.p, c.r, c.vias.ifEmpty { listOfNotNull(c.via) }, c.ack, c.fb, c.blind), now)
        }
    }

    companion object {
        /** Tags in all (PROTOCOL.md 4.1 "Mailbox size"; was 10,000). */
        const val DEFAULT_CAP = 200_000
        const val MAX_TAGS_PER_EVENT = 16
        /** A deletion is remembered as long as the entry it cancels can live (48 h), then dropped (PROTOCOL.md 4). */
        const val KEEP_DELETION_MS = 50L * 3600_000
        /** Payloads sent and groups done are remembered this long. */
        const val KEEP_CANCELLED_MS = 30L * 86400_000
        /** Locks are kept two days (the longest timed entry is 25 h after its report). */
        const val LOCK_TTL_MS = 2L * 86400_000

        const val GROUP_BYTES = 8

        /**
         * A kind 4244 event as a command or an anchor (empty content, [Command.anchor]), or null (the
         * signature is checked by the caller). An entry with `at` needs a `via` tag; it is refused when
         * [timed] is off or `at` is more than [maxLateMs] past; an anchor never has `at`. A `g` tag must be
         * 16 lowercase hex. created_at at most [futureMaxMs] ahead. No `["v", "3"]` or
         * malformed targeting ([Market.targeting]) makes the event invalid.
         */
        fun parse(
            ev: NostrEvent, nowMs: Long, timed: Boolean = true, maxLateMs: Long = 60_000,
            futureMaxMs: Long = 60_000, relay: String? = null,
        ): Command? {
            if (ev.kind != Lt2.KIND_COMMAND) return null
            val ys = ev.tags.filter { it.size >= 2 && it[0] == "y" && isLowerHex(it[1], Lt2.TAG_LEN) }.map { it[1] }.distinct()
            if (ys.isEmpty() || ys.size > MAX_TAGS_PER_EVENT) return null
            val group = ev.tags.firstOrNull { it.size >= 2 && it[0] == "g" }?.get(1)
            if (group != null && !isLowerHex(group, GROUP_BYTES)) return null
            val createdMs = ev.createdAt * 1000
            if (createdMs > nowMs + futureMaxMs) return null
            val maxTtlMs = if (ev.content.isEmpty()) 51 * 3600_000L else Lt2.COMMAND_MAX_TTL_MS
            val maxExp = minOf(createdMs, nowMs) + maxTtlMs
            val exp = ev.tags.firstOrNull { it.size >= 2 && it[0] == "expiration" }?.get(1)?.toLongOrNull()?.times(1000)
            val expiresAt = minOf(exp ?: maxExp, maxExp)
            if (expiresAt <= nowMs) return null
            if (!isLowerHex(ev.pubkey, 32)) return null
            val payload = try {
                Base64.getDecoder().decode(ev.content)
            } catch (e: IllegalArgumentException) {
                return null
            }
            val tag1 = { k: String -> ev.tags.firstOrNull { it.size >= 2 && it[0] == k }?.get(1) }
            val ack = tag1("a") == "1"
            val t = Market.targeting(ev.tags) ?: return null
            when {
                ack -> if (QuietMesh.ackForms(payload.size, t.route) == null) return null // 13 or 26 B, route near|direct
                ev.content.isEmpty() -> {}
                payload.size != Lt2.COMMAND_LEN -> return null
            }
            val flood = t.route == "flood" || t.route == "both"
            val vias = ev.tags.filter { it.size >= 2 && it[0] == "via" }.map { it[1] }.distinct()
            if (vias.size > MAX_TAGS_PER_EVENT || !vias.all { isLowerHex(it, Lt2.TAG_LEN) }) return null
            if (payload.isEmpty() && vias.isNotEmpty()) return null // an anchor names reports, never a path or a check
            val atS = tag1("at")
            var at: Long? = null
            if (atS != null) {
                if (atS.isEmpty() || !atS.all { it in '0'..'9' } || atS.length > 12) return null
                if (vias.isEmpty()) return null
                if (payload.isEmpty()) return null // an anchor names reports, never a check
                if (!timed) return null
                at = atS.toLong()
                if (at * 1000 < nowMs - maxLateMs) return null
            }
            val blind = tag1("blind") == "1"
            if (blind && (at == null || ack || t.p.isEmpty())) return null // blind: a timed command naming bridges
            return Command(ev.id, ys, flood, payload, nowMs, expiresAt, ev.createdAt, at, vias.firstOrNull(), ev.pubkey,
                relay?.takeIf { it.isNotEmpty() }, group, t.route, t.p, t.r, vias, ack, tag1("fb") != "0", blind)
        }
    }
}

/**
 * How each caught LT2 report reached this radio, by its tag x: the route type, hop count (null for a
 * DIRECT arrival, R36), the path (tag to bridge order, hex), the reply scope, and the report P itself
 * (public, for claim proofs and late entries after a restart, R25). A path record of a DIRECT arrival
 * gets the path the bridge used to answer it ([storePath]), so a later entry naming it as `via` finds it.
 * Of several copies of one x the one with the fewest hops stays. A record lives [ttlMs] from its last
 * use (R33), [touch].
 */
class ReportPaths(private val ttlMs: Long = QuietMesh.PATH_RECORD_TTL_MS, private val cap: Int = 20_000) {
    @Serializable
    data class Entry(
        val x: String, val hops: Int? = null, val path: String? = null, val hashSize: Int = 1, val heardAtMs: Long,
        val route: String = "flood", val usedAtMs: Long = 0, val p: String? = null, val scope: String? = null,
        /** Heard live (not a queued or replayed frame). */
        val live: Boolean = true,
    ) {
        val isDirect get() = route == "direct" || route == "tdirect"
        /**
         * The scope a reply to this record uses: a name, "" for an unscoped flood (also in records stored
         * before "" was), or null when unknown (a DIRECT arrival without a learned scope, a scoped flood
         * whose scope this bridge cannot name). Python's ledger keeps the same three cases.
         */
        val knownScope: String? get() = scope ?: if (route == "flood") "" else null
        val lastUseMs get() = maxOf(heardAtMs, usedAtMs)
        /** The path as hex hashes, first hop (the repeater next to the tag) first; null when unknown. */
        val hashes: List<String>? get() = QuietMesh.hashes(path?.unhex(), hashSize)
        /** How it was heard, as the plan sees it (a DIRECT record's path is the stored one, not the arrival's). */
        val heard: QuietMesh.Heard get() = if (isDirect) QuietMesh.Heard(route, emptyList()) else QuietMesh.Heard(route, hashes, hops)
    }

    private val byX = LinkedHashMap<String, Entry>()

    val size: Int @Synchronized get() = byX.size

    @Synchronized
    fun put(
        x: String, hops: Int?, path: ByteArray?, hashSize: Int, heardAtMs: Long, route: String = "flood",
        p: ByteArray? = null, scope: String? = null, live: Boolean = true,
    ) {
        val old = byX[x]
        if (old != null) {
            val better = !old.isDirect && route !in setOf("direct", "tdirect") && hops != null && (old.hops == null || hops < old.hops)
            if (!better) {
                if (old.p == null && p != null) byX[x] = old.copy(p = p.hex())
                return
            }
        }
        byX.remove(x)
        byX[x] = Entry(x, hops, path?.hex(), hashSize, heardAtMs, route, old?.usedAtMs ?: 0, p?.hex() ?: old?.p,
            scope ?: old?.scope, live)
        while (byX.size > cap) byX.remove(byX.keys.first())
    }

    @Synchronized
    fun get(x: String, now: Long): Entry? = byX[x]?.takeIf { now - it.lastUseMs <= ttlMs }

    /** A use for an ACK or a command restarts the record's lifetime. */
    @Synchronized
    fun touch(x: String, now: Long) {
        byX[x]?.let { byX[x] = it.copy(usedAtMs = maxOf(it.usedAtMs, now)) }
    }

    /** The path a routed ACK used to answer DIRECT arrival [x] (tag to bridge order) is kept under x. */
    @Synchronized
    fun storePath(x: String, hashes: List<String>, hashSize: Int, now: Long, scope: String? = null) {
        val e = byX[x] ?: return
        // 0.11.2 (P3.3): the scope of the flood the path came from goes with it, for a later fallback flood
        byX[x] = e.copy(path = QuietMesh.pathBytes(hashes).hex(), hashSize = hashSize, usedAtMs = maxOf(e.usedAtMs, now),
            scope = e.scope ?: scope)
    }

    @Synchronized
    fun prune(now: Long) {
        byX.values.removeAll { now - it.lastUseMs > ttlMs }
    }

    @Synchronized
    fun export(): List<Entry> = byX.values.toList()

    @Synchronized
    fun restore(entries: List<Entry>, now: Long) {
        byX.clear()
        entries.filter { now - it.lastUseMs <= ttlMs }.sortedBy { it.heardAtMs }.forEach { byX[it.x] = it }
    }
}
