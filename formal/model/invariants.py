"""Formal protocol invariants for LibreTag LT3 / Quiet Mesh.

Each check inspects the ground-truth World state (Tag + Bridges + Clients) and returns
a list of structured InvariantViolation objects with exact epistemic diagnostics.
"""

from __future__ import annotations

from dataclasses import dataclass

from .engine import client_is_silent
from .state import QuietReason, TagMode, World


@dataclass(frozen=True)
class InvariantViolation:
    invariant: str
    t_s: int
    summary: str
    detail: str


def check_invariants(w: World, *, require_zero_floods: bool = False) -> list[InvariantViolation]:
    out: list[InvariantViolation] = []
    t = w.tag

    # 1. INV_FLOOD_BUDGET: IDLE fallback floods <= 8 in rolling 24 h; total floods <= 200 in 24 h
    idle_24h = [ts for ts in t.idle_flood_times if w.now_s - ts < 86400]
    if len(idle_24h) > 8:
        out.append(InvariantViolation(
            "INV_FLOOD_BUDGET", w.now_s,
            f"Tag exceeded IDLE flood budget ({len(idle_24h)} > 8 in 24 h)",
            f"times={idle_24h}",
        ))
    all_24h = [ts for ts in t.all_flood_times if w.now_s - ts < 86400]
    if len(all_24h) > 200:
        out.append(InvariantViolation(
            "INV_FLOOD_BUDGET", w.now_s,
            f"Tag exceeded 24 h hard flood cap ({len(all_24h)} > 200)",
            f"count={len(all_24h)}",
        ))

    if require_zero_floods and w.mesh_floods_total > 0:
        out.append(InvariantViolation(
            "INV_STEADY_ZERO_FLOOD", w.now_s,
            f"Steady-state scenario caused {w.mesh_floods_total} MeshCore flood(s) (expected 0)",
            f"tag_floods={t.total_floods} bridge_fallbacks={sum(b.tx_fallback_floods for b in w.bridges.values())}",
        ))

    # 2. INV_EPISTEMIC_SCHEDULE:
    # Whenever a client claims exact schedule knowledge (shows_exact_schedule != None), the displayed
    # grid (n, t0_s, interval_s, report_every) MUST match one of the tag's ACTUALLY ACTIVE listening
    # grids (anchor or prev with slots > 0). t0 may lie up to early_s before the tag's t0 (a grid set by a
    # flood 12 s after its hello opens 12 s early, PROTOCOL.md 2.6) and 2 s either side (guard).
    active_grids = t.active_grids()
    for c in w.clients.values():
        shown = c.shows_exact_schedule(w.now_s, w.cfg.claim_expiry)
        if shown is not None:
            matched = any(
                ag.n == shown.n
                and ag.t0_s - ag.early_s - 2 <= shown.t0_s <= ag.t0_s + 2
                and ag.interval_s == shown.interval_s
                and ag.report_every == shown.report_every
                for ag in active_grids
            )
            if not matched:
                out.append(InvariantViolation(
                    "INV_EPISTEMIC_SCHEDULE", w.now_s,
                    f"{c.client_id} claims exact schedule on mismatched/dead grid "
                    f"(n={shown.n}, t0={shown.t0_s}, iv={shown.interval_s}s, re={shown.report_every}) "
                    f"vs tag active {[(ag.n, ag.t0_s, ag.interval_s, ag.report_every) for ag in active_grids]}",
                    f"client.a={c.a} cands={c.cands} known={c.known} "
                    f"tag.anchor={t.anchor} prev={t.prev}({t.prev_slots_left})",
                ))

    # 3. INV_EPISTEMIC_CONFIRM:
    # Whenever a client marks a command as confirmed, the tag MUST have executed that command: the same
    # cmd_id, or a command with byte-identical plaintext (which the tag cannot and need not tell apart).
    exec_ids = {cid for cid, _, _, _ in t.executed_cmds}
    exec_pts = {pt for _, _, _, pt in t.executed_cmds}
    for c in w.clients.values():
        if c.pending is not None and c.pending.confirmed:
            if c.pending.spec.cmd_id not in exec_ids and c.pending.spec.pt not in exec_pts:
                out.append(InvariantViolation(
                    "INV_EPISTEMIC_CONFIRM", w.now_s,
                    f"{c.client_id} FALSELY confirmed {c.pending.spec.cmd_id} (seq={c.pending.spec.seq}) — tag never executed it!",
                    f"tag_executed={t.executed_cmds} confirmed_by_n={c.pending.confirmed_by_n}",
                ))

    # 4. INV_EPISTEMIC_SILENCE:
    # If the tag is legitimately QUIET_OWNER (sitting right next to the owner's phone!) and the owner's
    # app has BLE sight of the tag, the app MUST NOT raise a false SILENT alarm!
    for c in w.clients.values():
        if t.mode == TagMode.IDLE and t.quiet_reason == QuietReason.OWNER and c.ble_sees_tag:
            if client_is_silent(w, c):
                out.append(InvariantViolation(
                    "INV_EPISTEMIC_SILENCE", w.now_s,
                    f"{c.client_id} raised FALSE SILENT alert while tag is QUIET_OWNER next to owner's phone!",
                    f"last_report_n={c.last_report.n if c.last_report else None} quiet={c.last_report.quiet if c.last_report else None}",
                ))

    return out
