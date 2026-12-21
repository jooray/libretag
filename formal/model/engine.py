"""Executable formal transition engine for LibreTag LT3 / Quiet Mesh (firmware 0.11.0, app 0.17.0).

Every actor (Tag, MeshCore RF, Bridges [Python/Android/OwnNode/Heltec], Relays, Clients [Android/PWA])
acts strictly on its own local epistemic state. All mesh transmissions (direct, routed, flood) are
explicitly accounted for so the Flood Minimality invariant can be verified exactly.
"""

from __future__ import annotations

import hashlib
import sys
from dataclasses import replace
from pathlib import Path

_HOST_SRC = str(Path(__file__).resolve().parents[2] / "host" / "src")
if _HOST_SRC not in sys.path:
    sys.path.insert(0, _HOST_SRC)

from libretag.quietmesh import AppAnchor as RefAppAnchor, Grid as RefGrid  # noqa: E402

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


def _bridge_author_has_lock(b: BridgeState, pk: str) -> bool:
    """Real BridgeMesh::authorHasLock(pk): true iff pk is locked on at least one active PathRecord."""
    return any(pk in pr.locked_pks for pr in b.locks.values())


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
    # P2.11: 25 h plausibility check from max(heard_at, used_at) if via is already known
    if ev.at_s is not None and ev.vias:
        for v in ev.vias:
            pr = b.locks.get(v)
            if pr is not None and ev.at_s > max(pr.heard_at_s, pr.used_at_s) + 25 * 3600:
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
                    unlocked = [(pk, e) for pk, (_, e) in b.anchors.items() if not _bridge_author_has_lock(b, pk)]
                    if unlocked:
                        victim = min(unlocked, key=lambda kv: kv[1])[0]
                    elif _bridge_author_has_lock(b, ev.author_pk):
                        victim = min(b.anchors.items(), key=lambda kv: kv[1][1])[0]
                    else:
                        return False  # protect locally locked owners from global anchor spam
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
                # 0.10.8 priority + furthest-timed eviction (matches BridgeMesh.cpp & Lean heltecInsertV2):
                # 1) evict oldest unlocked spam if present
                # 2) if all stored entries are locked owners and incoming is unlocked spam -> reject incoming!
                # 3) for locked incoming timed -> evict furthest-in-future timed ONLY if incoming is sooner (never evict untimed!)
                # 4) for locked incoming untimed -> evict furthest-in-future timed, else oldest.
                spam_idx = next((i for i, m in enumerate(b.mailbox) if not _bridge_author_has_lock(b, m.author_pk)), None)
                if spam_idx is not None:
                    b.mailbox.pop(spam_idx)
                elif not _bridge_author_has_lock(b, ev.author_pk):
                    return False
                else:
                    timed_idxs = [i for i, m in enumerate(b.mailbox) if m.at_s is not None]
                    furthest_idx = max(timed_idxs, key=lambda i: b.mailbox[i].at_s or 0) if timed_idxs else None
                    if ev.at_s is not None:
                        if furthest_idx is not None and ev.at_s < (b.mailbox[furthest_idx].at_s or 0):
                            b.mailbox.pop(furthest_idx)
                        else:
                            return False
                    else:
                        b.mailbox.pop(furthest_idx if furthest_idx is not None else 0)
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
        fp=ev.cmd.fp,
        pt=ev.cmd.pt,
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
                  cmd_id: str | None = None, route_pref: str = "flood",
                  new_interval_s: int | None = None, new_report_every: int | None = None,
                  beep_s: int = 5) -> CommandSpec:
    c = w.clients[client_id]
    if seq is None:
        # PROTOCOL.md 3 (0.12.0): one after the newer of the tag's cmd_seq in the newest report and our own last
        from libretag.lt2 import next_seq
        seq = next_seq(c.last_report.cmd_seq if c.last_report is not None else None, c.cmd_seq_prev)
    c.cmd_seq_prev = seq
    cid = cmd_id or f"cmd_{client_id}_{seq}_{w.now_s}"
    grp = hashlib.sha256(cid.encode()).hexdigest()[:16]  # deterministic across runs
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
        new_interval_s=new_interval_s,
        new_report_every=new_report_every,
        beep_s=beep_s,
    )
    c.pending = PendingClientCmd(spec=spec, queued_at_n=c.last_n)
    w.log(client_id, "queue_cmd", f"id={cid} kind={kind} seq={seq} fp={spec.fp:02x} grids={[g.n for g in c.grids()]}")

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

    # Publish timed entries for every grid the client holds: its next 3 slots still ahead (within the 25 h cap)
    grids = c.grids()
    lost_or_track = kind in ("LOST", "TRACK")
    ahead: dict[int, list[tuple[int, int]]] = {}
    for gi, g in enumerate(grids):
        ks: list[tuple[int, int]] = []
        k = 1
        while len(ks) < 3:
            at_s = g.slot_time_s(k, g.interval_s) + 1
            if at_s > spec.expires_at_s or at_s > g.t0_s + 25 * 3600 - 60:
                break
            if at_s > w.now_s + 5:
                ks.append((k, at_s))
            k += 1
        ahead[gi] = ks
    for i in range(3):
        sends = [(grids[gi], *ks[i]) for gi, ks in ahead.items() if len(ks) > i]
        if not sends:
            continue
        max_at = max(at for _, _, at in sends)
        for g, slot_k, at_s in sends:
            vias = g.vias if g.vias else (tag_x(g.n, CopyKind.FLOOD_HOME),)
            fb_ok = True if lost_or_track else (at_s == max_at)
            ev = MailboxEvent(
                ev_id=w.new_ev_id("cmd_t"),
                author_pk=tag_pk(g.signing_n),
                ys=(f"slot:{g.n}:{slot_k}",),
                is_ack=False,
                is_anchor=False,
                route="both" if (i > 0 or lost_or_track) else "flood",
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


def _client_update_anchor(w: World, c: ClientState, rep: ReportPacket, recv_s: int, live_ack: bool) -> None:
    """The client's anchor rule IS the reference `libretag.quietmesh.AppAnchor.on_report` (LT3): the model
    converts its grids in and out and adds what the reference does not keep (vias, viaN, sched_cfg).
    A grid's interval/report_every come from the report's sched_cfg: SCHED_MISMATCH = 0 says the tag's
    anchor grid runs exactly that schedule, and with SCHED_MISMATCH = 1 the reference drops A."""
    n = rep.n
    first = n > c.last_n
    prev_grids = {(g.n, g.t0_s): g for g in c.grids()}
    prev_seen_vias = {k: vs for k, (_, vs) in c.seen.items()}
    ref = RefAppAnchor(
        a=RefGrid(c.a.n, c.a.t0_s * 1000) if c.a is not None else None,
        cands=[RefGrid(g.n, g.t0_s * 1000) for g in c.cands],
        last_n=c.last_n,
        seen={k: t_s * 1000 for k, (t_s, _) in c.seen.items()},
        known=c.known,
    )
    ref.on_report(n, int(rep.j), recv_s * 1000, rep.anchor_delta, live_ack=live_ack,
                  sched_mismatch=rep.sched_mismatch)
    iv, re_ = rep.sched_interval_s, rep.sched_report_every

    def to_grid(rg: RefGrid) -> Grid:
        t0 = rg.t0 // 1000
        old = prev_grids.get((rg.n, t0))
        vias = old.vias if old is not None else prev_seen_vias.get(rg.n, ())
        if rg.n == n and rep.x not in vias:
            vias = tuple(dict.fromkeys((*vias, rep.x)))[-5:]
        if old is not None and not (first or rg.n == n):
            return replace(old, vias=vias)
        if old is not None:
            return replace(old, vias=vias, interval_s=iv, report_every=re_)
        return Grid(rg.n, t0, vias=vias, interval_s=iv, report_every=re_)

    c.a = to_grid(ref.a) if ref.a is not None else None
    c.cands = [to_grid(rg) for rg in ref.cands]
    c.last_n = ref.last_n
    c.known = ref.known
    new_seen: dict[int, tuple[int, tuple[str, ...]]] = {}
    for k, t_ms in ref.seen.items():
        vs = prev_seen_vias.get(k, ())
        if k == n and rep.x not in vs:
            vs = tuple(dict.fromkeys((*vs, rep.x)))[-5:]
        new_seen[k] = (t_ms // 1000, vs)
    c.seen = new_seen


def _client_should_keep_anchor(w: World, c: ClientState, rep: ReportPacket) -> bool:
    """LT3 KEEP_ANCHOR rule (PROTOCOL.md 2.6 / 3.3; pwa acks.js shouldKeepAnchor, Android QuietPlan),
    decided on the anchor AFTER the report was applied. Purely local: no tag or bridge state."""
    if rep.j.is_flood or rep.must_flood or rep.sched_mismatch or rep.boot or rep.cmd_ack:
        return False
    if rep.mode != TagMode.IDLE:
        return False
    if c.a is None or not c.known or not c.a.vias:
        return False
    age_s = w.now_s - c.a.t0_s
    if age_s < 0 or age_s >= 6 * 3600:
        return False
    next_in_s = rep.next_in_s if rep.next_in_s > 0 else c.period_s
    return age_s + next_in_s < 20 * 3600


def _client_on_ack_note(w: World, c: ClientState, rep: ReportPacket, ack_pkt: AckPacket) -> None:
    """Two-client reconciliation: a bridge's 'ack sent' note naming another event than our own KEEP_ANCHOR
    ACK for report n means another controller may have re-anchored the tag on n (pwa shouldReconcileForeignAck)."""
    if not w.cfg.ack_note_reconcile or not c.online or c.last_ack is None or not ack_pkt.ev_id:
        return
    a = c.last_ack
    if a.keep_anchor and not a.timed and a.n == rep.n and a.ev_id and ack_pkt.ev_id != a.ev_id:
        _client_update_anchor(w, c, rep, rep.tx_time_s, True)


def client_on_report(w: World, c: ClientState, rep: ReportPacket, recv_s: int,
                     via_direct_node: bool = False) -> AckPacket | None:
    if not c.online:
        return None
    if (rep.n, rep.j, c.client_id) in w.faults.drop_report_to_client:
        return None

    is_new = rep.n > c.last_n

    # 1. Settle the anchor on the report (live_ack=False), as pwa app.js does first
    _client_update_anchor(w, c, rep, recv_s, False)

    # 2. Command confirmation (0.12.0, PROTOCOL.md 3): any report above the one the command was queued after that
    # shows its (cmd_seq, cmd_fp); CMD_ACK is not needed. Superseded: the newest report shows the same or a newer
    # cmd_seq with another pair.
    if c.pending is not None and not c.pending.confirmed and c.pending.superseded_by_n is None:
        from libretag.lt2 import command_decision
        p = c.pending
        d = command_decision(p.spec.seq, p.spec.fp, p.queued_at_n, rep.n, rep.cmd_seq, rep.cmd_fp, is_new)
        if d == "confirmed":
            p.confirmed = True
            p.confirmed_by_n = rep.n
            p.confirmed_at_s = recv_s
            w.log(c.client_id, "cmd_confirmed", f"id={p.spec.cmd_id} seq={p.spec.seq} fp={p.spec.fp:02x} by_n={rep.n}")
        elif d == "superseded":
            p.superseded_by_n = rep.n
            w.log(c.client_id, "cmd_superseded", f"id={p.spec.cmd_id} seq={p.spec.seq} by_seq={rep.cmd_seq} n={rep.n}")
    if is_new:
        # the tag's IDLE schedule as the report states it (bytes 35-36)
        c.interval_s = rep.sched_interval_s
        c.report_every = rep.sched_report_every

    # 3. Live ACK (age < 40 s); the PWA never ACKs copy 11
    age_s = w.now_s - rep.tx_time_s
    wants_live_ack = is_new and age_s < 40 and not (c.kind == "pwa" and rep.j == CopyKind.ROUTED)
    ack_pkt: AckPacket | None = None
    ack_sent_to_air = False
    ack_ev_id = ""
    keep_anchor = False
    if wants_live_ack:
        routed_offered = rep.j.is_flood and not rep.moved
        more = c.pending is not None and not c.pending.confirmed
        keep_anchor = _client_should_keep_anchor(w, c, rep)
        ack_ev_id = w.new_ev_id("ack")
        if via_direct_node and c.own_node_bridge and rep.j != CopyKind.ROUTED:
            b = w.bridges[c.own_node_bridge]
            if b.online:
                ack_pkt = AckPacket(rep.n, 0, False, c.hold, more, (), f"pa:{rep.n}:0:near",
                                    b.bridge_id, w.now_s, keep_anchor=keep_anchor, ev_id=ack_ev_id)
                b.tx_acks += 1
                w.mesh_direct_total += 1
                ack_sent_to_air = True
        else:
            ev = MailboxEvent(
                ev_id=ack_ev_id,
                author_pk=tag_pk(rep.n),
                ys=(rep.x,),
                is_ack=True,
                is_anchor=False,
                route="direct" if (routed_offered or rep.j == CopyKind.ROUTED) else "near",
                created_at_s=w.now_s,
                expires_at_s=w.now_s + 600,
                ack_n=rep.n,
                ack_hold=c.hold,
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
                    ack_pkt = AckPacket(rep.n, 0, False, c.hold, more, (), f"pa:{rep.n}:0:near",
                                        b.bridge_id, w.now_s, keep_anchor=keep_anchor, ev_id=ack_ev_id)
                    pr.used_at_s = w.now_s
                    b.tx_acks += 1
                    w.mesh_direct_total += 1
                    ack_sent_to_air = True
                    break
                elif how == "path":
                    ack_pkt = AckPacket(rep.n, 0, True, c.hold, more, pr.path, f"pa:{rep.n}:0:routed",
                                        b.bridge_id, w.now_s, keep_anchor=keep_anchor, ev_id=ack_ev_id)
                    pr.used_at_s = w.now_s
                    b.tx_acks += 1
                    w.mesh_routed_total += 1
                    ack_sent_to_air = True
                    break

    # 4. A re-anchoring live ACK makes n the single candidate; so does MUST_FLOOD (the tag moves to n by the
    #    ACK or by its flood), when the config passes it. KEEP_ANCHOR refreshes A's vias instead.
    reanchor_ack = wants_live_ack and not keep_anchor
    must_cand = w.cfg.must_flood_candidate and rep.must_flood and not rep.j.is_flood and is_new
    if reanchor_ack or must_cand:
        _client_update_anchor(w, c, rep, recv_s, True)
    elif wants_live_ack and keep_anchor and c.a is not None:
        next_vias = tuple(dict.fromkeys((*c.a.vias, rep.x)))[-5:] if c.a.signing_n == rep.n else (rep.x,)
        c.a = replace(c.a, vias=next_vias, via_n=rep.n)

    if is_new:
        c.last_report = rep
        c.last_report_at_s = recv_s
        c.last_report_via_direct_node = via_direct_node
        if wants_live_ack:
            c.last_ack = ClientAckRec(
                n=rep.n,
                at_s=w.now_s,
                hold=c.hold,
                timed=False,
                routed=(ack_pkt.routed if ack_pkt else False),
                note_received=ack_sent_to_air and not w.faults.drop_ephemeral_claims,
                keep_anchor=keep_anchor,
                ev_id=ack_ev_id,
            )

    return ack_pkt


def client_is_silent(w: World, c: ClientState) -> bool:
    """Strictly epistemic mirror of Status.silentAt + QuietPlan.silentDeadline (NO reading w.tag!)."""
    rep = c.last_report
    if rep is None or c.last_report_at_s is None:
        return False
    if w.cfg.ble_owner_suppresses_silent and c.ble_sees_tag:
        return False
    next_s = c.last_report_at_s + (rep.next_in_s if rep.next_in_s > 0 else c.period_s)
    allowed_missed = 0 if (rep.quiet or rep.mode != TagMode.IDLE) else 1
    base = next_s + allowed_missed * c.period_s + 1800  # 30 min SILENT_MARGIN
    # QuietPlan.silentDeadline
    if rep.mode == TagMode.IDLE:
        acked = c.last_ack is not None and c.last_ack.n == rep.n and not c.last_ack.timed
        is_near = rep.j == CopyKind.HELLO or acked
        if is_near and c.last_ack is not None:
            hs = c.hold_s(c.last_ack.hold)
            if hs is not None:
                base = max(base, c.last_ack.at_s + hs + c.period_s + 1800)
        elif rep.j == CopyKind.ROUTED:
            base += c.interval_s
    return w.now_s > base


# ------------------------------------------------------------------ Tag execution & mesh delivery

def _tag_execute_command(w: World, pkt: CommandPacket) -> bool:
    """main_tracker.cpp take_command: the order rule (lt_cmd_order, 0.12.0; old_firmware: one pair), then apply."""
    from libretag.lt2 import CMD_REPEAT, CMD_STALE, Command, Mode, Op, cmd_order, cmd_order_old_firmware
    t = w.tag
    order = (cmd_order_old_firmware if t.old_firmware else cmd_order)(t.last_cmd_seq, t.last_cmd_fp, pkt.seq, pkt.fp)
    if order == CMD_REPEAT:
        t.cmd_ack_left = 3  # already done (a second copy): acknowledge again, do not repeat
        w.log("tag", "cmd_dup", f"id={pkt.cmd_id} seq={pkt.seq} fp={pkt.fp:02x}")
        return False
    if order == CMD_STALE:
        w.log("tag", "cmd_stale", f"id={pkt.cmd_id} seq={pkt.seq} last={t.last_cmd_seq}")
        return False
    cmd = Command.decode(pkt.pt)
    if cmd.op == Op.SET_MODE:
        m = Mode(cmd.args[0])
        if m == Mode.TRACK:
            t.mode, t.mode_until_s = TagMode.TRACK, w.now_s + 3600
        elif m == Mode.LOST:
            t.mode, t.mode_until_s = TagMode.LOST, w.now_s + 24 * 3600
        else:
            t.mode, t.mode_until_s = TagMode.IDLE, 0
    elif cmd.op == Op.SET_IDLE:
        # LT_OP_SET_IDLE updates cfg only; the anchor grid keeps its own interval/report_every until it moves
        iv_min = int.from_bytes(cmd.args[0:2], "little")
        every = cmd.args[5]
        if iv_min:
            t.interval_s = iv_min * 60
        if every:
            t.report_every = every
    t.last_cmd_seq = pkt.seq
    t.last_cmd_fp = pkt.fp
    t.cmd_ack_left = 3
    t.executed_cmds.append((pkt.cmd_id, pkt.seq, w.now_s, pkt.pt))
    w.log("tag", "cmd_exec", f"id={pkt.cmd_id} kind={pkt.kind} seq={pkt.seq} fp={pkt.fp:02x} via={pkt.sender_bridge} k={pkt.slot_k}")
    return True


def _tag_on_ack(w: World, ack: AckPacket, t_first_s: int) -> bool:
    t = w.tag
    if ack.k == 0 and ack.n in w.faults.drop_ack_for_n:
        w.log("rf", "drop_ack", f"n={ack.n} k=0")
        return False
    if ack.k > 0 and ack.n in w.faults.drop_timed_ack_for_n:
        w.log("rf", "drop_timed_ack", f"n={ack.n} k={ack.k}")
        return False
    # PROTOCOL.md 3.3: ignore any second ACK of equal or lower rank in the same window
    if ack.k == 0 and (t.acked_near_this_window or (t.acked_routed_this_window and ack.routed)):
        return False
    if ack.routed:
        t.link = LinkMode.ROUTED
        t.path = ack.path
        if ack.k == 0:
            t.acked_routed_this_window = True
    else:
        t.link = LinkMode.NEAR
        t.path = ()
        t.hold = ack.hold
        t.last_ack_s = w.now_s
        if ack.k == 0:
            t.acked_near_this_window = True
    t.pending_moved = False
    t.ladder_level = 0
    # main_tracker.cpp: KEEP_ANCHOR keeps the anchor only when it is valid, IDLE, and its grid matches cfg
    grid_changed = t.anchor is None or t.sched_mismatch()
    if ack.k == 0 and (not ack.keep_anchor or grid_changed or t.mode != TagMode.IDLE):
        # F14 (firmware 0.12.0, lt_sched_on_window_ack): a move to n keeps the old grid 3 slots, as a flood does
        if t.anchor is not None and t.anchor.n != ack.n:
            t.prev, t.prev_slots_left = t.anchor, 3
        if t.anchor is None or t.anchor.n != ack.n or grid_changed:
            t.anchor = Grid(ack.n, t_first_s, early_s=0, interval_s=t.interval_s, report_every=t.report_every)
    w.log("tag", "rx_ack", f"n={ack.n} k={ack.k} routed={ack.routed} keep={ack.keep_anchor} link={t.link.value} "
          f"anchor={t.anchor.n if t.anchor else None}")
    return True


def _deliver_report_on_rf(w: World, rep: ReportPacket) -> tuple[list[AckPacket], list[CommandPacket]]:
    """Propagate a report packet over MeshCore RF to bridges, relays, and clients; return ALL live ACKs & untimed cmds."""
    if (rep.n, rep.j) in w.faults.drop_report_copies:
        w.log("rf", "drop_report", f"n={rep.n} j={rep.j.name}")
        return [], []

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
        # Store PathRecord (bounded by lock_cap! 0.10.8 Heltec protects locked owner vias from unlocked eviction)
        if rep.x not in b.locks and len(b.locks) >= b.profile.lock_cap:
            if w.cfg.heltec_priority_eviction:
                unlocked_xs = [(k, v) for k, v in b.locks.items() if not v.locked_pks]
                pool = unlocked_xs if unlocked_xs else list(b.locks.items())
                oldest_x = min(pool, key=lambda kv: max(kv[1].heard_at_s, kv[1].used_at_s))[0]
            else:
                oldest_x = min(b.locks.items(), key=lambda kv: kv[1].heard_at_s)[0]
            del b.locks[oldest_x]
            b.evictions += 1
        pr = PathRecord(rep.x, heard_direct, path, hops, scope, w.now_s, used_at_s=w.now_s)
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

    # Broadcast bridge "ack sent" notes (kind 24244) to clients for two-client reconciliation (Audit 2.1 B)
    if acks and not w.faults.drop_ephemeral_claims:
        for ack in acks:
            for c in w.clients.values():
                _client_on_ack_note(w, c, rep, ack)

    return acks, cmds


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


def _make_report(w: World, n: int, j: CopyKind, *, must_flood: bool, next_in_s: int,
                 has_fix: bool, moved: bool, cmd_ack: bool) -> ReportPacket:
    """report_lt3_fields: the schedule and link state right before report n goes on air."""
    t = w.tag
    return ReportPacket(
        n=n, j=j, x=tag_x(n, j),
        anchor_delta=t.anchor_delta_for(n),
        sched_mismatch=t.sched_mismatch(),
        must_flood=must_flood,
        boot=t.boot_pending,
        link=t.link,
        prev_active=t.prev is not None and t.prev_slots_left > 0,
        sched_interval_s=t.interval_s,
        sched_report_every=t.report_every,
        mode=t.mode,
        quiet=(t.quiet_reason != QuietReason.NONE), quiet_reason=t.quiet_reason,
        has_fix=has_fix, moved=moved, cmd_ack=cmd_ack,
        cmd_seq=t.last_cmd_seq, cmd_fp=t.last_cmd_fp,
        next_in_s=next_in_s, scope=("sk-ba" if j.is_flood else None),
        path=(t.path if j == CopyKind.ROUTED else ()), tx_time_s=w.now_s, author_pk=tag_pk(n),
    )


def _tag_count_tx(w: World, j: CopyKind, idle_fallback: bool) -> None:
    t = w.tag
    if j.is_flood:
        t.total_floods += 1
        w.mesh_floods_total += 1
        t.last_flood_s = w.now_s
        t.all_flood_times.append(w.now_s)
        if idle_fallback:
            t.idle_flood_times.append(w.now_s)
    elif j == CopyKind.ROUTED:
        t.total_routed_tx += 1
        w.mesh_routed_total += 1
    else:
        t.total_direct_tx += 1
        w.mesh_direct_total += 1


def _tag_flood_moves_anchor(w: World, n: int, t_flood_s: int, early_s: int) -> None:
    """TagSchedule.on_flood_sent: the anchor moves to n (copy 1/10 of the same n do not move it again)."""
    t = w.tag
    if t.anchor is not None and t.anchor.n == n:
        return
    if t.anchor is not None:
        t.prev, t.prev_slots_left = t.anchor, 3
    t.anchor = Grid(n, t_flood_s, early_s=early_s, interval_s=t.interval_s, report_every=t.report_every)


def _tag_transmit(w: World, rep: ReportPacket, *, idle_fallback: bool) -> tuple[ReportPacket, bool]:
    """Send the first copy, take ACKs and commands in its window, and when MUST_FLOOD and no ACK came, the
    flood copy 0 12 s later. Returns (last copy sent, a command was executed)."""
    t = w.tag
    t_first = w.now_s
    t.acked_near_this_window = False
    t.acked_routed_this_window = False
    _tag_count_tx(w, rep.j, idle_fallback)
    if rep.j.is_flood:
        _tag_flood_moves_anchor(w, rep.n, w.now_s, 0)
    t.boot_pending = False
    w.log("tag", f"tx_{rep.j.name}", f"n={rep.n} delta={rep.anchor_delta} mismatch={rep.sched_mismatch} "
          f"must={rep.must_flood} cmd_ack={rep.cmd_ack} quiet={t.quiet_reason.value} link={t.link.value}")
    acks, cmds = _deliver_report_on_rf(w, rep)
    got_ack = False
    for ack in acks:
        if _tag_on_ack(w, ack, t_first):
            got_ack = True
    executed_any = False
    for cpkt in cmds:
        if _deliver_cmd_to_tag(w, cpkt):
            executed_any = True

    if rep.must_flood and not got_ack:
        w.now_s += 12
        if t.link == LinkMode.ROUTED:
            t.link = LinkMode.FAR
            t.path = ()
        f_rep = replace(rep, j=CopyKind.FLOOD_HOME, x=tag_x(rep.n, CopyKind.FLOOD_HOME),
                        scope="sk-ba", path=(), tx_time_s=w.now_s)
        _tag_count_tx(w, CopyKind.FLOOD_HOME, idle_fallback)
        _tag_flood_moves_anchor(w, rep.n, w.now_s, 12)
        w.log("tag", "tx_FLOOD_FALLBACK", f"n={rep.n} early=12 prev={t.prev.n if t.prev else None}")
        f_acks, f_cmds = _deliver_report_on_rf(w, f_rep)
        for f_ack in f_acks:
            _tag_on_ack(w, f_ack, t_first)
        for cpkt in f_cmds:
            if _deliver_cmd_to_tag(w, cpkt):
                executed_any = True
        rep = f_rep
    elif got_ack and rep.cmd_ack and not executed_any:
        t.cmd_ack_left = 0  # R4: a report with CMD_ACK was ACKed
    return rep, executed_any


def _send_cmd_answer(w: World) -> None:
    """PROTOCOL.md 3.5: the answer report n + 1 with CMD_ACK within 2 s, by the link state; a report that has
    to arrive (MUST_FLOOD on its cheap copy). Command answers are outside the IDLE flood budget."""
    t = w.tag
    t.n += 1
    n = t.n
    j = CopyKind.HELLO if t.link == LinkMode.NEAR else (CopyKind.ROUTED if t.link == LinkMode.ROUTED and t.path
                                                        else CopyKind.FLOOD_HOME)
    rep = _make_report(w, n, j, must_flood=not j.is_flood, next_in_s=t.period_s,
                       has_fix=False, moved=False, cmd_ack=True)
    if t.cmd_ack_left > 0:
        t.cmd_ack_left -= 1
    _, executed = _tag_transmit(w, rep, idle_fallback=False)
    if executed:
        w.now_s += 2
        _send_cmd_answer(w)


def tag_reboot(w: World) -> None:
    """A reboot clears the schedule (TagSchedule.on_reboot); the next report carries BOOT."""
    t = w.tag
    t.anchor, t.prev, t.prev_slots_left = None, None, 0
    t.boot_pending = True
    t.idle_flood_times = []
    w.log("tag", "reboot", "anchor cleared")


def tag_console_set_schedule(w: World, interval_s: int | None = None, report_every: int | None = None) -> None:
    """An unannounced USB console edit: cfg changes, the anchor grid keeps its own schedule (SCHED_MISMATCH)."""
    t = w.tag
    if interval_s is not None:
        t.interval_s = interval_s
    if report_every is not None:
        t.report_every = report_every
    w.log("tag", "console_sched", f"interval_s={t.interval_s} report_every={t.report_every}")


def tag_wakeup(w: World, *, moved: bool | None = None, has_fix: bool | None = None,
               in_zone: bool | None = None, owner_near: bool | None = None,
               is_event: bool = False) -> ReportPacket | None:
    """Simulate one reporting wake-up of the tag (lt_wake_decide + lt_link_decide + listen window)."""
    t = w.tag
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
    if t.mode == TagMode.IDLE and not is_event and not t.boot_pending:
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
            w.log("tag", "quiet_owner_silent", f"n={t.n}")
            return None
        t.last_quiet_report_s = w.now_s
    else:
        t.quiet_reason = new_quiet

    t.n += 1
    n = t.n

    # lt_link_decide
    if t.link == LinkMode.ROUTED and t.moved and t.has_fix:
        t.link = LinkMode.FAR
        t.path = ()

    event = is_event or t.boot_pending
    hs = t.hold_s()
    hold_out = t.link == LinkMode.NEAR and (hs is None or w.now_s - t.last_ack_s >= hs)
    hb_due = t.link != LinkMode.NEAR and (w.now_s - t.last_flood_s >= 24 * 3600)
    must = event or t.mode != TagMode.IDLE or hold_out or (t.link == LinkMode.FAR and t.moved) or hb_due or (
        t.link == LinkMode.NEAR and t.moved and t.ack_patience >= 2
    )
    idle_fallback = t.mode == TagMode.IDLE and not event
    flood_allowed = must and (not idle_fallback or t.idle_budget_left(w.now_s) > 0)

    if t.link == LinkMode.NEAR:
        first_j = CopyKind.HELLO
    elif t.link == LinkMode.ROUTED and must and t.path:
        first_j = CopyKind.ROUTED
    elif t.link == LinkMode.FAR and flood_allowed:
        first_j = CopyKind.FLOOD_HOME
    else:
        first_j = CopyKind.HELLO

    # next_in (main_tracker.cpp): the next hello; only quiet-because-of-the-owner states its 8 h heartbeat.
    # A zone or parked tag still sends its hello at every reporting wake-up (PROTOCOL.md 2.1, 0.10.0).
    next_in = 8 * 3600 if t.quiet_reason == QuietReason.OWNER else t.period_s
    rep = _make_report(w, n, first_j, must_flood=(not first_j.is_flood and must and flood_allowed),
                       next_in_s=next_in, has_fix=t.has_fix, moved=t.moved, cmd_ack=(t.cmd_ack_left > 0))
    if t.cmd_ack_left > 0:
        t.cmd_ack_left -= 1

    rep, executed_any = _tag_transmit(w, rep, idle_fallback=idle_fallback)

    if executed_any:
        w.now_s += 2
        _send_cmd_answer(w)

    # Fire any bridge fallbacks that became due (12 s after command TX)
    tick_fallbacks(w, w.now_s + 13)
    return rep


def tag_check_slot(w: World, slot_k: int) -> bool:
    """Simulate a listening slot k on the tag's active grids (and bridges firing due timed entries)."""
    t = w.tag
    if t.anchor is None:
        return False

    # The next slot k >= slot_k of the anchor grid that is still ahead (a KEEP_ANCHOR grid keeps counting
    # its slots across reports), then advance the clock to t_k + 1 s
    while t.anchor.slot_time_s(slot_k, t.anchor.interval_s) + 1 < w.now_s:
        slot_k += 1
    tk_send = t.anchor.slot_time_s(slot_k, t.anchor.interval_s) + 1  # the grid runs its own schedule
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
                    lo, hi = g.window_s(ev.slot_k, g.interval_s, t.check_s)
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
                if cpkt is not None:
                    if pr is not None:
                        pr.used_at_s = w.now_s
                    if in_window and _deliver_cmd_to_tag(w, cpkt):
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
