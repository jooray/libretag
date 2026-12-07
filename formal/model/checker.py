"""Adversarial fault-injection runner, bounded BFS explorer, and protocol comparator.

Run with:
    uv run --project host python -m formal.model.checker
    uv run --project host python -m formal.model.checker --export-vectors formal/vectors/adversarial-traces.json
"""

from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from .engine import (
    bridge_ingest_mailbox,
    bridge_on_done_claim,
    publish_anchors,
    queue_command,
    tag_check_slot,
    tag_wakeup,
    tag_x,
)
from .invariants import InvariantViolation, check_invariants
from .state import (
    BridgeProfile,
    BridgeState,
    ClientState,
    CommandSpec,
    CopyKind,
    FaultInjector,
    Grid,
    LinkMode,
    MailboxEvent,
    PendingClientCmd,
    ProtoConfig,
    QuietReason,
    RadioTopology,
    ReportPacket,
    TagMode,
    TagState,
    World,
)


@dataclass
class ScenarioResult:
    name: str
    description: str
    violations: list[InvariantViolation]
    cmd_delivered: bool | None
    mesh_floods: int
    mesh_direct: int
    mesh_routed: int
    heltec_evictions: int


def _base_world(cfg: ProtoConfig, *, include_heltec: bool = True, include_own_node: bool = False,
                two_clients: bool = False, pwa: bool = False) -> World:
    bridges: dict[str, BridgeState] = {}
    if include_heltec:
        bridges["heltec"] = BridgeState("heltec", "pk_br_heltec", BridgeProfile.heltec())
    bridges["py"] = BridgeState("py", "pk_br_py", BridgeProfile.python())
    if include_own_node:
        bridges["own"] = BridgeState("own", "pk_br_own", BridgeProfile.own_node())

    clients: dict[str, ClientState] = {
        "app1": ClientState("app1", kind=("pwa" if pwa else "android"),
                            own_node_bridge=("own" if include_own_node else None)),
    }
    if two_clients:
        clients["app2"] = ClientState("app2", kind="android")

    w = World(
        cfg=cfg,
        tag=TagState(n=10, link=LinkMode.NEAR, hold=4, interval_s=1800, report_every=3),
        bridges=bridges,
        clients=clients,
        topology=RadioTopology(
            direct_bridges=set(bridges.keys()),
            routed_bridges={},
            flood_bridges={},
        ),
    )
    # Initial anchor at n=10 established and known by everyone
    w.tag.anchor = Grid(10, w.now_s)
    w.tag.last_ack_s = w.now_s
    w.tag.last_flood_s = w.now_s
    init_rep = ReportPacket(
        n=10, j=CopyKind.HELLO, x=tag_x(10, CopyKind.HELLO), sync=False, anchor_delta=0,
        mode=TagMode.IDLE, quiet=False, quiet_reason=QuietReason.NONE, has_fix=True, moved=False,
        cmd_ack=False, cmd_seq_low4=0, cmd_seq_full=0, next_in_s=w.tag.period_s,
        scope=None, path=(), tx_time_s=w.now_s, author_pk="pk_10",
    )
    for c in w.clients.values():
        c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),))
        c.last_n = 10
        c.last_report = init_rep
        c.last_report_at_s = w.now_s
        c.seen[10] = (w.now_s, (tag_x(10, CopyKind.HELLO),))
        c.known = True
    publish_anchors(w, "app1", list(range(10, 35)))
    return w


# ------------------------------------------------------------------ 13 targeted adversarial scenarios

def s01_steady_near_zero_flood(cfg: ProtoConfig) -> ScenarioResult:
    w = _base_world(cfg)
    violations: list[InvariantViolation] = []
    exact_known = 0
    for _ in range(8):
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, in_zone=True)
        if w.clients["app1"].shows_exact_schedule(cfg) is not None:
            exact_known += 1
        violations.extend(check_invariants(w, require_zero_floods=True))
    return ScenarioResult("S01_steady_near_zero_flood",
                          f"Steady NEAR 12h: 0 floods, exact_schedule_known={exact_known}/8",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s02_routed_heltec_cancels_fallback(cfg: ProtoConfig) -> ScenarioResult:
    w = _base_world(cfg, include_heltec=True)
    del w.bridges["py"]
    w.tag.link = LinkMode.ROUTED
    w.tag.path = ("R1",)
    w.topology = RadioTopology(direct_bridges=set(), routed_bridges={"heltec": ("R1",)}, flood_bridges={})
    # Establish via lock for n=11 via flood
    w.tag.link = LinkMode.FAR
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True, is_event=True)  # n=11 flood -> routed ACK -> tag becomes ROUTED
    floods_before_cmd = w.mesh_floods_total
    spec = queue_command(w, "app1", "BEEP")
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if w.bridges["heltec"].tx_fallback_floods > 0:
        violations.append(InvariantViolation(
            "INV_NO_WASTED_FALLBACK", w.now_s,
            "Heltec fired fallback flood even though tag answered routed command",
            f"fallbacks={w.bridges['heltec'].tx_fallback_floods}",
        ))
    return ScenarioResult("S02_routed_heltec_cancels_fallback", "Heltec routed cmd answered -> 0 fallback floods (P2.8)",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total - floods_before_cmd, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s03_happy_path_live_ack_cand_desync(cfg: ProtoConfig) -> ScenarioResult:
    """Normal happy path: hello n=11 gets live ACK -> Tag moves to 11 & drops 10; App keeps a=10, cands=[11], known=True."""
    w = _base_world(cfg)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 hello + live ACK succeeds!
    violations = check_invariants(w)
    return ScenarioResult("S03_happy_path_live_ack_cand_desync",
                          "Happy-path live ACK moves tag to n=11 & drops 10; UI must not claim exact schedule on dead grid 10",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s04_missed_flood_plus_gap2_desync(cfg: ProtoConfig) -> ScenarioResult:
    """Tag floods n=11 (app misses copy 0!), n=12 (SYNC=True) is dropped, n=13 (SYNC=False, n=m+2) arrives.
    After 3 old slots Tag expires prev grid 10; current App still claims known=True on dead grid 10!"""
    w = _base_world(cfg)
    w.tag.hold = 0  # forces flood fallback if hello not ACKed
    w.faults.drop_ack_for_n.add(11)
    w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))  # app misses flood copy 0 of 11!
    w.faults.drop_report_copies.add((12, CopyKind.HELLO))                  # app misses 12 (which had SYNC=True)!
    w.faults.drop_report_copies.add((12, CopyKind.FLOOD_HOME))

    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11: hello seen, ACK dropped, flood 11 sent (app misses flood!)
    # 3 check slots pass -> tag expires prev grid 10!
    for k in (1, 2, 3):
        tag_check_slot(w, k)
    w.now_s += w.tag.period_s
    w.tag.hold = 4
    w.tag.link = LinkMode.NEAR
    w.tag.last_ack_s = w.now_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=12 dropped!
    w.now_s += w.tag.period_s
    w.faults.drop_ack_for_n.add(13)
    tag_wakeup(w, moved=False, has_fix=True)  # n=13 arrives at app1 with SYNC=False, n = m + 2!
    violations = check_invariants(w)
    return ScenarioResult("S04_missed_flood_plus_gap2_desync",
                          "Missed flood on n=11 + dropped n=12 (SYNC) -> n=13 arrives with SYNC=False, n=m+2",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s05_standing_still_gap3_second_client(cfg: ProtoConfig) -> ScenarioResult:
    """Two control clients: app2 ACKs n=11 (moves Tag anchor to 11 & drops 10), app1 is offline for 11 & 12,
    comes back for n=13 (n=m+3, still=True, due_in_gap=False). Current App1 keeps known=True on dead grid 10!"""
    w = _base_world(cfg, two_clients=True)
    w.clients["app1"].online = False
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 ACKed by app2 -> tag anchor=11, prev=None!
    w.now_s += w.tag.period_s
    w.faults.drop_ack_for_n.add(12)
    tag_wakeup(w, moved=False, has_fix=True)  # n=12
    w.clients["app1"].online = True
    w.faults.drop_ack_for_n.add(13)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=13 seen by app1: n = m+3, sync=False, still=True!
    violations = check_invariants(w)
    return ScenarioResult("S05_standing_still_gap3_second_client",
                          "Client2 moves anchor via ACK while Client1 misses 2 reports; Client1 sees still=True at m+3",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s06_owner_nearby_dropped_quiet_report(cfg: ProtoConfig) -> ScenarioResult:
    """Tag is next to owner's phone (owner_near=True, ble_sees_tag=True). Tag sends its 1st QUIET_OWNER report,
    which is dropped on RF. Tag goes silent for 8 h. App checks silence after 4 h -> must not false-alarm!"""
    w = _base_world(cfg)
    w.tag.hold = 0  # guarded or short hold so base silence deadline triggers before 8h
    w.clients["app1"].ble_sees_tag = True
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True, owner_near=False)  # n=11 normal report (received by app1)
    # Now tag enters QUIET_OWNER, its announcement report n=12 is DROPPED!
    w.faults.drop_report_copies.add((12, CopyKind.HELLO))
    w.faults.drop_report_copies.add((12, CopyKind.FLOOD_HOME))
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True, owner_near=True)   # n=12 QUIET_OWNER dropped
    # Next 3 wakeups: tag is silent because QUIET_OWNER (< 8 h heartbeat)
    for _ in range(3):
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, owner_near=True)
    violations = check_invariants(w)
    return ScenarioResult("S06_owner_nearby_dropped_quiet_report",
                          "Tag goes QUIET_OWNER next to owner's phone, initial quiet report dropped -> check false SILENT",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s07_two_clients_4bit_cmd_seq_collision(cfg: ProtoConfig) -> ScenarioResult:
    """Two control-share clients independently pick seq=0x15 and seq=0x25 (same low 4 bits = 5).
    Tag executes app1's 0x15 and replies CMD_ACK; app2 must NOT falsely confirm its unexecuted 0x25!"""
    w = _base_world(cfg, two_clients=True)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 so both clients know last_n=11
    c1 = queue_command(w, "app1", "BEEP", seq=0x15, cmd_id="beep_app1")
    # app2 queues a DIFFERENT command (seq=0x25, same low 4 bits 5!) — only app1's is delivered on slot 1
    w.clients["app2"].pending = PendingClientCmd(
        spec=CommandSpec("beep_app2", "app2", 0x25, "BEEP", "2222222222222222", w.now_s, w.now_s + 3600),
        queued_at_n=w.clients["app2"].last_n,
    )
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    return ScenarioResult("S07_two_clients_4bit_cmd_seq_collision",
                          "2 control clients choose 0x15 vs 0x25 (same low nibble 5) -> check false confirmation (P1.6)",
                          violations, delivered and any(cid == c1.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s08_routine_hello_between_slots_p1_1(cfg: ProtoConfig) -> ScenarioResult:
    """Routine hello n=12 arrives before any command send (route=near mismatch on routed bridge) ->
    group must stay open and timed slot k=1 must still deliver! (P1.1)"""
    w = _base_world(cfg, include_heltec=True)
    w.topology = RadioTopology(direct_bridges=set(), routed_bridges={"heltec": ("R1",), "py": ("R1",)}, flood_bridges={})
    w.tag.link = LinkMode.FAR
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True, is_event=True)  # n=11 flood -> locks via on bridges
    spec = queue_command(w, "app1", "BEEP", route_pref="near")  # untimed is near-only (won't fire over R1)
    # Routine hello n=12 heard directly by bridges won't trigger untimed; simulate routed report n=12 with no send
    w.now_s += 600
    w.faults.drop_ack_for_n.add(12)
    tag_wakeup(w, moved=False, has_fix=True)  # n=12 routine hello (no send of group!)
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if not delivered:
        violations.append(InvariantViolation(
            "INV_COMMAND_LIVENESS", w.now_s,
            "Command missed slot because routine report prematurely closed group!",
            f"done_groups={ {k: v.done_groups for k, v in w.bridges.items()} }",
        ))
    return ScenarioResult("S08_routine_hello_between_slots_p1_1",
                          "Routine report without prior send must not close command group (P1.1)",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s09_owner_direct_overheard_p1_4(cfg: ProtoConfig) -> ScenarioResult:
    """Owner's phone (own) transmits blind zero-hop DIRECT at slot k=1 (tag out of phone direct range);
    Heltec & Python bridge (1 hop away from tag) overhear phone's zero-hop -> must NOT cancel routed send! (P1.4)"""
    w = _base_world(cfg, include_heltec=True, include_own_node=True)
    # Tag is 1 hop from heltec & py, NOT in direct range of own! Own's zero-hop IS overheard by heltec & py!
    w.topology = RadioTopology(
        direct_bridges=set(),
        routed_bridges={"heltec": ("R1",), "py": ("R1",)},
        flood_bridges={},
        bridge_overhears_direct={"own": {"heltec", "py"}},
    )
    w.tag.link = LinkMode.FAR
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True, is_event=True)  # n=11 flood -> bridges learn path R1
    # Reorder bridges so 'own' transmits zero-hop FIRST before heltec/py!
    w.bridges = {"own": w.bridges["own"], "heltec": w.bridges["heltec"], "py": w.bridges["py"]}
    spec = queue_command(w, "app1", "BEEP")
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if not delivered:
        violations.append(InvariantViolation(
            "INV_NO_DIRECT_CANCEL", w.now_s,
            "Overhearing owner's zero-hop DIRECT cancelled routed bridge send!",
            f"heltec_onair={w.bridges['heltec'].onair_payloads}",
        ))
    return ScenarioResult("S09_owner_direct_overheard_p1_4",
                          "Owner blind zero-hop overheard by routed bridge must not cancel routed TX (P1.4)",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s10_heltec_tx_fail_retry_p1_2(cfg: ProtoConfig) -> ScenarioResult:
    """Heltec radio fails first TX at slot k=1 -> must NOT mark onair/sent and must succeed on retry 2 s later (P1.2)."""
    w = _base_world(cfg, include_heltec=True)
    del w.bridges["py"]
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 hello -> locks via on heltec
    spec = queue_command(w, "app1", "BEEP")
    w.bridges["heltec"].tx_fail_count = 1
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if not delivered:
        violations.append(InvariantViolation(
            "INV_COMMAND_LIVENESS", w.now_s,
            "Heltec dropped command permanently after 1 radio TX failure (P1.2)!",
            f"sent_ev_ids={w.bridges['heltec'].sent_ev_ids}",
        ))
    return ScenarioResult("S10_heltec_tx_fail_retry_p1_2",
                          "Heltec radio fails 1st TX -> retries in window and delivers once (P1.2)",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s11_forged_done_claim_heltec_p1_3(cfg: ProtoConfig) -> ScenarioResult:
    """Attacker sends forged kind 24244 done claim for group g -> Heltec must reject without local evidence (P1.3)."""
    w = _base_world(cfg, include_heltec=True)
    del w.bridges["py"]
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True)  # n=11
    spec = queue_command(w, "app1", "BEEP")
    # Attacker injects forged done claim right before slot 1
    bridge_on_done_claim(w, w.bridges["heltec"], spec.group, "deadbeef", w.now_s)
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if not delivered:
        violations.append(InvariantViolation(
            "INV_COMMAND_LIVENESS", w.now_s,
            "Forged done claim killed pending command on Heltec (P1.3)!",
            f"done_groups={w.bridges['heltec'].done_groups}",
        ))
    return ScenarioResult("S11_forged_done_claim_heltec_p1_3",
                          "Forged done claim without local report evidence rejected by Heltec (P1.3)",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s12_heltec_memory_pressure_eviction(cfg: ProtoConfig) -> ScenarioResult:
    """Heltec has bounded tables (MB_CAP=16, ANCHOR_CAP=176): 24 spam mailbox entries + 200 spam anchors arrive
    after owner's command -> test whether owner's command survives on Heltec!"""
    w = _base_world(cfg, include_heltec=True)
    del w.bridges["py"]
    w.now_s += 100
    tag_wakeup(w, moved=False, has_fix=True)  # n=11
    spec = queue_command(w, "app1", "BEEP")
    h = w.bridges["heltec"]
    # Inject 200 spam anchors and 24 spam mailbox entries from other keys (strangers on open relays)
    for i in range(200):
        bridge_ingest_mailbox(w, h, MailboxEvent(
            ev_id=f"spam_anc_{i}", author_pk=f"stranger_{i}", ys=(f"aa{i:06x}",),
            is_ack=False, is_anchor=True, route="flood",
            created_at_s=w.now_s, expires_at_s=w.now_s + 50 * 3600,
        ))
    for i in range(24):
        bridge_ingest_mailbox(w, h, MailboxEvent(
            ev_id=f"spam_mb_{i}", author_pk=f"stranger_{i}", ys=(f"bb{i:06x}",),
            is_ack=False, is_anchor=False, route="flood",
            created_at_s=w.now_s, expires_at_s=w.now_s + 12 * 3600,
            cmd=CommandSpec(f"spam_{i}", "stranger", 1, "BEEP", "ffffffffffffffff", w.now_s, w.now_s + 3600),
        ))
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if not delivered:
        violations.append(InvariantViolation(
            "INV_HELTEC_BOUNDED_SAFETY", w.now_s,
            f"Heltec MB_CAP=16 evicted owner's legitimate command under relay spam (evictions={h.evictions})!",
            f"mb_remaining={[m.ev_id for m in h.mailbox[:4]]}",
        ))
    return ScenarioResult("S12_heltec_memory_pressure_eviction",
                          "Heltec bounded RAM (MB_CAP=16, ANCHOR_CAP=176) under relay spam from stranger keys",
                          violations, delivered and any(cid == spec.cmd_id for cid, _, _ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          h.evictions)


def s13_flood_budget_storm_24h(cfg: ProtoConfig) -> ScenarioResult:
    """Adversarial worst case: FAR tag moving every 90 min for 24 h (16 wakeups) with all ACKs dropped.
    Must strictly respect IDLE_FLOOD_BUDGET <= 8 in rolling 24 h!"""
    w = _base_world(cfg)
    w.tag.link = LinkMode.FAR
    w.topology = RadioTopology(direct_bridges=set(), routed_bridges={}, flood_bridges={"py": (3, "sk-ba")})
    for n in range(11, 40):
        w.faults.drop_ack_for_n.add(n)
    violations: list[InvariantViolation] = []
    for _ in range(16):
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=True, has_fix=True)
        violations.extend(check_invariants(w))
    return ScenarioResult("S13_flood_budget_storm_24h",
                          "Moving FAR tag with all ACKs dropped for 24h stays <= 8 IDLE floods",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


SCENARIOS: list[Callable[[ProtoConfig], ScenarioResult]] = [
    s01_steady_near_zero_flood,
    s02_routed_heltec_cancels_fallback,
    s03_happy_path_live_ack_cand_desync,
    s04_missed_flood_plus_gap2_desync,
    s05_standing_still_gap3_second_client,
    s06_owner_nearby_dropped_quiet_report,
    s07_two_clients_4bit_cmd_seq_collision,
    s08_routine_hello_between_slots_p1_1,
    s09_owner_direct_overheard_p1_4,
    s10_heltec_tx_fail_retry_p1_2,
    s11_forged_done_claim_heltec_p1_3,
    s12_heltec_memory_pressure_eviction,
    s13_flood_budget_storm_24h,
]


# ------------------------------------------------------------------ Exhaustive Bounded Fault-Space Explorer

@dataclass
class BfsSummary:
    states_explored: int
    schedule_violations: int
    silence_violations: int
    budget_violations: int
    avg_floods: float
    max_floods: int
    sample_counterexample: str | None


def run_exhaustive_fault_matrix(cfg: ProtoConfig) -> BfsSummary:
    """Exhaustively explore 2^8 = 256 adversarial fault combinations over 3 wake-ups + 3 check slots:
    each bit controls dropping (hello, flood, ack) on wake-ups 1..2, dropping report 2, owner_near, moved.
    """
    sched_v = sil_v = bud_v = 0
    total_floods = max_floods = 0
    sample: str | None = None
    count = 0

    for drop_ack1, miss_flood1, drop_rep2, drop_ack2, drop_ack3, owner_near, moved1, hold0 in itertools.product(
        (False, True), repeat=8
    ):
        count += 1
        w = _base_world(cfg, include_heltec=False)
        w.tag.hold = 0 if hold0 else 4
        if owner_near:
            w.clients["app1"].ble_sees_tag = True
        if drop_ack1:
            w.faults.drop_ack_for_n.add(11)
        if miss_flood1:
            w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
        if drop_rep2:
            w.faults.drop_report_copies.add((12, CopyKind.HELLO))
            w.faults.drop_report_copies.add((12, CopyKind.FLOOD_HOME))
        if drop_ack2:
            w.faults.drop_ack_for_n.add(12)
        if drop_ack3:
            w.faults.drop_ack_for_n.add(13)

        vs: list[InvariantViolation] = []
        # Wakeup 1 (n=11)
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=moved1, has_fix=True, owner_near=False)
        vs.extend(check_invariants(w))
        # 3 check slots (expires prev grid if 11 flooded!)
        for k in (1, 2, 3):
            tag_check_slot(w, k)
        # Wakeup 2 (n=12)
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, owner_near=owner_near)
        vs.extend(check_invariants(w))
        # Wakeup 3 (n=13)
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, owner_near=owner_near)
        vs.extend(check_invariants(w))

        total_floods += w.mesh_floods_total
        max_floods = max(max_floods, w.mesh_floods_total)
        has_sched = any(v.invariant == "INV_EPISTEMIC_SCHEDULE" for v in vs)
        has_sil = any(v.invariant == "INV_EPISTEMIC_SILENCE" for v in vs)
        has_bud = any(v.invariant == "INV_FLOOD_BUDGET" for v in vs)
        if has_sched:
            sched_v += 1
            if sample is None:
                v0 = next(v for v in vs if v.invariant == "INV_EPISTEMIC_SCHEDULE")
                sample = (f"faults(drop_ack1={drop_ack1},miss_flood1={miss_flood1},drop_rep2={drop_rep2},"
                          f"owner={owner_near},moved1={moved1},hold0={hold0}): {v0.summary}")
        if has_sil:
            sil_v += 1
        if has_bud:
            bud_v += 1

    return BfsSummary(count, sched_v, sil_v, bud_v, total_floods / count, max_floods, sample)


def export_vectors(path: Path) -> None:
    """Export canonical adversarial test vectors for cross-implementation conformance checks."""
    bundle = {
        "version": 1,
        "generated_by": "formal.model.checker",
        "configs": {},
    }
    for cfg in (ProtoConfig.current(), ProtoConfig.improved_v2_compat(),
                ProtoConfig.improved_v2_anchor_bit(), ProtoConfig.improved_v3_wire()):
        rows = []
        for fn in SCENARIOS:
            r = fn(cfg)
            rows.append({
                "scenario": r.name,
                "description": r.description,
                "cmd_delivered": r.cmd_delivered,
                "mesh_floods": r.mesh_floods,
                "mesh_direct": r.mesh_direct,
                "mesh_routed": r.mesh_routed,
                "heltec_evictions": r.heltec_evictions,
                "violations": [{"invariant": v.invariant, "summary": v.summary, "detail": v.detail} for v in r.violations],
            })
        bfs = run_exhaustive_fault_matrix(cfg)
        bundle["configs"][cfg.name] = {
            "scenarios": rows,
            "exhaustive_256": {
                "states": bfs.states_explored,
                "schedule_violations": bfs.schedule_violations,
                "silence_violations": bfs.silence_violations,
                "budget_violations": bfs.budget_violations,
                "avg_floods": round(bfs.avg_floods, 3),
                "max_floods": bfs.max_floods,
                "sample_counterexample": bfs.sample_counterexample,
            },
        }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(bundle, indent=2) + "\n")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--export-vectors", type=Path, default=None)
    args = ap.parse_args()

    configs = [ProtoConfig.current(), ProtoConfig.improved_v2_compat(),
               ProtoConfig.improved_v2_anchor_bit(), ProtoConfig.improved_v3_wire()]
    for cfg in configs:
        print(f"\n=== Protocol Config: {cfg.name} ===")
        fail_count = 0
        for fn in SCENARIOS:
            r = fn(cfg)
            status = "PASS" if not r.violations else f"FAIL ({len(r.violations)})"
            if r.violations:
                fail_count += 1
            extra = f" [{r.description.split(': ')[-1]}]" if r.name == "S01_steady_near_zero_flood" else ""
            print(f"  [{status:10s}] {r.name:40s} floods={r.mesh_floods:2d} dir={r.mesh_direct:2d} rtd={r.mesh_routed:2d}{extra}")
            for v in r.violations:
                print(f"               -> {v.invariant}: {v.summary}")
        bfs = run_exhaustive_fault_matrix(cfg)
        print(f"  [EXHAUSTIVE] {bfs.states_explored} fault histories: "
              f"sched_viol={bfs.schedule_violations}, silence_viol={bfs.silence_violations}, "
              f"budget_viol={bfs.budget_violations}, avg_floods={bfs.avg_floods:.2f}, max_floods={bfs.max_floods}")
        if bfs.sample_counterexample:
            print(f"               sample: {bfs.sample_counterexample}")
        print(f"  Summary: {len(SCENARIOS) - fail_count}/{len(SCENARIOS)} scenarios passed")

    if args.export_vectors:
        export_vectors(args.export_vectors)
        print(f"\nExported conformance vectors to {args.export_vectors}")


if __name__ == "__main__":
    main()
