package app.libretag.data

import app.libretag.locate.Geo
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

    fun confirmed(s: AnchorState, nGrid: Long): AnchorState {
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
     * R6: a random cmd_seq 1..255 that differs from the tag's newest report's cmd_seq (all 8 bits, LT3) and
     * from this device's previous command, so a second or restored device never repeats the tag's last
     * executed number. [rnd] gives 0..254.
     */
    fun pickSeq(tagSeq: Int?, prevSeq: Int, rnd: (Int) -> Int): Int {
        val avoid = setOfNotNull(tagSeq?.and(0xFF), prevSeq.takeIf { it > 0 }?.and(0xFF))
        repeat(64) {
            val s = 1 + rnd(255)
            if (s !in avoid) return s
        }
        return (1..255).first { it !in avoid }
    }

    /** cmd_fp of a pending command's 17 B plaintext (PROTOCOL.md 3), null when its body is not readable. */
    fun pendingFp(p: PendingCommand): Int? =
        app.libretag.proto.LibreTag.hexToBytes(p.body)?.takeIf { it.size == app.libretag.proto.LibreTag.CMD_PT_LEN }
            ?.let { app.libretag.proto.LibreTag.commandFp(it) }

    /**
     * R5 / LT3: report [n] confirms [p] only when its counter is above the newest one when the command was
     * queued, it is the newest report, its radio time is not older than [p.queuedAt] (with 15 s skew), and
     * it has CMD_ACK with the command's full 8-bit cmd_seq and the cmd_fp of its plaintext.
     */
    fun confirms(p: PendingCommand, n: Long, newest: Boolean, cmdAck: Boolean, cmdSeq: Int, cmdFp: Int,
                 receivedAtMs: Long? = null): Boolean {
        if (!newest || !cmdAck || (p.seq and 0xFF) != (cmdSeq and 0xFF)) return false
        if (pendingFp(p) != (cmdFp and 0xFF)) return false
        if (n <= p.queuedAtN) return false
        if (receivedAtMs != null && receivedAtMs + 15_000L < p.queuedAt) return false
        return true
    }

    /** R7: the command's lifetime ran out. */
    fun expired(p: PendingCommand, now: Long): Boolean = p.expiresAt > 0 && now >= p.expiresAt

    // ---------------------------------------------------------------- link and silence (A3, 4.4)

    enum class Link { NEAR_NODE, NEAR_BRIDGE, ROUTED, FAR, UNKNOWN }

    /**
     * The tag's link as the app sees it from its last report and the last ACK: a copy 11 is ROUTED;
     * a hello or a flood the app ACKed live (or the node heard directly) is NEAR; a flood nobody
     * answered is FAR.
     */
    fun link(t: Tracker): Link {
        val p = t.last ?: return Link.UNKNOWN
        if (p.j < 0) return Link.UNKNOWN
        val acked = t.lastAck?.let { it.n == p.n && !it.timed } == true
        return when {
            p.j == QuietMesh.J_ROUTED -> Link.ROUTED
            p.nodeDirect && (acked || p.j == QuietMesh.J_NEAR) -> Link.NEAR_NODE
            p.j == QuietMesh.J_NEAR || acked -> Link.NEAR_BRIDGE
            else -> Link.FAR
        }
    }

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

    /** Whether an "ack sent" note for entry counter [keyN] (timed when [timedNote]) matches [a]. */
    fun ackNoteApplies(a: AckRec?, keyN: Long, timedNote: Boolean): Boolean =
        a != null && a.noteAt == null && (timedNote || keyN < 0 || a.n == keyN)

    /** Record a live ACK before publishing: preserve any note already recorded for the same report. */
    fun recordLiveAck(cur: AckRec?, next: AckRec): AckRec =
        if (cur != null && cur.n == next.n && cur.noteAt != null) cur else next

    /** Roll back a pre-recorded live ACK when no relay accepted it, unless a bridge note already arrived. */
    fun rollbackLiveAck(cur: AckRec?, sent: AckRec, prev: AckRec?): AckRec? =
        if (cur != null && cur.n == sent.n && cur.at == sent.at && cur.noteAt == null) prev else cur

    /**
     * "<Tag> is heard but does not get the answers": the app ACKed the last two reports live and no
     * bridge said it sent one ([Tracker.acksNoNote]), or floods keep coming from the same place
     * after hold ran out.
     */
    fun noAnswers(t: Tracker): Boolean {
        if (!t.canCommand) return false
        if (t.acksNoNote >= 2) return true
        val r = t.positions.filter { it.n >= 0 && it.via != "usb" && it.via != "usb-quiet" }.takeLast(3)
        if (r.size < 3 || !r.all { it.flood && it.mode == "IDLE" && !it.cmdAck }) return false
        // the app answered the floods (at least the one before the last), yet they keep coming from one place
        val acked = t.lastAck?.let { a -> !a.timed && a.n >= r[1].n } == true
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
        val a = t.lastAck ?: return next
        val hs = QuietMesh.holdS(a.hold, t.reportPeriodMin * 60L) ?: return next
        return a.at + hs * 1000
    }
}
