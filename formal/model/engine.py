"""Executable formal transition engine for LibreTag LT2 / Quiet Mesh.

Every actor (Tag, MeshCore RF, Bridges [Python/Android/OwnNode/Heltec], Relays, Clients [Android/PWA])
acts strictly on its own local epistemic state. All mesh transmissions (direct, routed, flood) are
explicitly accounted for so the Flood Minimality invariant can be verified exactly.
"""

from __future__ import annotations

from dataclasses import replace

from .state import (
    AckPacket,
    ArmedFallback,
    BridgeState,
    ClientAckRec,
    ClientState,
    CommandPacket,
    CommandSpec,
    CopyKind,
    Grid,
    LinkMode,
    MailboxEvent,
    PathRecord,
    PendingClientCmd,
    QuietReason,
    ReportPacket,
    TagMode,
    World,
)


def tag_x(n: int, j: CopyKind) -> str:
    return f"{n & 0xFFFF:04x}{int(j) & 0xFFFF:04x}"


def tag_pk(n: int) -> str:
    return f"pk_{n}"


# ------------------------------------------------------------------ Bridge helpers (bounded caps!)

def _ring_add(ring: list[str], item: str, cap: int) -> None:
    if item in ring:
        return
    ring.append(item)
    if len(ring) > cap:
        ring.pop(0)


def bridge_ingest_mailbox(w: World, b: BridgeState, ev: MailboxEvent) -> bool:
    if not b.online:
        return False
    # P2.12: reject created_at > now + 60 s and cap expiration
    if ev.created_at_s > w.now_s + 60:
        return False
    base_ts = min(w.now_s, ev.created_at_s)
    max_ttl = 51 * 3600 if ev.is_anchor else 48 * 3600
    exp = min(ev.expires_at_s, base_ts + max_ttl)
    if exp <= w.now_s:
        return False
    # Targeting: drop entries explicitly naming only other bridges
    if ev.target_ps and b.pubkey not in ev.target_ps:
        return False
    if not ev.is_ack and not ev.is_anchor and not b.accept_open and not ev.target_ps:
        return False
    # Closed group check for timed entries
    if ev.at_s is not None and ev.group and ev.group in b.done_groups:
        return False
    # P2.11: 25 h plausibility check if via is already known
    if ev.at_s is not None and ev.vias:
        for v in ev.vias:
            pr = b.locks.get(v)
            if pr is not None and ev.at_s > pr.heard_at_s + 25 * 3600:
                return False

    # Branch A: empty-content anchor
    if ev.is_anchor:
        cur = b.anchors.get(ev.author_pk)
        if cur is not None:
            ys, old_exp = cur
            b.anchors[ev.author_pk] = (ys | set(ev.ys), max(old_exp, exp))
            return True
        if len(b.anchors) >= b.profile.anchor_cap:
            # Prune expired first
            expired = [pk for pk, (_, e) in b.anchors.items() if e <= w.now_s]
            for pk in expired:
                del b.anchors[pk]
            if len(b.anchors) >= b.profile.anchor_cap:
                if w.cfg.heltec_priority_eviction:
                    # Candidate D: evict unreferenced/non-own-tag spam anchors (earliest expiry) first
                    victim = min(b.anchors.items(), key=lambda kv: (kv[0].startswith("pk_"), kv[1][1]))[0]
                else:
                    victim = min(b.anchors.items(), key=lambda kv: kv[1][1])[0]
                del b.anchors[victim]
                b.evictions += 1
        b.anchors[ev.author_pk] = (set(ev.ys), exp)
        return True

    # Branch B: payload entry (ACK or command)
    if any(m.ev_id == ev.ev_id for m in b.mailbox) or ev.ev_id in b.sent_ev_ids:
        return False
    if len(b.mailbox) >= b.profile.mb_cap:
        # Prune expired or already sent
        b.mailbox = [m for m in b.mailbox if m.expires_at_s > w.now_s and m.ev_id not in b.sent_ev_ids]
        while len(b.mailbox) >= b.profile.mb_cap:
            if w.cfg.heltec_priority_eviction:
                # Candidate D: evict oldest spam/non-locked entry before locked owner entries
                idx = next((i for i, m in enumerate(b.mailbox) if not m.author_pk.startswith("pk_")), 0)
                b.mailbox.pop(idx)
            else:
                b.mailbox.pop(0)
            b.evictions += 1
    b.mailbox.append(replace(ev, expires_at_s=exp))
    return True


def _bridge_find_untimed_group_y(b: BridgeState, g: str, x: str) -> MailboxEvent | None:
    for m in b.mailbox:
        if m.at_s is None and not m.is_ack and m.group == g and x in m.ys:
            return m
    return None


def _bridge_close_group(w: World, b: BridgeState, g: str, done_x: str, publish_claim: bool) -> None:
    if g in b.done_groups:
        return
    _ring_add(b.done_groups, g, b.profile.done_cap)
    # Cancel armed fallbacks of g
    b.fallbacks = [f for f in b.fallbacks if f.group != g]
    # Drop unsent TIMED entries of g (untimed stay per PROTOCOL.md 4)
    b.mailbox = [m for m in b.mailbox if not (m.group == g and m.at_s is not None)]
    w.log(b.bridge_id, "group_close", f"g={g} by={done_x}")
    if publish_claim and not w.faults.drop_ephemeral_claims:
        for other in w.bridges.values():
            if other.bridge_id != b.bridge_id:
                bridge_on_done_claim(w, other, g, done_x, w.now_s)


def bridge_on_done_claim(w: World, b: BridgeState, g: str, done_x: str, created_at_s: int) -> bool:
    """P1.3: accept done claim ONLY if fresh (<=30s), done_x has local evidence, and belongs to untimed entry of g."""
    if not b.online or g in b.done_groups:
        return False
    if abs(w.now_s - created_at_s) > 30:
        return False
    has_local_report = (done_x in b.locks and b.locks[done_x].heard_at_s <= w.now_s + 5) or (
        b.profile.kind != "heltec" and done_x in w.relay_reports and w.relay_reports[done_x][1] <= w.now_s
    )
    if not has_local_report:
        return False
    if _bridge_find_untimed_group_y(b, g, done_x) is None:
        return False
    _bridge_close_group(w, b, g, done_x, publish_claim=False)
    return True


def _bridge_on_live_report_answer(w: World, b: BridgeState, x: str) -> None:
    """P1.1 & P2.8: cancel armed fallbacks and close groups ONLY after an actual send of the group."""
    # 1. Cancel armed fallbacks answered by x
    kept_fb: list[ArmedFallback] = []
    for fb in b.fallbacks:
        ex = _bridge_find_untimed_group_y(b, fb.group, x)
        if ex is not None:
            er = _bridge_find_untimed_group_y(b, fb.group, fb.ref_x)
            same_entry = er is not None and er.ev_id == ex.ev_id
            if not (same_entry and (x == fb.ref_x or w.now_s < fb.sent_s + 120)):
                w.log(b.bridge_id, "fb_cancel", f"g={fb.group} by={x}")
                continue
        kept_fb.append(fb)
    b.fallbacks = kept_fb

    # 2. Close groups with actual send_refs (P1.1: NEVER on unsent timed vias!)
    for g, refs in list(b.send_refs.items()):
        if not refs or g in b.done_groups:
            continue
        ex = _bridge_find_untimed_group_y(b, g, x)
        if ex is None:
            continue
        ok = True
        for ref_x, sent_s in refs:
            if w.now_s < sent_s:
                ok = False
                break
            er = _bridge_find_untimed_group_y(b, g, ref_x)
            if er is not None and er.ev_id == ex.ev_id and (x == ref_x or w.now_s < sent_s + 120):
                ok = False
                break
        if ok:
            _bridge_close_group(w, b, g, x, publish_claim=True)


def _bridge_plan(b: BridgeState, ev: MailboxEvent, pr: PathRecord) -> tuple[str, bool]:
    """Mirror of lt_bridge_plan / quietmesh.plan: returns (how, arm_fallback)."""
    path_valid = bool(pr.path) and len(pr.path) <= 2
    if ev.is_ack:
        if pr.heard_direct and ev.route in ("near", "direct"):
            return ("zero_hop", False)
        if not pr.heard_direct and ev.route == "direct" and ev.ack_routed_offered and path_valid:
            return ("path", False)
        if pr.heard_direct and ev.route == "direct" and not ev.ack_routed_offered and path_valid:
            return ("path", False)
        return ("skip", False)

    # Command entry
    if b.profile.is_own_node and (not ev.target_ps or b.pubkey not in ev.target_ps):
        return ("zero_hop", False) if pr.heard_direct else ("skip", False)
    if ev.route == "near":
        return ("zero_hop", False) if pr.heard_direct else ("skip", False)
    if ev.route == "direct":
        if pr.heard_direct:
            return ("zero_hop", False)
        if path_valid:
            return ("path", False)
        return ("skip", False)
    if ev.route == "both":
        if pr.heard_direct:
            return ("zero_hop", ev.fb_allowed and ev.group is not None)
        if path_valid:
            return ("path", ev.fb_allowed and ev.group is not None)
        return ("flood", False)
    # route == "flood"
    if pr.heard_direct:
        return ("zero_hop", False)
    if path_valid:
        return ("path", ev.fb_allowed and ev.group is not None)
    return ("flood", False)


def _bridge_overhear_cmd(b: BridgeState, pkt: CommandPacket) -> None:
    """P1.4: only FLOODED commands (or 0xFF6C fallback) count as heard-on-air."""
    if not b.online:
        return
    if pkt.is_retry:
        b.heard_fallback_payloads.add(pkt.payload_id)
        b.fallbacks = [f for f in b.fallbacks if f.cmd_pkt.payload_id != pkt.payload_id]
        return
    if not pkt.is_direct:
        _ring_add(b.onair_payloads, pkt.payload_id, b.profile.onair_cap)


def _bridge_tx_command(w: World, b: BridgeState, ev: MailboxEvent, pr: PathRecord | None,
                       target_n: int, slot_k: int) -> CommandPacket | None:
    assert ev.cmd is not None
    payload_id = f"pc:{ev.cmd.cmd_id}:{target_n}:{slot_k}"
    if payload_id in b.onair_payloads:
        b.sent_ev_ids.add(ev.ev_id)
        return None
    if ev.group and ev.at_s is not None and ev.group in b.done_groups:
        return None

    if pr is None:
        # Own-node blind zero-hop at timed slot (PROTOCOL.md 4.1)
        how, arm_fb = "zero_hop", False
        path: tuple[str, ...] = ()
        scope: str | None = None
    else:
        how, arm_fb = _bridge_plan(b, ev, pr)
        path = tuple(reversed(pr.path)) if how == "path" else ()
        scope = pr.scope if how == "flood" else None
    if how == "skip":
        return None

    # P1.2: simulate radio TX failure BEFORE marking onair or sent!
    if b.tx_fail_count > 0:
        b.tx_fail_count -= 1
        w.log(b.bridge_id, "tx_fail", f"cmd={ev.cmd.cmd_id} k={slot_k} how={how}")
        return None

    # Success! Now mark on-air and sent (P1.2)
    _ring_add(b.onair_payloads, payload_id, b.profile.onair_cap)
    b.sent_ev_ids.add(ev.ev_id)
    if how == "zero_hop":
        b.tx_direct_cmds += 1
        w.mesh_direct_total += 1
    elif how == "path":
        b.tx_routed_cmds += 1
        w.mesh_routed_total += 1
    else:
        b.tx_flood_cmds += 1
        w.mesh_floods_total += 1

    if ev.group:
        ref_x = pr.x if pr is not None else (ev.vias[0] if ev.vias else "")
        refs = b.send_refs.setdefault(ev.group, [])
        refs.append((ref_x, w.now_s))
        if len(b.send_refs) > b.profile.sref_cap:
            oldest_g = next(iter(b.send_refs))
            del b.send_refs[oldest_g]

    pkt = CommandPacket(
        cmd_id=ev.cmd.cmd_id,
        seq=ev.cmd.seq,
        kind=ev.cmd.kind,
        group=ev.cmd.group,
        target_n=target_n,
        slot_k=slot_k,
        is_retry=False,
        is_direct=(how != "flood"),
        path=path,
        scope=scope,
        payload_id=payload_id,
        sender_bridge=b.bridge_id,
        tx_time_s=w.now_s,
    )
    w.log(b.bridge_id, f"tx_cmd_{how}", f"cmd={ev.cmd.cmd_id} seq={ev.cmd.seq} k={slot_k}")

    # Notify overhearing bridges (P1.4 test!)
    if how == "flood":
        for other in w.bridges.values():
            if other.bridge_id != b.bridge_id:
                _bridge_overhear_cmd(other, pkt)
    elif how == "zero_hop":
        for other_id in w.topology.bridge_overhears_direct.get(b.bridge_id, ()):
            if other_id in w.bridges:
                _bridge_overhear_cmd(w.bridges[other_id], pkt)

    if arm_fb and ev.group:
        fb_pkt = replace(pkt, is_retry=True, is_direct=False, path=(), scope=pr.scope if pr else None)
        if len(b.fallbacks) < b.profile.fb_cap:
            b.fallbacks.append(ArmedFallback(
                group=ev.group,
                ref_x=pr.x if pr else "",
                due_s=w.now_s + 12,
                sent_s=w.now_s,
                cmd_pkt=fb_pkt,
            ))
    return pkt


# ------------------------------------------------------------------ Client (Android / PWA)

def publish_anchors(w: World, client_id: str, counters: list[int]) -> None:
    c = w.clients[client_id]
    if not c.online:
        return
    target_ps = tuple(sorted(c.known_bridge_pks)) if (c.kind == "android" and c.known_bridge_pks) else ()
    for n in counters:
        ys = tuple(tag_x(n, j) for j in CopyKind)
        ev = MailboxEvent(
            ev_id=w.new_ev_id("anc"),
            author_pk=tag_pk(n),
            ys=ys,
            is_ack=False,
            is_anchor=True,
            route="flood",
            created_at_s=w.now_s - 70,  # known > anchor_lead_s before report
            expires_at_s=w.now_s + 50 * 3600,
            target_ps=target_ps,
        )
        w.relay_mailbox.append(ev)
        for b in w.bridges.values():
            bridge_ingest_mailbox(w, b, ev)


def queue_command(w: World, client_id: str, kind: str, seq: int | None = None,
                  cmd_id: str | None = None, route_pref: str = "flood") -> CommandSpec:
    c = w.clients[client_id]
    if seq is None:
        avoid = {c.cmd_seq_prev & 0x0F}
        if c.last_report is not None:
            avoid.add(c.last_report.cmd_seq_low4 & 0x0F)
        seq = next(s for s in range(1, 256) if (s & 0x0F) not in avoid)
    c.cmd_seq_prev = seq
    cid = cmd_id or f"cmd_{client_id}_{seq}_{w.now_s}"
    grp = f"{abs(hash(cid)) & 0xFFFFFFFFFFFFFFFF:016x}"
    ttl = 3600 if kind == "BEEP" else (48 * 3600 if kind == "LOST" else 12 * 3600)
    spec = CommandSpec(
        cmd_id=cid,
        client_id=client_id,
        seq=seq,
        kind=kind,  # type: ignore[arg-type]
        group=grp,
        queued_at_s=w.now_s,
        expires_at_s=w.now_s + ttl,
        route_pref=route_pref,  # type: ignore[arg-type]
    )
    c.pending = PendingClientCmd(spec=spec, queued_at_n=c.last_n)
    w.log(client_id, "queue_cmd", f"id={cid} kind={kind} seq={seq} (low4={seq & 0xF}) grids={[g.n for g in c.grids()]}")

    # Publish untimed entries for next 10 counters
    base_n = max(c.last_n, 0)
    for k in range(1, 11):
        n = base_n + k
        ev = MailboxEvent(
            ev_id=w.new_ev_id("cmd_u"),
            author_pk=tag_pk(n),
            ys=tuple(tag_x(n, j) for j in CopyKind),
            is_ack=False,
            is_anchor=False,
            route=route_pref,  # type: ignore[arg-type]
            created_at_s=w.now_s,
            expires_at_s=spec.expires_at_s,
            group=grp,
            cmd=spec,
            slot_k=0,
        )
        w.relay_mailbox.append(ev)
        for b in w.bridges.values():
            bridge_ingest_mailbox(w, b, ev)

    # Publish timed entries for every grid the client holds (up to 3 slots per grid, within 25h cap!)
    grids = c.grids()
    lost_or_track = kind in ("LOST", "TRACK")
    for slot_k in (1, 2, 3):
        sends: list[tuple[Grid, int]] = []
        for g in grids:
            at_s = g.slot_time_s(slot_k, w.tag.interval_s) + 1
            if at_s > w.now_s + 5 and at_s <= spec.expires_at_s and at_s <= g.t0_s + 25 * 3600 - 60:
                sends.append((g, at_s))
        if not sends:
            continue
        max_at = max(at for _, at in sends)
        for g, at_s in sends:
            vias = g.vias if g.vias else (tag_x(g.n, CopyKind.FLOOD_HOME),)
            fb_ok = True if lost_or_track else (at_s == max_at)
            ev = MailboxEvent(
                ev_id=w.new_ev_id("cmd_t"),
                author_pk=tag_pk(g.n),
                ys=(f"slot:{g.n}:{slot_k}",),
                is_ack=False,
                is_anchor=False,
                route="both" if (slot_k > 1 or lost_or_track) else "flood",
                created_at_s=w.now_s,
                expires_at_s=min(at_s + 600, spec.expires_at_s),
                group=grp,
                at_s=at_s,
                vias=vias,
                fb_allowed=fb_ok,
                cmd=spec,
                slot_k=slot_k,
            )
            w.relay_mailbox.append(ev)
            for b in w.bridges.values():
                bridge_ingest_mailbox(w, b, ev)
    return spec


def _client_update_anchor(w: World, c: ClientState, rep: ReportPacket, recv_s: int,
                          live_ack: bool, still: bool, due_in_gap: bool) -> None:
    flood = rep.j.is_flood
    n = rep.n
    if n < c.last_n:
        return
    if n == c.last_n:
        # Update vias on existing grid(s) for n
        prev_t, prev_vias = c.seen.get(n, (recv_s, ()))
        vias = tuple(dict.fromkeys((*prev_vias, rep.x)))
        c.seen[n] = (prev_t, vias)
        if flood:
            if not (c.a and c.a.n == n):
                c.a = Grid(n, recv_s, vias=vias)
            else:
                c.a = replace(c.a, vias=vias)
            c.cands, c.known = [], True
        elif live_ack and not any(g.n == n for g in c.cands) and not (c.a and c.a.n == n):
            if len(c.cands) >= 2:
                c.known = False
            else:
                c.cands.append(Grid(n, prev_t, vias=vias))
        return

    m = c.last_n
    if w.cfg.anchor_delta_2bit and rep.anchor_delta < 3:
        # Candidate v3: 2-bit anchor_delta = n - n_a in {1, 2}
        target_na = n - rep.anchor_delta
        g = next((x for x in c.grids() if x.n == target_na), None)
        if g is None and target_na in c.seen:
            st, sv = c.seen[target_na]
            g = Grid(target_na, st, vias=sv)
        c.a, c.cands = g, []
        c.known = g is not None
    elif rep.sync:
        g = next((x for x in c.grids() if x.n == n - 1), None)
        if g is None and (n - 1) in c.seen:
            st, sv = c.seen[n - 1]
            g = Grid(n - 1, st, vias=sv)
        c.a, c.cands = g, []
        c.known = g is not None
    elif m >= 0:
        if n == m + 1:
            c.cands = [g for g in c.cands if g.n != m]
        elif n == m + 2:
            # Current v0.16.3 keeps A & known=True; Candidate A (strict_gap2_unknown) detects that m could have
            # flooded (if m wasn't already confirmed as A) and m+1 (which carried SYNC) was dropped!
            if w.cfg.strict_gap2_unknown and (c.a is None or c.a.n != m):
                c.known = False
        elif n > m + 2:
            if w.cfg.strict_gap_gt2_unknown or not (still and not due_in_gap):
                c.known = False

    c.seen[n] = (recv_s, (rep.x,))
    c.seen = {k: v for k, v in c.seen.items() if k >= n - 8}
    c.last_n = n
    if flood:
        c.a, c.cands, c.known = Grid(n, recv_s, vias=(rep.x,)), [], True
    elif live_ack:
        if len(c.cands) >= 2:
            c.known = False
        else:
            c.cands.append(Grid(n, recv_s, vias=(rep.x,)))


def client_on_report(w: World, c: ClientState, rep: ReportPacket, recv_s: int,
                     via_direct_node: bool = False) -> AckPacket | None:
    if not c.online:
        return None
    if (rep.n, rep.j, c.client_id) in w.faults.drop_report_to_client:
        return None

    is_new = rep.n > c.last_n
    prev_rep = c.last_report
    prev_t = c.last_report_at_s
    still = prev_rep is not None and not rep.moved and rep.has_fix and prev_rep.has_fix
    gap_s = (recv_s - prev_t) if prev_t is not None else 0
    hold_sec = w.tag.hold_s()
    due_in_gap = gap_s >= 86400 or (hold_sec is not None and gap_s >= hold_sec)

    # Settle SYNC / gaps / flood on the new report FIRST (live_ack=False), so KEEP_ANCHOR (reanchor=False)
    # sees the post-report anchor (e.g. SYNC clearing cands reactivates KEEP_ANCHOR immediately, while a gap
    # that marks known=False forces reanchor=True). Mirrors LibreTagApp.kt and pwa/src/lib/app.js.
    _client_update_anchor(w, c, rep, recv_s, False, still, due_in_gap)

    # Decide live ACK (age < 40 s)
    age_s = w.now_s - rep.tx_time_s
    wants_live_ack = is_new and age_s < 40 and not (c.kind == "pwa" and rep.j == CopyKind.ROUTED)
    ack_pkt: AckPacket | None = None
    ack_sent_to_air = False
    if wants_live_ack:
        routed_offered = rep.j.is_flood and not rep.moved
        more = c.pending is not None and not c.pending.confirmed
        # Candidate F: with explicit_ack_anchor_bit (wire KEEP_ANCHOR = 0x40 = !reanchor), only ask tag to
        # re-anchor when: flood, no uniquely confirmed anchor yet (a is None / !known / cands non-empty),
        # anchor age >= 12 h (well before 25 h bridge via limit), hold == 0, moved, or new bridge needs a via.
        anchor_vias = set(c.a.vias) if c.a is not None else set()
        new_bridge_needs_via = any(
            b.online and rep.x in b.locks and not (anchor_vias & set(b.locks.keys()))
            for b in w.bridges.values()
        )
        reanchor = True if not w.cfg.explicit_ack_anchor_bit else (
            rep.j.is_flood or c.a is None or not c.known or bool(c.cands)
            or (w.now_s - c.a.t0_s >= 12 * 3600)
            or w.tag.hold == 0 or rep.moved or new_bridge_needs_via
        )
        # Try own-node zero-hop first if direct
        if via_direct_node and c.own_node_bridge and rep.j != CopyKind.ROUTED:
            b = w.bridges[c.own_node_bridge]
            if b.online:
                ack_pkt = AckPacket(rep.n, 0, False, w.tag.hold, more, (), f"pa:{rep.n}:0:near", b.bridge_id, w.now_s, reanchor=reanchor)
                b.tx_acks += 1
                w.mesh_direct_total += 1
                ack_sent_to_air = True
        else:
            # Publish live ACK mailbox entry for bridges that heard rep.x
            ev = MailboxEvent(
                ev_id=w.new_ev_id("ack"),
                author_pk=tag_pk(rep.n),
                ys=(rep.x,),
                is_ack=True,
                is_anchor=False,
                route="direct" if (routed_offered or rep.j == CopyKind.ROUTED) else "near",
                created_at_s=w.now_s,
                expires_at_s=w.now_s + 600,
                ack_n=rep.n,
                ack_hold=w.tag.hold,
                ack_more=more,
                ack_routed_offered=routed_offered,
            )
            for b in w.bridges.values():
                if not b.online or rep.x not in b.locks:
                    continue
                pr = b.locks[rep.x]
                if ev.author_pk not in pr.locked_pks:
                    continue
                how, _ = _bridge_plan(b, ev, pr)
                if how == "zero_hop":
                    ack_pkt = AckPacket(rep.n, 0, False, w.tag.hold, more, (), f"pa:{rep.n}:0:near", b.bridge_id, w.now_s, reanchor=reanchor)
                    b.tx_acks += 1
                    w.mesh_direct_total += 1
                    ack_sent_to_air = True
                    break
                elif how == "path":
                    ack_pkt = AckPacket(rep.n, 0, True, w.tag.hold, more, pr.path, f"pa:{rep.n}:0:routed", b.bridge_id, w.now_s, reanchor=reanchor)
                    b.tx_acks += 1
                    w.mesh_routed_total += 1
                    ack_sent_to_air = True
                    break

    # Add candidate only if live ACK requested re-anchoring (and was sent, if require_ack_sent_for_cand)
    reanchor_asked = (ack_pkt.reanchor if ack_pkt is not None else (not w.cfg.explicit_ack_anchor_bit))
    live_ack_for_anchor = wants_live_ack and reanchor_asked and (ack_sent_to_air if w.cfg.require_ack_sent_for_cand else True)
    if live_ack_for_anchor:
        _client_update_anchor(w, c, rep, recv_s, True, still, due_in_gap)

    if is_new:
        c.last_report = rep
        c.last_report_at_s = recv_s
        c.last_report_via_direct_node = via_direct_node
        if wants_live_ack:
            c.last_ack = ClientAckRec(
                n=rep.n,
                at_s=w.now_s,
                hold=w.tag.hold,
                timed=False,
                routed=(ack_pkt.routed if ack_pkt else False),
                note_received=ack_sent_to_air and not w.faults.drop_ephemeral_claims,
            )

    # Command confirmation (QuietPlan.confirms / P1.6)
    if c.pending is not None and not c.pending.confirmed and is_new and rep.cmd_ack:
        p = c.pending
        want_mode = {"LOST": TagMode.LOST, "TRACK": TagMode.TRACK, "NORMAL": TagMode.IDLE}.get(p.spec.kind)
        mode_ok = want_mode is None or want_mode == rep.mode
        seq_ok = (rep.cmd_seq_full == p.spec.seq) if w.cfg.full_cmd_seq_8bit else ((p.spec.seq & 0x0F) == (rep.cmd_seq_low4 & 0x0F))
        time_ok = recv_s + 15 >= p.spec.queued_at_s
        if seq_ok and mode_ok and time_ok and rep.n > p.queued_at_n:
            p.confirmed = True
            p.confirmed_by_n = rep.n
            p.confirmed_at_s = recv_s
            w.log(c.client_id, "cmd_confirmed", f"id={p.spec.cmd_id} seq={p.spec.seq} by_n={rep.n}")

    return ack_pkt


def client_is_silent(w: World, c: ClientState) -> bool:
    """Exact mirror of Status.silentAt + QuietPlan.silentDeadline (+ Candidate B BLE owner suppression)."""
    rep = c.last_report
    if rep is None or c.last_report_at_s is None:
        return False
    if w.cfg.ble_owner_suppresses_silent and c.ble_sees_tag:
        return False
    next_s = c.last_report_at_s + (rep.next_in_s if rep.next_in_s > 0 else w.tag.period_s)
    allowed_missed = 0 if (rep.quiet or rep.mode != TagMode.IDLE) else 1
    base = next_s + allowed_missed * w.tag.period_s + 1800  # 30 min SILENT_MARGIN
    # QuietPlan.silentDeadline
    if rep.mode == TagMode.IDLE:
        acked = c.last_ack is not None and c.last_ack.n == rep.n and not c.last_ack.timed
        is_near = rep.j == CopyKind.HELLO or acked
        if is_near and c.last_ack is not None:
            hs = w.tag.hold_s()
            if hs is not None:
                base = max(base, c.last_ack.at_s + hs + w.tag.period_s + 1800)
        elif rep.j == CopyKind.ROUTED:
            base += w.tag.interval_s
    return w.now_s > base


# ------------------------------------------------------------------ Tag execution & mesh delivery

def _tag_execute_command(w: World, pkt: CommandPacket) -> bool:
    t = w.tag
    # Check cmd_seq dedupe (0.10.6: already answered in this wake-up sends no new report)
    if pkt.seq == t.last_cmd_seq:
        return False
    t.last_cmd_seq = pkt.seq
    t.cmd_ack_left = 3
    t.answered_seqs_wakeup.add(pkt.seq)
    t.executed_cmds.append((pkt.cmd_id, pkt.seq, w.now_s))
    if pkt.kind == "TRACK":
        t.mode = TagMode.TRACK
        t.mode_until_s = w.now_s + 3600
    elif pkt.kind == "LOST":
        t.mode = TagMode.LOST
        t.mode_until_s = w.now_s + 24 * 3600
    elif pkt.kind == "NORMAL":
        t.mode = TagMode.IDLE
        t.mode_until_s = 0
    w.log("tag", "cmd_exec", f"id={pkt.cmd_id} kind={pkt.kind} seq={pkt.seq} via={pkt.sender_bridge} k={pkt.slot_k}")
    return True


def _tag_on_ack(w: World, ack: AckPacket, t_first_s: int) -> bool:
    t = w.tag
    if ack.k == 0 and ack.n in w.faults.drop_ack_for_n:
        w.log("rf", "drop_ack", f"n={ack.n} k=0")
        return False
    if ack.k > 0 and ack.n in w.faults.drop_timed_ack_for_n:
        w.log("rf", "drop_timed_ack", f"n={ack.n} k={ack.k}")
        return False
    if ack.routed:
        if t.link == LinkMode.NEAR and t.last_ack_s == w.now_s:
            return False  # near ACK already taken in this window
        t.link = LinkMode.ROUTED
        t.path = ack.path
    else:
        t.link = LinkMode.NEAR
        t.path = ()
        t.hold = ack.hold
        t.last_ack_s = w.now_s
    t.pending_moved = False
    t.ladder_level = 0
    # PROTOCOL.md 2.6: ONLY live ACK (k == 0) with reanchor=True moves the anchor and drops prev!
    if ack.k == 0 and ack.reanchor:
        if t.anchor is None or t.anchor.n != ack.n:
            t.anchor = Grid(ack.n, t_first_s, early_s=0)
        t.prev = None
        t.prev_slots_left = 0
    w.log("tag", "rx_ack", f"n={ack.n} k={ack.k} routed={ack.routed} link={t.link.value} anchor={t.anchor.n if t.anchor else None}")
    return True


def _deliver_report_on_rf(w: World, rep: ReportPacket) -> tuple[AckPacket | None, list[CommandPacket]]:
    """Propagate a report packet over MeshCore RF to bridges, relays, and clients; return live ACK & untimed cmds."""
    if (rep.n, rep.j) in w.faults.drop_report_copies:
        w.log("rf", "drop_report", f"n={rep.n} j={rep.j.name}")
        return None, []

    acks: list[AckPacket] = []
    cmds: list[CommandPacket] = []

    # Determine which bridges hear this report copy on RF
    hearing: list[tuple[BridgeState, bool, tuple[str, ...], int, str | None]] = []
    for bid, b in w.bridges.items():
        if not b.online:
            continue
        if (rep.n, rep.j, bid) in w.faults.drop_report_to_bridge:
            continue
        if rep.j == CopyKind.HELLO:
            if bid in w.topology.direct_bridges:
                hearing.append((b, True, (), 0, None))
        elif rep.j == CopyKind.ROUTED:
            if bid in w.topology.routed_bridges and w.topology.routed_bridges[bid] == rep.path:
                hearing.append((b, True, rep.path, len(rep.path), None))
        else:  # FLOOD
            if bid in w.topology.direct_bridges:
                hearing.append((b, True, (), 0, rep.scope))
            elif bid in w.topology.routed_bridges:
                p = w.topology.routed_bridges[bid]
                hearing.append((b, False, p, len(p), rep.scope))
            elif bid in w.topology.flood_bridges:
                hops, bscope = w.topology.flood_bridges[bid]
                if rep.scope is None or rep.scope in b.regions or bscope == rep.scope:
                    hearing.append((b, False, (), hops, rep.scope))

    # Bridges ingest report -> lock keys -> check answers (P1.1/P2.8) -> trigger untimed commands
    published_to_relay = False
    for b, heard_direct, path, hops, scope in hearing:
        # Store PathRecord (bounded by lock_cap!)
        if rep.x not in b.locks and len(b.locks) >= b.profile.lock_cap:
            oldest_x = min(b.locks.items(), key=lambda kv: kv[1].heard_at_s)[0]
            del b.locks[oldest_x]
            b.evictions += 1
        pr = PathRecord(rep.x, heard_direct, path, hops, scope, w.now_s)
        # Lock keys from anchors & untimed entries known before report
        for pk, (ys, exp) in b.anchors.items():
            if exp > w.now_s and rep.x in ys and pk == rep.author_pk:
                pr.locked_pks.add(pk)
        for m in b.mailbox:
            if m.at_s is None and m.expires_at_s > w.now_s and rep.x in m.ys and m.author_pk == rep.author_pk:
                pr.locked_pks.add(m.author_pk)
        b.locks[rep.x] = pr

        # P1.1 & P2.8: live report answer check
        _bridge_on_live_report_answer(w, b, rep.x)

        # Receipt (direct only) -> clients learn bridge key
        if heard_direct and not b.profile.is_own_node:
            for c in w.clients.values():
                if c.online and c.kind == "android":
                    c.known_bridge_pks.add(b.pubkey)

        # Publish kind 4243 to relays (unless own-node private)
        if not b.profile.is_own_node:
            published_to_relay = True

        # Check untimed commands waiting for rep.x
        for m in list(b.mailbox):
            if m.at_s is None and not m.is_ack and m.ev_id not in b.sent_ev_ids and rep.x in m.ys:
                if m.author_pk in pr.locked_pks:
                    cpkt = _bridge_tx_command(w, b, m, pr, rep.n, 0)
                    if cpkt is not None:
                        cmds.append(cpkt)

    if published_to_relay:
        w.relay_reports[rep.x] = (rep, w.now_s + w.faults.delay_relay_report_s)

    # Deliver report to clients (own-node directly if heard, else via relay)
    for c in w.clients.values():
        if not c.online:
            continue
        direct_via_own = False
        if c.own_node_bridge and any(b.bridge_id == c.own_node_bridge and hd for b, hd, *_ in hearing):
            direct_via_own = True
        if direct_via_own:
            ack = client_on_report(w, c, rep, w.now_s, via_direct_node=True)
            if ack is not None:
                acks.append(ack)
        elif published_to_relay and w.faults.delay_relay_report_s < 40:
            # Relay delivers live
            ack = client_on_report(w, c, rep, w.now_s, via_direct_node=False)
            if ack is not None:
                acks.append(ack)

    return (acks[0] if acks else None), cmds


def _deliver_cmd_to_tag(w: World, pkt: CommandPacket) -> bool:
    """Check RF reachability + faults for a command packet reaching the tag."""
    t = w.tag
    bid = pkt.sender_bridge
    if pkt.is_direct and not pkt.path:  # zero-hop
        if bid not in w.topology.direct_bridges or (pkt.cmd_id, pkt.slot_k) in w.faults.drop_cmd_direct:
            return False
    elif pkt.is_direct and pkt.path:    # routed along path
        if bid not in w.topology.routed_bridges or (pkt.cmd_id, pkt.slot_k) in w.faults.drop_cmd_path:
            return False
    else:                               # flood
        if (pkt.cmd_id, pkt.slot_k) in w.faults.drop_cmd_flood:
            return False
    # Check tag is actually listening for (target_n, slot_k)
    if pkt.slot_k > 0:
        if not any(g.n == pkt.target_n for g in t.active_grids()):
            w.log("tag", "miss_cmd_grid", f"cmd={pkt.cmd_id} for_grid={pkt.target_n} active={[g.n for g in t.active_grids()]}")
            return False
    return _tag_execute_command(w, pkt)


def _send_cmd_answer(w: World) -> None:
    """PROTOCOL.md 3.5: quick CMD_ACK answer report within 2 s of command execution."""
    t = w.tag
    t.n += 1
    n = t.n
    sync = t.anchor is not None and t.anchor.n == n - 1
    delta = min(3, n - t.anchor.n) if t.anchor is not None else 3
    j = CopyKind.HELLO if t.link == LinkMode.NEAR else (CopyKind.ROUTED if t.link == LinkMode.ROUTED else CopyKind.FLOOD_HOME)
    rep = ReportPacket(
        n=n, j=j, x=tag_x(n, j), sync=sync, anchor_delta=delta, mode=t.mode,
        quiet=False, quiet_reason=QuietReason.NONE, has_fix=False, moved=False,
        cmd_ack=True, cmd_seq_low4=t.last_cmd_seq & 0x0F, cmd_seq_full=t.last_cmd_seq,
        next_in_s=t.period_s, scope=("sk-ba" if j.is_flood else None),
        path=(t.path if j == CopyKind.ROUTED else ()), tx_time_s=w.now_s, author_pk=tag_pk(n),
    )
    if j.is_flood:
        t.total_floods += 1
        w.mesh_floods_total += 1
        t.all_flood_times.append(w.now_s)
        if t.anchor is not None:
            t.prev, t.prev_slots_left = t.anchor, 3
        t.anchor = Grid(n, w.now_s, early_s=0)
    elif j == CopyKind.ROUTED:
        t.total_routed_tx += 1
        w.mesh_routed_total += 1
    else:
        t.total_direct_tx += 1
        w.mesh_direct_total += 1
    w.log("tag", "tx_cmd_answer", f"n={n} j={j.name} seq={t.last_cmd_seq}")
    ack, _ = _deliver_report_on_rf(w, rep)
    if ack is not None:
        if _tag_on_ack(w, ack, w.now_s):
            t.cmd_ack_left = 0


def tag_wakeup(w: World, *, moved: bool | None = None, has_fix: bool | None = None,
               in_zone: bool | None = None, owner_near: bool | None = None,
               is_event: bool = False) -> ReportPacket | None:
    """Simulate one reporting wake-up of the tag (lt_wake_decide + lt_link_decide + listen window)."""
    t = w.tag
    t.answered_seqs_wakeup.clear()
    t.wakeup_idx += 1
    if moved is not None:
        t.moved = moved
    if has_fix is not None:
        t.has_fix = has_fix
    if in_zone is not None:
        t.in_zone = in_zone
    if owner_near is not None:
        t.owner_near = owner_near

    # Mode expiration
    if t.mode != TagMode.IDLE and t.mode_until_s > 0 and w.now_s >= t.mode_until_s:
        t.mode = TagMode.IDLE

    # Quiet decision (PROTOCOL.md 2.1: zone > owner > parked; owner stays silent between 8h heartbeats!)
    new_quiet = QuietReason.NONE
    if t.mode == TagMode.IDLE and not is_event:
        if t.in_zone and t.has_fix:
            new_quiet = QuietReason.ZONE
        elif t.owner_near:
            new_quiet = QuietReason.OWNER
        elif t.has_fix and not t.moved:
            t.parked_count += 1
            if t.still_after > 0 and t.parked_count >= t.still_after:
                new_quiet = QuietReason.PARKED
        else:
            t.parked_count = 0

    if new_quiet == QuietReason.OWNER:
        first_owner = t.quiet_reason != QuietReason.OWNER
        hb_due = w.now_s - t.last_quiet_report_s >= 8 * 3600
        t.quiet_reason = QuietReason.OWNER
        if not first_owner and not hb_due:
            # Silent between 8h heartbeats! Only listens on check slot (no report TX)
            w.log("tag", "quiet_owner_silent", f"n={t.n}")
            return None
        t.last_quiet_report_s = w.now_s
    else:
        t.quiet_reason = new_quiet

    # Build report n + 1
    t.n += 1
    n = t.n
    sync = t.anchor is not None and t.anchor.n == n - 1
    delta = min(3, n - t.anchor.n) if t.anchor is not None else 3
    t_first = w.now_s

    # lt_link_decide
    if t.link == LinkMode.ROUTED and t.moved and t.has_fix:
        t.link = LinkMode.FAR
        t.path = ()

    hs = t.hold_s()
    hold_out = t.link == LinkMode.NEAR and (hs is None or w.now_s - t.last_ack_s >= hs)
    hb_due = t.link != LinkMode.NEAR and (w.now_s - t.last_flood_s >= 24 * 3600)
    must = is_event or t.mode != TagMode.IDLE or hold_out or (t.link == LinkMode.FAR and t.moved) or hb_due or (
        t.link == LinkMode.NEAR and t.moved and t.ack_patience >= 2
    )
    idle_fallback = t.mode == TagMode.IDLE and not is_event
    flood_allowed = must and (not idle_fallback or t.idle_budget_left(w.now_s) > 0)

    if t.link == LinkMode.NEAR:
        first_j = CopyKind.HELLO
    elif t.link == LinkMode.ROUTED and must and t.path:
        first_j = CopyKind.ROUTED
    elif t.link == LinkMode.FAR and flood_allowed:
        first_j = CopyKind.FLOOD_HOME
    else:
        first_j = CopyKind.HELLO

    next_in = (8 * 3600 if t.quiet_reason == QuietReason.OWNER else
               24 * 3600 if t.quiet_reason in (QuietReason.ZONE, QuietReason.PARKED) else t.period_s)
    rep = ReportPacket(
        n=n, j=first_j, x=tag_x(n, first_j), sync=sync, anchor_delta=delta, mode=t.mode,
        quiet=(t.quiet_reason != QuietReason.NONE), quiet_reason=t.quiet_reason,
        has_fix=t.has_fix, moved=t.moved, cmd_ack=(t.cmd_ack_left > 0),
        cmd_seq_low4=t.last_cmd_seq & 0x0F, cmd_seq_full=t.last_cmd_seq,
        next_in_s=next_in, scope=("sk-ba" if first_j.is_flood else None),
        path=(t.path if first_j == CopyKind.ROUTED else ()), tx_time_s=t_first, author_pk=tag_pk(n),
    )
    if t.cmd_ack_left > 0:
        t.cmd_ack_left -= 1

    # Transmit first copy
    if first_j.is_flood:
        t.total_floods += 1
        w.mesh_floods_total += 1
        t.last_flood_s = w.now_s
        t.all_flood_times.append(w.now_s)
        if idle_fallback:
            t.idle_flood_times.append(w.now_s)
        if t.anchor is not None:
            t.prev, t.prev_slots_left = t.anchor, 3
        t.anchor = Grid(n, w.now_s, early_s=0)
    elif first_j == CopyKind.ROUTED:
        t.total_routed_tx += 1
        w.mesh_routed_total += 1
    else:
        t.total_direct_tx += 1
        w.mesh_direct_total += 1

    w.log("tag", f"tx_{first_j.name}", f"n={n} sync={sync} quiet={t.quiet_reason.value} link={t.link.value}")
    ack, cmds = _deliver_report_on_rf(w, rep)
    got_ack = ack is not None and _tag_on_ack(w, ack, t_first)
    if got_ack:
        t.cmd_ack_left = 0

    executed_any = False
    for cpkt in cmds:
        if _deliver_cmd_to_tag(w, cpkt):
            executed_any = True

    # Decision point (12 s): unconfirmed cheap copy -> fallback flood copy 0!
    if not got_ack and not first_j.is_flood and must and flood_allowed:
        w.now_s += 12
        if t.link == LinkMode.ROUTED:
            t.link = LinkMode.FAR
            t.path = ()
        f_rep = replace(rep, j=CopyKind.FLOOD_HOME, x=tag_x(n, CopyKind.FLOOD_HOME),
                        scope="sk-ba", path=(), tx_time_s=w.now_s)
        t.total_floods += 1
        w.mesh_floods_total += 1
        t.last_flood_s = w.now_s
        t.all_flood_times.append(w.now_s)
        if idle_fallback:
            t.idle_flood_times.append(w.now_s)
        # Anchor moves to n with early_s = 12, prev kept for 3 slots!
        if t.anchor is not None and t.anchor.n != n:
            t.prev, t.prev_slots_left = t.anchor, 3
        t.anchor = Grid(n, w.now_s, early_s=12)
        w.log("tag", "tx_FLOOD_FALLBACK", f"n={n} early=12 prev={t.prev.n if t.prev else None}")
        f_ack, f_cmds = _deliver_report_on_rf(w, f_rep)
        if f_ack is not None:
            _tag_on_ack(w, f_ack, t_first)
        for cpkt in f_cmds:
            if _deliver_cmd_to_tag(w, cpkt):
                executed_any = True
        rep = f_rep

    if executed_any:
        w.now_s += 2
        _send_cmd_answer(w)

    # Fire any bridge fallbacks that became due (12 s after command TX)
    tick_fallbacks(w, w.now_s + 13)
    return rep


def tag_check_slot(w: World, slot_k: int) -> bool:
    """Simulate a listening slot k on the tag's active grids (and bridges firing due timed entries)."""
    t = w.tag
    t.answered_seqs_wakeup.clear()
    if t.anchor is None:
        return False

    # Advance clock to t_k + 1 s of anchor (or check any due timed entries within active windows)
    tk_send = t.anchor.slot_time_s(slot_k, t.interval_s) + 1
    if tk_send > w.now_s:
        w.now_s = tk_send

    # Inject any forged done claims due by now
    for ts, fg, fx in list(w.faults.forged_done_claims):
        if ts <= w.now_s:
            for b in w.bridges.values():
                bridge_on_done_claim(w, b, fg, fx, ts)

    executed_any = False
    # Bridges execute due timed entries (including retry on P1.2 radio error within at + 20 s!)
    for attempt in range(2):
        for b in w.bridges.values():
            if not b.online:
                continue
            for ev in list(b.mailbox):
                if ev.at_s is None or ev.is_ack or ev.ev_id in b.sent_ev_ids:
                    continue
                if ev.expires_at_s <= w.now_s:
                    continue
                # Check if ev.at_s lands inside ANY of the tag's currently active listening windows
                in_window = False
                for g in t.active_grids():
                    lo, hi = g.window_s(ev.slot_k, t.interval_s, t.check_s)
                    if lo <= ev.at_s <= hi:
                        in_window = True
                        break
                if not in_window and abs(ev.at_s - w.now_s) > 20:
                    continue
                # Find heard via (or own-node blind zero-hop!)
                pr = next((b.locks[v] for v in ev.vias if v in b.locks and ev.author_pk in b.locks[v].locked_pks), None)
                if pr is None and not b.profile.is_own_node:
                    continue
                target_n = int(ev.ys[0].split(":")[1]) if ev.ys[0].startswith("slot:") else t.anchor.n
                cpkt = _bridge_tx_command(w, b, ev, pr, target_n, ev.slot_k)
                if cpkt is not None and in_window:
                    if _deliver_cmd_to_tag(w, cpkt):
                        executed_any = True
        if executed_any:
            break
        w.now_s += 2  # retry window (at + 2 s) for P1.2

    if executed_any:
        w.now_s += 2
        _send_cmd_answer(w)

    # Advance 12 s to fire any uncancelled fallback floods (still inside 30 s window!)
    w.now_s += 12
    fb_exec = tick_fallbacks(w, w.now_s, allow_tag_rx=True)
    if fb_exec and not executed_any:
        w.now_s += 2
        _send_cmd_answer(w)
        executed_any = True

    # Decrement previous grid countdown (PROTOCOL.md 2.6: kept for 3 slots after a flood)
    if t.prev is not None:
        t.prev_slots_left -= 1
        if t.prev_slots_left <= 0:
            w.log("tag", "prev_grid_expired", f"old_n={t.prev.n}")
            t.prev = None
            t.prev_slots_left = 0

    return executed_any


def tick_fallbacks(w: World, until_s: int, allow_tag_rx: bool = False) -> bool:
    """Fire any due armed 0xFF6C fallback floods across online bridges."""
    exec_any = False
    for b in w.bridges.values():
        if not b.online:
            continue
        remaining: list[ArmedFallback] = []
        for fb in b.fallbacks:
            if fb.due_s <= until_s:
                if fb.cmd_pkt.payload_id in b.heard_fallback_payloads:
                    w.log(b.bridge_id, "fb_skip_dup", f"g={fb.group}")
                    continue
                b.tx_fallback_floods += 1
                w.mesh_floods_total += 1
                w.log(b.bridge_id, "tx_fallback_flood", f"g={fb.group} cmd={fb.cmd_pkt.cmd_id}")
                for other in w.bridges.values():
                    if other.bridge_id != b.bridge_id:
                        _bridge_overhear_cmd(other, fb.cmd_pkt)
                if allow_tag_rx and _deliver_cmd_to_tag(w, fb.cmd_pkt):
                    exec_any = True
            else:
                remaining.append(fb)
        b.fallbacks = remaining
    return exec_any
