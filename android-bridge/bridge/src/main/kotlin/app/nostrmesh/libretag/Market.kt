package app.nostrmesh.libretag

import app.nostrmesh.nostr.NostrEvent
import app.nostrmesh.nostr.hex
import app.nostrmesh.nostr.isLowerHex
import app.nostrmesh.nostr.sha256
import app.nostrmesh.nostr.unhex

/**
 * Bridge identity, announcements, receipts and targeted mailbox entries (PROTOCOL.md 4.1). Port of
 * host/src/nostrmesh/market.py, checked against mailbox-v2.json:
 *
 * - format 3 entries (`["v", "3"]`, LT3), the only format: binding route, `["p", bridge]` targeting, `["r", network]`;
 * - the claim proof SHA-256(P || pubkey) that only a bridge which heard report P can make in time;
 * - the receipt hop class and the announcement (kind 38244) tags.
 */
object Market {
    const val RECEIPT_KIND = 4245
    const val ANNOUNCE_KIND = 38244
    const val FORMAT3 = "3"
    val ROUTES = listOf("near", "direct", "flood", "both")
    /** Bridges named per entry that count. */
    const val MAX_P = 4
    /** More p tags than this: the entry is invalid. */
    const val MAX_P_TAGS = 8
    const val RECEIPT_TTL_S = 48L * 3600
    const val ANNOUNCE_TTL_S = 7L * 86400
    /** An ephemeral key announces once, then the next announcement (hourly) takes over. */
    const val EPHEMERAL_ANNOUNCE_TTL_S = 3L * 3600
    /** `direct_max_hops` (SPEC 3.2): a path of at most two repeaters; 0 turns direct routing off. */
    const val DIRECT_MAX_HOPS = QuietMesh.PATH_MAX_HOPS

    private val NETWORK = Regex("^[a-z0-9-]{1,32}$")

    fun isNetwork(s: String?) = s != null && NETWORK.matches(s)

    /** What a 4244 event's tags say about who may send it and how. */
    data class Targeting(val route: String, val p: List<String>, val r: String?) {
        val open get() = p.isEmpty()
        fun pIndex(pubkey: String?): Int? = p.indexOf(pubkey).takeIf { it >= 0 }
    }

    /**
     * null: malformed (no `["v", "3"]`, bad p or r, too many p tags, unknown route).
     */
    fun targeting(tags0: List<List<String>>): Targeting? {
        val tags = tags0.filter { it.size >= 2 }
        if (tags.none { it[0] == "v" && it[1] == FORMAT3 }) return null
        val route = tags.firstOrNull { it[0] == "route" }?.get(1) ?: "flood"
        if (route !in ROUTES) return null
        val ps = tags.filter { it[0] == "p" }.map { it[1] }
        if (ps.size > MAX_P_TAGS || !ps.all { isLowerHex(it, 32) }) return null
        val rs = tags.filter { it[0] == "r" }.map { it[1] }
        if (rs.size > 1 || !rs.all { isNetwork(it) }) return null
        return Targeting(route, ps.distinct().take(MAX_P), rs.firstOrNull())
    }

    /** Hearing proof on an untimed claim: only a bridge that heard report P can make it before P is on the relays. */
    fun claimProof(p: ByteArray, pubkeyHex: String): String = sha256(p + (pubkeyHex.unhex() ?: ByteArray(0))).hex()

    /**
     * A "command sent" note of a key that is only announced: how long the tag's answer or the owner's deletion may
     * take (the answer leaves the tag within 2 s, PROTOCOL.md 3.5; the same time as the answer wait of 4.3).
     */
    const val HINT_WAIT_MS = 8_000L

    /**
     * The command claim round (PROTOCOL.md 4.1), one decision per stage; market.cmd_round_step in Python and
     * lt_bridge_cmd_round_step in C, vectors mailbox-v2.json "cmd_round". Stage "round" (after the claim wait):
     * noted, send (won), wait (won, but a hint came), takeover (the runner-up waits) or lost. Stage "takeover": noted
     * (a "command sent" note of a trusted key, a peer or a key in the entry's p, names the entry, whenever it came),
     * gone (deleted, or the tag answered), wait, lost, late or send. [ageMs] counts from the hearing.
     * [answerWaitMs] > 0: a send of the entry's group for another report is known, so the winner may be in its
     * answer wait (4.3): "wait" until the report is [answerWaitMs] + [takeoverMs] old, then ask again with 0.
     * [hintAgeMs]: the age of the first note of a key that is only announced, since the report was heard (null: none).
     * It proves nothing, so it delays the send by [hintWaitMs] and does not end it. The runner-up waits
     * [takeoverMs] longer: after one note both wait, and it must see the winner's send. [lateEntry]: the entry came after
     * its report. The tag may then have an ACK without MORE and stop listening before that delay is over, so the
     * winner sends at once and the runner-up not at all.
     */
    fun cmdRoundStep(
        stage: String, place: Int, noted: Boolean, pending: Boolean, ageMs: Long,
        lateMaxMs: Long = 40_000, answerWaitMs: Long = 0, takeoverMs: Long = 4_000,
        hintAgeMs: Long? = null, lateEntry: Boolean = false, hintWaitMs: Long = HINT_WAIT_MS,
    ): String = when {
        noted -> "noted"
        stage == "round" && place == 0 -> if (hintAgeMs != null && !lateEntry) "wait" else "send"
        stage == "round" -> if (place == 1) "takeover" else "lost"
        !pending -> "gone"
        hintAgeMs != null && lateEntry -> "lost"
        answerWaitMs > 0 && ageMs < answerWaitMs + takeoverMs -> "wait"
        hintAgeMs != null && hintAgeMs < hintWaitMs + (if (place == 0) 0 else takeoverMs) -> "wait"
        ageMs <= lateMaxMs -> "send"
        else -> "late"
    }

    fun hopsClass(hops: Int?): String = when {
        hops == null -> "?"
        hops == 0 -> "0"
        hops <= 3 -> "1-3"
        else -> "4+"
    }

    /**
     * A receipt (PROTOCOL.md 4.1, 0.10.0) only for a report heard directly: on a DIRECT route
     * (`["route", "direct"]`, no hop count, the bridge does not know it) or as a flood with 0 hops (`["hops", "0"]`).
     */
    /** [ephemeral]: the receipt's key is fresh, used for this report only (PROTOCOL.md 4.1 "Ephemeral bridge keys"). */
    fun receiptTags(x: String, direct: Boolean, heardAtS: Long, ephemeral: Boolean = false): List<List<String>> =
        listOf(listOf("y", x), if (direct) listOf("route", "direct") else listOf("hops", "0"),
            listOf("expiration", (heardAtS + RECEIPT_TTL_S).toString())) +
            (if (ephemeral) listOf(listOf("ephemeral", "1")) else emptyList())

    fun announceTags(
        network: String, nowS: Long, regions: List<String> = emptyList(), preset: List<Long>? = null,
        relays: List<String> = emptyList(), acceptOpen: Boolean = true, receipts: Boolean = true, anchorLeadS: Long = 60,
        lateMaxS: Long = 40, radio: Pair<String, Long>? = null, ephemeral: Boolean = false,
    ): List<List<String>> {
        val tags = mutableListOf(listOf("d", network), listOf("k", Lt2.KIND_COMMAND.toString()), listOf("v", FORMAT3))
        regions.filter { it.isNotEmpty() }.forEach { tags += listOf("region", it) } // narrow first (0.10.0)
        // the state of the radio itself, not of the software (SPEC 3.2 "Radio health")
        if (radio != null) tags += listOf("radio", radio.first, radio.second.toString())
        if (preset != null) tags += listOf("preset") + preset.map { it.toString() }
        relays.forEach { tags += listOf("relay", it) }
        tags += listOf("signed", anchorLeadS.toString(), lateMaxS.toString())
        tags += listOf("open", if (acceptOpen) "1" else "0")
        tags += listOf("receipts", if (receipts) "1" else "0")
        // an ephemeral key announces once: it lives until the next announcement plus slack, and its absence later
        // says nothing about the bridge being offline
        if (ephemeral) tags += listOf("ephemeral", "1")
        tags += listOf("expiration", (nowS + if (ephemeral) EPHEMERAL_ANNOUNCE_TTL_S else ANNOUNCE_TTL_S).toString())
        return tags
    }

    data class Announcement(
        val pubkey: String, val network: String, val region: String?,
        /** Every `region` tag, narrow first. */
        val regions: List<String>,
        /** ["radio", state, since]: (state, since) or null. */
        val radio: Pair<String, Long>?,
        /** ["signed", anchor lead s, late max s] (PROTOCOL.md 4.2), or null. */
        val signed: List<Int>?,
        val open: Boolean, val receipts: Boolean, val expires: Long,
    )

    /** A valid, unexpired announcement's fields (signature checked by the caller), or null. */
    fun parseAnnouncement(ev: NostrEvent, nowS: Long): Announcement? {
        if (ev.kind != ANNOUNCE_KIND) return null
        val tags = ev.tags.filter { it.size >= 2 }
        val get = LinkedHashMap<String, List<String>>()
        for (t in tags) get.putIfAbsent(t[0], t)
        if (get["k"]?.get(1) != Lt2.KIND_COMMAND.toString() || get["v"]?.get(1) != FORMAT3 || "d" !in get) return null
        val exp = get["expiration"]?.get(1) ?: ""
        if (exp.isEmpty() || exp.length > 12 || !exp.all { it in '0'..'9' } || exp.toLong() <= nowS) return null
        val d = get.getValue("d")[1]
        if (d.isNotEmpty() && !isNetwork(d)) return null
        val sg = get["signed"]?.drop(1)?.take(2)?.filter { it.isNotEmpty() && it.length <= 6 && it.all { c -> c in '0'..'9' } }
            ?.map { it.toInt() }?.takeIf { it.size == 2 }
        val radio = get["radio"]?.takeIf { it.size >= 3 && it[1] in setOf("up", "down") }
            ?.let { r -> r[2].takeIf { it.isNotEmpty() && it.length <= 12 && it.all { c -> c in '0'..'9' } }?.let { r[1] to it.toLong() } }
        return Announcement(ev.pubkey, d, get["region"]?.get(1), tags.filter { it[0] == "region" }.map { it[1] }, radio, sg, (get["open"]?.get(1) ?: "1") == "1",
            (get["receipts"]?.get(1) ?: "0") == "1", exp.toLong())
    }
}
