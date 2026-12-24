package app.libretag.data

import app.libretag.locate.Geo
import app.libretag.proto.LibreTag
import app.libretag.proto.QuietMesh

/**
 * The app's quiet mesh rules (SPEC.md 3.2 "The owner's node and the app", PROTOCOL.md 2.6, 3, 4.3),
 * pure so they are unit tested: the anchor and its grids, the ACK sender's choice, command hygiene
 * (P12: R5 to R8, R10), the silence deadline by link and the notices of A3.
 */
object QuietPlan {
    // ---------------------------------------------------------------- the anchor (PROTOCOL.md 2.6, LT3)

    /** slots a grid keeps: enough for 50 h (the longest entry lifetime) at its interval */
    fun slotCount(intervalMin: Int): Int = if (intervalMin <= 0) 0 else (50 * 60 / intervalMin + 2).coerceIn(4, 400)

    /**
     * The anchor after report [n] copy [j] at exact time [t] (ms), with the report's [anchorDelta] and
     * [schedMismatch]. [grid] builds the slot grid of a report (it needs the command chain): called only for
     * grids that are new. [seen] adds exact receive times of earlier reports the anchor itself no longer
     * remembers (the positions kept), so an anchor_delta that reaches further back still finds its t0.
     * [mustFlood]: the report's MUST_FLOOD; on a hello or routed copy it makes n the candidate like a
     * re-anchoring live ACK.
     */
    fun anchorAfter(s: AnchorState, n: Long, j: Int, t: Long, anchorDelta: Int, liveAck: Boolean, schedMismatch: Boolean,
                    x: String?, seen: Map<Long, Long> = emptyMap(), mustFlood: Boolean = false,
                    grid: (Long, Long) -> CheckPlan?): AnchorState {
        val before = toApp(s).let { a ->
            if (seen.isEmpty()) a
            else a.copy(seen = seen.filterKeys { it >= n - QuietMesh.SEEN_KEEP && it < n } + a.seen)
        }
        val after = before.onReport(n, j, t, anchorDelta, liveAck, schedMismatch, mustFlood)
        return fromApp(after, s, grid).let { st ->
            // the x of this copy is one more `via` of the grid of n
            if (x == null) st else st.copy(
                a = st.a?.let { if (it.n == n && x !in it.vias) it.copy(vias = (it.vias + x).takeLast(5)) else it },
                cands = st.cands.map { if (it.n == n && x !in it.vias) it.copy(vias = (it.vias + x).takeLast(5)) else it },
            )
        }
    }

    /**
     * A live ACK for report [n] went out only on its second sighting (the first copy could not get
     * one: the node lacked rx_meta, or a relay copy came after a node copy). The tag takes it in the
     * window of n and anchors on n's first transmission, so n becomes a candidate with the time of
     * the first copy the app had (PROTOCOL.md 2.6, AppAnchor's second-sighting rule).
     */
    fun liveAckOnSecond(s: AnchorState, n: Long, j: Int, t: Long, anchorDelta: Int, schedMismatch: Boolean, x: String? = null,
                        grid: (Long, Long) -> CheckPlan?): AnchorState =
        if (n != s.lastN) s else anchorAfter(s, n, j, t, anchorDelta, liveAck = true, schedMismatch = schedMismatch, x = x, grid = grid)

    /** Exact receive times (ms, by [time]) of the reports kept in [positions], by counter: the `seen` of [anchorAfter]. */
    fun seenOf(positions: List<Position>, time: (Position) -> Long = { it.receivedAt }): Map<Long, Long> =
        positions.filter { it.n >= 0 && !it.approx && it.receivedAt > 0 && it.via != "usb" && it.via != "usb-quiet" }
            .groupBy { it.n }.mapValues { (_, ps) -> ps.minOf(time) }

    /** The tag's IDLE config as an LT3 report states it. [checkS] and [reportAtOnce] null: not stated. */
    data class ReportConfig(val intervalMin: Int, val reportEvery: Int, val checkS: Int?, val reportAtOnce: Boolean?)

    /**
     * Config sync from a report (LT3 bytes 35..36, 40, 43): the wake-up interval and report_every from sched_cfg,
     * the check time from check_s, "report at once" from ack_patience (2). Null when sched_cfg is not stated.
     */
    fun configFromReport(p: Position): ReportConfig? {
        if (p.schedIntervalMin <= 0) return null
        return ReportConfig(p.schedIntervalMin, p.schedReportEvery.coerceIn(1, 24), p.checkS?.coerceIn(0, 180),
            when (p.ackPatience) { 1 -> false; 2 -> true; else -> null })
    }

    /** [QuietMesh.AppAnchor.claimsSchedule] on the app's anchor state. */
    fun claimsSchedule(s: AnchorState, lastT: Long, nextInS: Long, intervalS: Long, now: Long): Boolean =
        toApp(s).claimsSchedule(lastT, nextInS, intervalS, now)

    /**
     * The command went out on grid [nGrid] and the report that confirms it came in: that grid is the tag's. Not from a
     * report with only an approximate time ([approx]): the confirming report moves the tag's anchor on, and its own
     * grid can't be built without an exact time, so nothing is known about the schedule after it.
     */
    fun confirmed(s: AnchorState, nGrid: Long, approx: Boolean = false): AnchorState {
        if (approx) return s
        val gridN = s.grids.firstOrNull { it.n == nGrid || it.signingN == nGrid }?.n ?: nGrid
        return fromApp(toApp(s).onCommandConfirmed(gridN), s) { _, _ -> null }
    }

    private fun toApp(s: AnchorState) = QuietMesh.AppAnchor(
        a = s.a?.let { QuietMesh.Grid(it.n, it.t0) }, cands = s.cands.map { QuietMesh.Grid(it.n, it.t0) },
        lastN = s.lastN, seen = s.seen, known = s.known,
    )

    private fun fromApp(a: QuietMesh.AppAnchor, old: AnchorState, grid: (Long, Long) -> CheckPlan?): AnchorState {
        val have = old.grids.associateBy { it.n to it.t0 }
        fun g(x: QuietMesh.Grid): CheckPlan? = have[x.n to x.t0] ?: grid(x.n, x.t0)
        return AnchorState(a = a.a?.let { g(it) }, cands = a.cands.mapNotNull { g(it) }, lastN = a.lastN, seen = a.seen, known = a.known)
    }

    /**
     * The tag stands where it stood: a fix in both reports within max(MOVE_M, 3 x accuracy), and no
     * BOOT. Without a fix it is not known to stand. (The "no answers" notice uses it.)
     */
    fun still(prev: Position?, cur: Position): Boolean {
        if (prev == null || cur.boot || !cur.hasFix || !prev.hasFix) return false
        val d = Geo.distanceM(prev.lat, prev.lon, cur.lat, cur.lon)
        return d <= QuietMesh.moveM(maxOf(prev.haccM ?: 0, cur.haccM ?: 0))
    }

    // ---------------------------------------------------------------- the ACK sender (SPEC.md 3.2, A2)

    enum class AckWay { NODE, NOSTR, TIMED, SKIP }

    data class AckChoice(val way: AckWay, val form: QuietMesh.Form, val why: String)

    /**
     * What the ACK sender does for an opened report. [newest]: the newest report of the tag;
     * [approx]: only an approximate time (a drained frame, the first 20 s after the node
     * connected); [canCommand]: this phone holds C_e (a view share cannot ACK); [viaNode]: the copy
     * came through the own node; [nodeDirect]: the node heard it directly (copy 9 or a flood with
     * 0 hops); [rxMeta], [zeroHop]: the node's server offers `rx_meta` and `tx_path_data`;
     * [ageMs]: the report's age by its radio time.
     */
    fun ackChoice(newest: Boolean, approx: Boolean, canCommand: Boolean, j: Int, viaNode: Boolean, nodeDirect: Boolean,
                  rxMeta: Boolean, zeroHop: Boolean, ageMs: Long): AckChoice {
        val form = QuietMesh.formFor(j)
        if (!canCommand) return AckChoice(AckWay.SKIP, form, "view_only")
        if (!newest) return AckChoice(AckWay.SKIP, form, "older")
        if (approx) return AckChoice(AckWay.SKIP, form, "approx")
        if (j !in QuietMesh.J_ON_AIR) return AckChoice(AckWay.SKIP, form, "copy")
        if (ageMs >= QuietMesh.LIVE_ACK_MAX_AGE_MS) return AckChoice(AckWay.TIMED, form, "late")
        if (viaNode) {
            // the own node sends zero-hop only, and only with rx_meta (it knows the copy came directly)
            if (nodeDirect && rxMeta && zeroHop && j != QuietMesh.J_ROUTED) return AckChoice(AckWay.NODE, QuietMesh.Form.NEAR, "node")
            // a relay copy of the same report (second sighting) makes the entry for the bridge that heard it
            return AckChoice(AckWay.SKIP, form, "wait_relay")
        }
        return AckChoice(AckWay.NOSTR, form, "relay")
    }

    /**
     * MORE (PROTOCOL.md 3.3): a command follows, keep the window open. While a command waits, while
     * the tag's screen is open, and for 30 s after a notification about it.
     */
    fun more(pending: Boolean, screenOpen: Boolean, notifiedAt: Long?, now: Long): Boolean =
        pending || screenOpen || (notifiedAt != null && now - notifiedAt in 0 until 30_000L)

    /**
     * KEEP_ANCHOR (PROTOCOL.md 2.6, 3.3, bit 6 of the ACK info; every LT3 tag takes it): confirm the link without
     * moving the tag's anchor, so the schedule stays known. Decided against the anchor AFTER report [pos] was
     * applied. Only for a hello or routed copy with MUST_FLOOD 0 and SCHED_MISMATCH 0, not BOOT or CMD_ACK, in
     * IDLE, with the grid A known and its vias, A younger than 6 h, and A's age + next_in under 20 h.
     */
    fun shouldKeepAnchor(t: Tracker, j: Int, pos: Position, now: Long): Boolean {
        if (j in QuietMesh.J_FLOODS || pos.mustFlood || pos.schedMismatch || pos.boot || pos.cmdAck) return false
        if (pos.mode != "IDLE") return false
        val a = t.anchor.a ?: return false
        if (!t.anchor.known || a.vias.isEmpty()) return false
        val ageMs = now - a.t0
        if (ageMs !in 0 until QuietMesh.KEEP_ANCHOR_MAX_AGE_MS) return false
        val nextInMs = (pos.nextInS ?: (t.reportPeriodMin * 60L)) * 1000L
        return ageMs + nextInMs < QuietMesh.KEEP_ANCHOR_BRIDGE_BUDGET_MS
    }

    /**
     * Refresh the kept anchor's `viaN` and `vias` to the latest KEEP_ANCHOR hello ([n], [x])
     * without changing `a.n` or `a.t0`. Because every report counter `n` commits to its own
     * rotating mailbox key `pk_n` (PROTOCOL.md 4.2), timed entries referencing [x] MUST be signed
     * by `sk_n` (while still sealing Pc/Pa with schedule anchor `a.n`), allowing newly nearby
     * bridges or Heltec bridges that evicted older locks to accept timed entries immediately!
     */
    fun refreshAnchorVias(s: AnchorState, n: Long, x: String?): AnchorState {
        val a = s.a ?: return s
        if (x.isNullOrEmpty()) return s
        val nextVias = if (a.signingN == n) (a.vias + x).distinct().takeLast(5) else listOf(x)
        return s.copy(a = a.copy(vias = nextVias, viaN = n))
    }

    /**
     * A "command sent" note (kind 24244 ["cmd", "1"|"2"], ["e", id], PROTOCOL.md 4.1) for an entry of [p] sealed for
     * report [n] (-1 unknown), at slot [at] (unix s, null untimed) when the note came at [atMs]. A send for a newer
     * report than the last one starts a new "sent" (a retry after "not confirmed"); the slot's check k (1-based) comes
     * from the grid of n when the app has it, else 1. Returns [p] unchanged when it says nothing new.
     */
    fun noteSent(p: PendingCommand, anchor: AnchorState, n: Long, at: Long?, atMs: Long): PendingCommand {
        val newer = n >= 0 && n > (p.sentForN ?: -1L)
        if (p.sentAt != null && !newer) return p
        val k = at?.let { s ->
            anchor.grids.firstOrNull { it.n == n }?.let { g -> g.offsetsS.indexOfFirst { g.t0 / 1000 + it == s } + 1 }
                ?.takeIf { it > 0 } ?: 1
        }
        return p.copy(sentAt = atMs, sentForN = if (n >= 0) n else p.sentForN, sentForCheck = k,
            notConfirmed = if (newer) false else p.notConfirmed, tries = p.tries + 1)
    }

    /** The ["cmd", form] of a "command sent" note (PROTOCOL.md 4.1), or null for any other 24244. */
    fun cmdNote(tags: List<List<String>>): String? =
        tags.firstOrNull { it.size >= 2 && it[0] == "cmd" }?.get(1)?.takeIf { it == "1" || it == "2" }

    /**
     * A kind 24244 claim for a routed ACK (PROTOCOL.md 4.1, 4.3): it carries ["a", "1"] like the ACK entries. Its `y` is a
     * report copy's x, which the command entries for that report name too, so it must never count as "command sent".
     */
    fun isAckClaim(tags: List<List<String>>): Boolean = tags.any { it.size >= 2 && it[0] == "a" && it[1] == "1" }

    /**
     * Is a kind 24244 note with [tags] (PROTOCOL.md 4.3) an "ack sent" note for a live ACK that is not this app's own?
     * [isOwn] tells whether an entry id is one of this app's entries. A note with `at` is for a timed ACK, sent at a
     * slot, which never moves the anchor. A note without `e` cannot be shown to be ours, so it counts as foreign.
     */
    fun foreignAckNote(tags: List<List<String>>, isOwn: (String) -> Boolean): Boolean {
        fun has(k: String) = tags.any { it.isNotEmpty() && it[0] == k }
        if (!has("ack") || has("at")) return false
        val e = tags.firstOrNull { it.size >= 2 && it[0] == "e" }?.get(1)
        return e.isNullOrEmpty() || !isOwn(e)
    }

    /**
     * Another controller's live ACK for report [n] (its "ack sent" note, formal model
     * `foreign_ack_without_own_ack`): the tag re-anchored on n (the note does not say whether KEEP_ANCHOR was set, so
     * it counts as re-anchoring). Only for the newest report with the anchor not on n yet: n becomes the single
     * candidate with the time of its first copy, seen[n], exactly as AppAnchor.on_report(n, j, t, live_ack=True) on a
     * second sighting. Report n + 1 resolves it through anchor_delta. [x] (the note's y, a copy of n) joins its vias.
     * Returns [s] itself when nothing changes.
     */
    /**
     * Another controller's "ack sent" note for a report [n] above the newest one the app has: the tag moved its anchor
     * to a report this app has not seen. No exact schedule until that report or a later one arrives (the report rule
     * sets [AnchorState.known] again); sends keep using the grids. Returns [s] itself when nothing changes.
     */
    fun onForeignAckAhead(s: AnchorState, n: Long): AnchorState =
        if (n <= s.lastN || !s.known) s else s.copy(known = false)

    fun onForeignAck(s: AnchorState, n: Long, x: String?, grid: (Long, Long) -> CheckPlan?): AnchorState {
        val t = s.seen[n]
        if (n != s.lastN || s.a?.n == n || s.cands.any { it.n == n } || t == null) return s
        return anchorAfter(s, n, QuietMesh.J_NEAR, t, 0, liveAck = true, schedMismatch = false, x = x, grid = grid)
    }

    /**
     * The slots of timed ACKs for report [n] opened late: on each grid the next slots after [nowMs]
     * (2 for the near form, 1 for a routed form), capped within the 25 h bridge `via` plausibility
     * window (P2.11). Pairs (grid, k).
     */
    fun timedAckSlots(grids: List<CheckPlan>, form: QuietMesh.Form, nowMs: Long): List<Pair<CheckPlan, Int>> {
        val count = if (form == QuietMesh.Form.ROUTED) QuietMesh.TIMED_ACK_SLOTS_ROUTED else QuietMesh.TIMED_ACK_SLOTS_NEAR
        val out = mutableListOf<Pair<CheckPlan, Int>>()
        for (g in grids) {
            val maxAtMs = g.t0 + (25 * 3600L - 60L) * 1000L
            var c = 0
            for ((i, off) in g.offsetsS.withIndex()) {
                // the send at t_k + 1 s has to be a few seconds ahead to reach a bridge in time
                val atMs = g.t0 + (off + QuietMesh.SLOT_SEND_AFTER_S) * 1000
                if (atMs <= nowMs + 10_000L) continue
                if (atMs > maxAtMs) break
                out += g to (i + 1)
                if (++c >= count) break
            }
        }
        return out
    }

    // ---------------------------------------------------------------- command hygiene (P12)

    /**
     * PROTOCOL.md 3 (tag 0.12.0): cmd_seq is a serial number 1..255, 0 = no command yet. The newer of two
     * numbers ((a - b) mod 255 in 1..127 means a is newer); null and 0 are unknown, [a] when equal.
     */
    fun seqNewer(a: Int?, b: Int?): Int? {
        val x = a?.and(0xFF)?.takeIf { it > 0 }
        val y = b?.and(0xFF)?.takeIf { it > 0 }
        if (x == null) return y
        if (y == null) return x
        return if (Math.floorMod(x - y, 255) <= 127) x else y
    }

    /**
     * The number of a new command: one after the newer of the tag's (its newest report, [tagSeq]) and this
     * device's last one ([prevSeq]); 255 is followed by 1. A replacement therefore always gets a newer number
     * than the command it replaces, and a tag on firmware 0.11.x (which runs any pair other than its last)
     * never sees its own number again. docs/vectors/command-order-v1.json `next_seq`.
     */
    fun pickSeq(tagSeq: Int?, prevSeq: Int): Int = (seqNewer(tagSeq, prevSeq) ?: 0) % 255 + 1

    /** The 24-bit cmd_fp of a pending command's 17 B plaintext (PROTOCOL.md 3), null when its body is not readable. */
    fun pendingFp(p: PendingCommand): Int? =
        app.libretag.proto.LibreTag.hexToBytes(p.body)?.takeIf { it.size == app.libretag.proto.LibreTag.CMD_PT_LEN }
            ?.let { app.libretag.proto.LibreTag.commandFp24(it) }

    enum class Decision { CONFIRMED, SUPERSEDED, NONE }

    /**
     * What report [n] says about pending command [p] (PROTOCOL.md 3, docs/vectors/command-order-v1.json `app`):
     * CONFIRMED when any report above [p.queuedAtN] (the newest or a late one) shows its (cmd_seq, cmd_fp); the
     * CMD_ACK flag is not needed (another controller may have ACKed that report, or the tag rebooted).
     * SUPERSEDED when the newest report above [p.queuedAtN] shows the same or a newer cmd_seq with another pair:
     * another device's command ran, and a tag from 0.12.0 on will never run this one.
     */
    fun decide(p: PendingCommand, n: Long, newest: Boolean, cmdSeq: Int, cmdFp: Int): Decision =
        pendingFp(p)?.let { decideFp(p.seq, it, p.queuedAtN, n, newest, cmdSeq, cmdFp) } ?: Decision.NONE

    /** [decide] on the numbers: pending ([pSeq], 24-bit [pFp], [queuedAtN]) against report [n]'s ([cmdSeq], [cmdFp]). */
    fun decideFp(pSeq: Int, pFp: Int, queuedAtN: Long, n: Long, newest: Boolean, cmdSeq: Int, cmdFp: Int): Decision {
        if (n <= queuedAtN) return Decision.NONE
        val seq = cmdSeq and 0xFF
        if (seq == (pSeq and 0xFF) && app.libretag.proto.LibreTag.fpSame(cmdFp, pFp)) return Decision.CONFIRMED
        if (newest && seq != 0 && Math.floorMod(seq - (pSeq and 0xFF), 255) <= 127) return Decision.SUPERSEDED
        return Decision.NONE
    }

    /**
     * May the tag run an older command after a newer one (firmware up to 0.11.x, one remembered pair)?
     * docs/vectors/command-order-v1.json `old_order`: a report with a command decides by its fingerprint (bits 8..23
     * all 0: yes); else the firmware read over USB ([firmware], 0.12.0 or later: no); unknown: yes.
     */
    fun mayRunOlder(firmware: String?, cmdSeq: Int, cmdFp: Int): Boolean {
        if (cmdSeq != 0) return (cmdFp ushr 8) and 0xFFFF == 0
        val v = firmware?.split(".")?.take(2)?.map { it.toIntOrNull() ?: return true }
        if (v == null || v.size < 2) return true
        return v[0] == 0 && v[1] < 12
    }

    fun mayRunOlder(t: Tracker): Boolean = mayRunOlder(t.firmware, t.last?.cmdSeq ?: 0, t.last?.cmdFp ?: 0)

    /** How many report counters after queuedAtN a pending command remembers ([PendingCommand.seenNs]). */
    const val SEEN_MAX = 64

    /** [p] with report counter [n] added to the counters it saw (above its queuedAtN, at most [SEEN_MAX]). */
    fun seen(p: PendingCommand, n: Long): PendingCommand =
        if (n <= p.queuedAtN || n - p.queuedAtN > SEEN_MAX || n in p.seenNs) p else p.copy(seenNs = (p.seenNs + n).sorted())

    enum class SupersededAction { REQUEUE, TOLD, UNKNOWN }

    /**
     * What to do with a command report [n] superseded (docs/vectors/command-order-v1.json `superseded`): queue it
     * again by itself only when every counter from [queuedAtN] + 1 to [n] - 1 was seen and it was not queued again
     * before; then the tag cannot have run it (a report would show its pair). With a gap the answer may have been
     * lost and the command may have run: UNKNOWN, the owner decides. Queued again once already: TOLD.
     */
    fun supersededAction(queuedAtN: Long, seen: Collection<Long>, n: Long, requeued: Boolean): SupersededAction {
        val have = seen.toHashSet()
        if (n - queuedAtN > SEEN_MAX || (queuedAtN + 1 until n).any { it !in have }) return SupersededAction.UNKNOWN
        return if (requeued) SupersededAction.TOLD else SupersededAction.REQUEUE
    }

    fun confirms(p: PendingCommand, n: Long, cmdSeq: Int, cmdFp: Int): Boolean =
        decide(p, n, false, cmdSeq, cmdFp) == Decision.CONFIRMED

    /** R7: the command's lifetime ran out. */
    fun expired(p: PendingCommand, now: Long): Boolean = p.expiresAt > 0 && now >= p.expiresAt

    /** how long an ended command is remembered: the longest lifetime of a mailbox entry */
    const val ENDED_KEEP_MS = 48 * 3600_000L

    /** [ended] with command [p] added (why: cancelled, replaced, expired); entries older than 48 h dropped, at most 8. */
    fun endCommand(ended: List<EndedCommand>, p: PendingCommand?, why: String, now: Long): List<EndedCommand> {
        val keep = ended.filter { now - it.at < ENDED_KEEP_MS }
        val fp = p?.let { pendingFp(it) } ?: return keep
        return (keep + EndedCommand(p.seq and 0xFF, fp, p.kind, p.body, why, now, p.queuedAtN)).takeLast(8)
    }

    /**
     * Report [n] with the tag's (cmd_seq, cmd_fp): the ended command it shows as carried out (a report after the one
     * the command was queued after), or null. The CMD_ACK flag is not needed: the pair is the tag's record of what it
     * executed last, and the app picked a cmd_seq unlike the tag's when it queued the command.
     */
    fun ranAfterEnd(ended: List<EndedCommand>, n: Long, cmdSeq: Int, cmdFp: Int, now: Long): EndedCommand? =
        ended.firstOrNull { now - it.at < ENDED_KEEP_MS && n > it.queuedAtN && it.seq == (cmdSeq and 0xFF) && app.libretag.proto.LibreTag.fpSame(it.fp, cmdFp) }

    // ---------------------------------------------------------------- link and silence (A3, 4.4)

    enum class Link { NEAR_NODE, NEAR_BRIDGE, ROUTED, FAR, UNKNOWN }

    /**
     * The tag's link as the app sees it (finding 11): a copy 11 is ROUTED; a copy the own node heard directly and
     * ACKed (or a hello it heard directly) is NEAR_NODE. Then the evidence of the current window, an "ack sent" note
     * matched to one of this report's entries: a near ACK (0 hops) makes it NEAR_BRIDGE, a routed one over 1 or 2
     * repeaters ROUTED (the tag stored that path), one over 3 (evidence only, [evidenceOnly]) FAR. Without such a
     * note the tag's own reported link (LT3 `link`, the state it sent this report in): a copy 9 does not mean NEAR,
     * a FAR tag sends its hello too.
     */
    fun link(t: Tracker): Link {
        val p = t.last ?: return Link.UNKNOWN
        if (p.j < 0) return Link.UNKNOWN
        val ack = t.lastAck?.takeIf { it.n == p.n && !it.timed }
        val noted = ack?.noteAt != null
        val hops = ack?.noteHops?.takeIf { noted }
        return when {
            p.j == QuietMesh.J_ROUTED -> Link.ROUTED
            p.nodeDirect && (ack != null || p.j == QuietMesh.J_NEAR) -> Link.NEAR_NODE
            hops == 0 -> Link.NEAR_BRIDGE
            hops != null && hops <= QuietMesh.PATH_MAX_HOPS -> Link.ROUTED
            hops != null -> Link.FAR
            p.link == LibreTag.LINK_NEAR -> Link.NEAR_BRIDGE
            p.link == LibreTag.LINK_ROUTED -> Link.ROUTED
            else -> Link.FAR
        }
    }

    /**
     * The path entries an "ack sent" note of form [form] ("1" near, "2" routed) says its ACK carried (PROTOCOL.md
     * 4.3): 0 for a near one, ["hops", n] (1..3) for a routed one; an older bridge's routed note without `hops`: 1.
     * A `hops` tag that is there but malformed or out of range: null, the note says nothing about the path.
     */
    fun ackNoteHops(form: String, tags: List<List<String>>): Int? {
        if (form != "2") return 0
        val tag = tags.firstOrNull { it.isNotEmpty() && it[0] == "hops" } ?: return 1
        return tag.getOrNull(1)?.toIntOrNull()?.takeIf { it in 1..ACK_NOTE_MAX_HOPS }
    }

    /** 0.11.2: a routed ACK goes back over at most 3 repeaters (bridges' ACK_PATH_MAX_HOPS). */
    private const val ACK_NOTE_MAX_HOPS = 3

    /** A routed ACK with [hops] path entries left a path on the tag (its next copy 11 names the note's via). */
    fun ackNoteStoresPath(hops: Int): Boolean = hops <= QuietMesh.PATH_MAX_HOPS

    /** The bridges answered [a] only with routed ACKs over more than 2 repeaters: the tag stored no path, stays FAR. */
    fun evidenceOnly(a: AckRec?): Boolean = a?.noteHops?.let { it > QuietMesh.PATH_MAX_HOPS } == true

    /**
     * When "silent" is raised (SPEC.md 3.2 "Silence"): NEAR max(next + tolerance, t_ack + hold +
     * period) + 30 min; FAR next_in of the last flood + tolerance; ROUTED that plus one check
     * interval; a view-only share next_in of the last report + 24 h. [baseDeadline]: the deadline
     * the plain schedule gives (next + tolerance + 30 min, [Status.silentAt]).
     */
    fun silentDeadline(t: Tracker, baseDeadline: Long?, now: Long): Long? {
        val p = t.last ?: return baseDeadline
        if (!t.canCommand) return p.nextInS?.let { (p.approxUntil ?: p.receivedAt) + it * 1000 + 24 * 3600_000L } ?: baseDeadline
        val base = baseDeadline ?: return null
        if (Status.modeNow(t, now) != "IDLE") return base
        val periodMs = t.reportPeriodMin * 60_000L
        return when (link(t)) {
            Link.NEAR_NODE, Link.NEAR_BRIDGE -> {
                val ack = t.lastAck
                val acked = ack != null && ack.n == p.n && !ack.timed
                val q = p.holdLeftQ
                // not ACKed by this phone: the hold the tag says it has left (LT3 hold_left_q, 15 min units)
                if (!acked && q != null) return maxOf(base, (p.approxUntil ?: p.receivedAt) + q * 900_000L + periodMs + Status.SILENT_MARGIN_MS)
                val hs = ack?.let { QuietMesh.holdS(it.hold, periodMs / 1000) }
                if (ack == null || hs == null) base
                else maxOf(base, ack.at + hs * 1000 + periodMs + Status.SILENT_MARGIN_MS)
            }
            Link.ROUTED -> base + t.intervalMin * 60_000L
            else -> base
        }
    }

    // ---------------------------------------------------------------- notices (A3)

    /** IDLE flood budget (SPEC.md 3.2): 8 in 24 h; the app counts the flood copies it opened. */
    const val IDLE_FLOOD_BUDGET = 8

    /**
     * R12 "reports limited until …": the app opened 8 IDLE flood reports in the last 24 h (events and
     * command answers not counted) and the last one's next_in reaches past the usual period. The
     * time the budget frees, else null.
     */
    fun limitedUntil(t: Tracker, now: Long): Long? {
        val day = t.positions.filter { it.n >= 0 && it.flood && it.mode == "IDLE" && !it.cmdAck && !it.boot && now - it.receivedAt in 0..86_400_000L }
            .distinctBy { it.n }
        if (day.size < IDLE_FLOOD_BUDGET) return null
        val last = day.maxBy { it.n }
        if (t.last?.n != last.n) return null
        val next = last.nextInS ?: return null
        if (next * 1000 <= t.reportPeriodMin * 60_000L * 3 / 2) return null
        val until = last.receivedAt + next * 1000
        return until.takeIf { it > now }
    }

    /** R15: Lost or Track ran out (the end time the app set) and the owner was not told yet. */
    fun modeEnded(t: Tracker, now: Long): Long? {
        val until = t.modeUntil ?: return null
        val m = t.last?.mode ?: return null
        if (m != "LOST" && m != "TRACK") return null
        if (now < until || t.modeEndNotified == until) return null
        return until
    }

    /**
     * Whether an own "ack sent" note naming entry [e] belongs to the ACK record [a] (finding 11): by the entry id, which
     * also fixes the report window (the ids are those of [a]'s report). A note without `e` (it cannot name its entry)
     * matches only a live record by the counter [keyN] of the entry its `y` belongs to; a timed note without `e`
     * matches nothing, so a late timed note never touches a newer live record.
     */
    fun ackNoteMatches(a: AckRec?, e: String?, keyN: Long, timedNote: Boolean): Boolean = when {
        a == null -> false
        !e.isNullOrEmpty() -> e in a.entryIds || e == a.eventId
        else -> !timedNote && !a.timed && keyN >= 0 && a.n == keyN
    }

    /**
     * An own "ack sent" note applied to [a]: the record after it, and the routed bridge and its `via` as one pair when
     * this note is now the best path evidence for the report (null: leave the pair as it is).
     */
    data class NoteResult(val ack: AckRec?, val matched: Boolean, val route: Pair<String, String>? = null, val also: String? = null)

    /**
     * [a] after an own "ack sent" note (entry [e], at [noteAtMs]) whose ACK carried [hops] path entries ([ackNoteHops],
     * null: malformed, ignored for the path). Only a note that [ackNoteMatches] changes anything. The first sets noteAt
     * and [AckRec.settledBy]; every note for the report keeps the fewest hops (a near ACK from one bridge makes a 3-hop
     * routed one from another irrelevant for the link shown). A routed note over 1 or 2 hops that names its `via` and
     * has the fewest hops among the report's routed notes gives the pair (its author [author], its [via]) for the next
     * copy 11 entries, also after a near note (F15: the next commands go `both` with that via): a bridge is never
     * combined with another note's via. Another bridge's routed note naming the same via gives [NoteResult.also]: the
     * next routed entries name both bridges in `p`.
     */
    fun applyAckNote(a: AckRec?, e: String?, keyN: Long, timedNote: Boolean, noteAtMs: Long, form: String, hops: Int?,
                     via: String?, author: String): NoteResult {
        if (a == null || !ackNoteMatches(a, e, keyN, timedNote)) return NoteResult(a, false)
        val noteHops = if (hops == null) a.noteHops else minOf(hops, a.noteHops ?: hops)
        val storesPath = form == "2" && hops != null && ackNoteStoresPath(hops) && !via.isNullOrEmpty()
        val bestRoute = storesPath && (a.routeHops == null || hops!! < a.routeHops)
        val base = if (a.noteAt == null) a.copy(noteAt = noteAtMs, noteHops = noteHops, settledBy = e?.takeIf { it.isNotEmpty() } ?: a.eventId)
                   else a.copy(noteHops = noteHops)
        val next = if (bestRoute) base.copy(routeHops = hops, routeVia = via) else base
        val route = if (bestRoute) author to via!! else null
        val also = if (storesPath && !bestRoute && via == a.routeVia) author else null
        return NoteResult(next, true, route, also)
    }

    /**
     * F15: the tag's newest report got both a near note and a routed note that left a path (two bridges answered it
     * two ways). The link shown stays NEAR, but the next commands go with route `both` and the routed note's via,
     * so a missed zero-hop send is followed by a path send or flood. The next report's own link bits end it.
     */
    fun nearAndRouted(t: Tracker): Boolean {
        val p = t.last ?: return false
        val a = t.lastAck ?: return false
        return a.n == p.n && !a.timed && a.noteAt != null && a.noteHops == 0 && a.routeVia != null && t.routedVia == a.routeVia
    }

    /**
     * Sibling ACKs (finding 1): may the app publish a live ACK entry for copy [x] of report [n] in [form]? Positions and
     * notifications are deduplicated by n, live ACK attempts by (n, x, form): a copy of an n already ACKed gets its own
     * entry while no "ack sent" note (or this phone's node) has settled any entry of n; once one did, no more.
     */
    fun siblingAckAllowed(a: AckRec?, n: Long, x: String, form: String): Boolean =
        a == null || a.n != n || (a.noteAt == null && a.settledBy == null && a.tries.none { it.x == x && it.form == form })

    /**
     * Record a live ACK before publishing. For the same report the attempts and entry ids add up; a note already
     * recorded stays.
     */
    fun recordLiveAck(cur: AckRec?, next: AckRec): AckRec {
        if (cur == null || cur.n != next.n) return next
        val tries = (cur.tries + next.tries).distinct()
        val ids = (cur.entryIds + next.entryIds).distinct()
        return if (cur.noteAt != null) cur.copy(tries = tries, entryIds = ids) else next.copy(tries = tries, entryIds = ids)
    }

    /**
     * Timed ACK entries [ids] for report [n] went out: the record keeps a live one for n (and its note), else becomes
     * the timed record; the ids join it either way, so their notes match.
     */
    fun recordTimedAck(cur: AckRec?, timed: AckRec, ids: Collection<String>): AckRec {
        if (cur == null || cur.n != timed.n) return timed.copy(entryIds = ids.distinct())
        val merged = (cur.entryIds + ids).distinct()
        return if (!cur.timed || cur.noteAt != null) cur.copy(entryIds = merged)
               else timed.copy(entryIds = merged, tries = cur.tries)
    }

    /** Roll back a pre-recorded live ACK when no relay accepted it, unless a bridge note already arrived. */
    fun rollbackLiveAck(cur: AckRec?, sent: AckRec, prev: AckRec?): AckRec? =
        if (cur != null && cur.n == sent.n && cur.at == sent.at && cur.noteAt == null) prev else cur

    /**
     * "<Tag> is heard but does not get the answers": the app ACKed the last two reports live and no
     * bridge said it sent one ([Tracker.acksNoNote]), or floods keep coming from the same place
     * after hold ran out. Not when a bridge answered over 3 repeaters ([evidenceOnly]): such a tag
     * stores no path and keeps flooding from one place by design.
     */
    /**
     * [Tracker.acksNoNote] when the next report arrives: one more if our live ACK [last] went out over Nostr and no
     * bridge said it sent it, neither ours nor another controller's entry for the same report; 0 otherwise.
     */
    fun acksNoNoteAfter(last: AckRec?, count: Int): Int = last?.let { a ->
        if (a.path == "nostr" && !a.timed && a.noteAt == null && a.foreignNoteAt == null) count + 1 else 0 } ?: count

    fun noAnswers(t: Tracker): Boolean {
        if (!t.canCommand) return false
        if (t.acksNoNote >= 2) return true
        val r = t.positions.filter { it.n >= 0 && it.via != "usb" && it.via != "usb-quiet" }.takeLast(3)
        if (r.size < 3 || !r.all { it.flood && it.mode == "IDLE" && !it.cmdAck }) return false
        // the app answered the floods (at least the one before the last), yet they keep coming from one place
        // only a confirmed ACK (a bridge's note) counts: right after a report the note is still on its way, and a
        // missing note is acksNoNote's case above (0.11.2: no false alarm for a tag three repeaters away)
        val acked = t.lastAck?.let { a -> !a.timed && a.noteAt != null && a.n >= r[1].n } == true
        if (evidenceOnly(t.lastAck)) return false
        return acked && r.zipWithNext().all { (a, b) -> still(a, b) }
    }

    /**
     * R14: the battery is probably empty: the last report said LOW_BATT or 10 % and below, and it is
     * overdue. Since when (ms), null otherwise.
     */
    fun batteryEmptySince(t: Tracker): Long? {
        val p = t.last ?: return null
        val b = p.battery
        return if (p.lowBatt || (b != null && b <= CritBattery.PCT)) p.receivedAt else null
    }

    /**
     * "Your MeshCore node is off": the last report came through the own node directly, the node is
     * down now and the next hello is overdue. The time the tag falls back to the wider mesh by
     * (t_ack + hold), or null.
     */
    fun nodeOffBy(t: Tracker, nodeDown: Boolean, now: Long): Long? {
        val p = t.last ?: return null
        if (!nodeDown || p.via != "mesh" || !p.nodeDirect) return null
        val next = Status.nextAt(t, now) ?: return null
        if (now <= next) return null
        // 0.17.5: once that time passed without a report the node is not the reason any more (it was "by Fri 1:29" on a Saturday)
        val fallback = (next + Status.SILENT_MARGIN_MS).takeIf { it > now }
        val a = t.lastAck ?: return fallback
        val hs = QuietMesh.holdS(a.hold, t.reportPeriodMin * 60L) ?: return fallback
        return (a.at + hs * 1000).takeIf { it > now }
    }
}
