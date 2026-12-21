"""Adversarial fault-injection runner, bounded BFS explorer, and protocol comparator.

Run with:
    uv run --project host python -m formal.model.checker
    uv run --project host python -m formal.model.checker --export-vectors formal/vectors/adversarial-traces.json
"""

from __future__ import annotations

import argparse
import itertools
import json
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Callable

from .engine import (
    bridge_ingest_mailbox,
    bridge_on_done_claim,
    publish_anchors,
    queue_command,
    tag_check_slot,
    tag_console_set_schedule,
    tag_reboot,
    tag_wakeup,
    tag_x,
)
from .invariants import InvariantViolation, check_invariants
from .ladder import LADDER_SCENARIOS, conformance as ladder_conformance
from .state import (
    BridgeProfile,
    BridgeState,
    ClientState,
    CommandSpec,
    CopyKind,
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
    w.tag.anchor = Grid(10, w.now_s, interval_s=w.tag.interval_s, report_every=w.tag.report_every)
    w.tag.last_ack_s = w.now_s
    w.tag.last_flood_s = w.now_s
    init_rep = ReportPacket(
        n=10, j=CopyKind.HELLO, x=tag_x(10, CopyKind.HELLO), anchor_delta=0, sched_mismatch=False,
        must_flood=False, boot=False, link=LinkMode.NEAR, prev_active=False,
        sched_interval_s=w.tag.interval_s, sched_report_every=w.tag.report_every,
        mode=TagMode.IDLE, quiet=False, quiet_reason=QuietReason.NONE, has_fix=True, moved=False,
        cmd_ack=False, cmd_seq=0, cmd_fp=0, next_in_s=w.tag.period_s,
        scope=None, path=(), tx_time_s=w.now_s, author_pk="pk_10",
    )
    for c in w.clients.values():
        c.hold = w.tag.hold
        c.interval_s = w.tag.interval_s
        c.report_every = w.tag.report_every
        c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),),
                   interval_s=w.tag.interval_s, report_every=w.tag.report_every)
        c.last_n = 10
        c.last_report = init_rep
        c.last_report_at_s = w.now_s
        c.seen[10] = (w.now_s, (tag_x(10, CopyKind.HELLO),))
        c.known = True
    publish_anchors(w, "app1", list(range(10, 35)))
    return w


# ------------------------------------------------------------------ Targeted adversarial scenarios (LT3)

def s01_steady_near_zero_flood(cfg: ProtoConfig) -> ScenarioResult:
    w = _base_world(cfg)
    violations: list[InvariantViolation] = []
    exact_known = 0
    for _ in range(8):
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, in_zone=False)
        if w.clients["app1"].shows_exact_schedule(w.now_s, cfg.claim_expiry) is not None:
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
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
                          w.mesh_floods_total - floods_before_cmd, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s03_happy_path_keep_anchor(cfg: ProtoConfig) -> ScenarioResult:
    """Happy path: hello n=11 (MUST_FLOOD 0, A known, younger than 6 h) gets a live KEEP_ANCHOR ACK: the tag
    stays on grid 10 and the app keeps showing grid 10 with no candidate churn."""
    w = _base_world(cfg)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)
    violations = check_invariants(w)
    shown = w.clients["app1"].shows_exact_schedule(w.now_s, cfg.claim_expiry)
    if shown is None or shown.n != 10 or w.tag.anchor is None or w.tag.anchor.n != 10:
        violations.append(InvariantViolation(
            "INV_KEEP_ANCHOR_STABLE", w.now_s, "KEEP_ANCHOR hello moved the grid or hid the schedule",
            f"shown={shown} tag.anchor={w.tag.anchor}"))
    return ScenarioResult("S03_happy_path_keep_anchor",
                          "Routine hello with KEEP_ANCHOR: tag and app both stay on grid 10, schedule stays known",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s04_missed_flood_plus_gap2(cfg: ProtoConfig) -> ScenarioResult:
    """Guarded tag (hold 0): hello 11 carries MUST_FLOOD, its ACK is lost, the tag floods 11 and the app misses
    the flood copy. Report 12 is lost, 13 arrives with anchor_delta = 2: the app resolves A = 11 exactly."""
    w = _base_world(cfg)
    w.tag.hold = 0
    w.faults.drop_ack_for_n.add(11)
    w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
    w.faults.drop_report_copies.add((12, CopyKind.HELLO))
    w.faults.drop_report_copies.add((12, CopyKind.FLOOD_HOME))

    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11: hello (MUST_FLOOD), ACK dropped, flood 11 missed by app
    violations = check_invariants(w)
    for k in (1, 2, 3):
        tag_check_slot(w, k)
        violations.extend(check_invariants(w))
    w.now_s += w.tag.period_s
    w.tag.hold = 4
    w.tag.last_ack_s = w.now_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=12 dropped
    w.now_s += w.tag.period_s
    w.faults.drop_ack_for_n.add(13)
    tag_wakeup(w, moved=False, has_fix=True)  # n=13: anchor_delta = 13 - 12 or 13 - 11, resolved exactly
    violations.extend(check_invariants(w))
    return ScenarioResult("S04_missed_flood_plus_gap2",
                          "Missed flood 11 + lost report 12: report 13's anchor_delta resolves the grid exactly",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s05_gap3_second_client(cfg: ProtoConfig) -> ScenarioResult:
    """Two control clients: app2 ACKs 11 and 12 while app1 is offline; app1 comes back for 13 (n = m + 3) and
    takes the grid from anchor_delta, without any gap or 'standing still' guess."""
    w = _base_world(cfg, two_clients=True)
    w.clients["app1"].online = False
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 ACKed by app2
    w.now_s += w.tag.period_s
    w.faults.drop_ack_for_n.add(12)
    tag_wakeup(w, moved=False, has_fix=True)  # n=12
    w.clients["app1"].online = True
    w.faults.drop_ack_for_n.add(13)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=13 seen by app1: n = m + 3
    violations = check_invariants(w)
    return ScenarioResult("S05_gap3_second_client",
                          "Client2 ACKs while Client1 misses 2 reports; Client1 resolves the grid from anchor_delta",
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


def s07_two_clients_same_seq_other_fp(cfg: ProtoConfig) -> ScenarioResult:
    """Two control-share clients independently pick the same 8-bit cmd_seq 0x15 for different commands
    (Beep 5 s and Beep 10 s). The tag executes app1's; its CMD_ACK carries seq 0x15 and app1's cmd_fp, so
    app2 must NOT confirm its own command."""
    w = _base_world(cfg, two_clients=True)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)  # n=11 so both clients know last_n=11
    c1 = queue_command(w, "app1", "BEEP", seq=0x15, cmd_id="beep_app1", beep_s=5)
    # app2 queues a different command with the same seq; only app1's reaches the tag on slot 1
    spec2 = CommandSpec("beep_app2", "app2", 0x15, "BEEP", "2222222222222222", w.now_s, w.now_s + 3600, beep_s=10)
    w.clients["app2"].pending = PendingClientCmd(spec=spec2, queued_at_n=w.clients["app2"].last_n)
    delivered = tag_check_slot(w, 1)
    violations = check_invariants(w)
    if spec2.fp == c1.fp:
        violations.append(InvariantViolation("INV_SCENARIO_SETUP", w.now_s, "fingerprints collide (1/256)", ""))
    if not w.clients["app1"].pending.confirmed:
        violations.append(InvariantViolation("INV_COMMAND_LIVENESS", w.now_s,
                                             "app1 did not confirm its executed command", ""))
    return ScenarioResult("S07_two_clients_same_seq_other_fp",
                          f"Same cmd_seq 0x15, cmd_fp {c1.fp:02x} vs {spec2.fp:02x}: no false confirmation",
                          violations, delivered and any(cid == c1.cmd_id for cid, *_ in w.tag.executed_cmds),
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
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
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
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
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
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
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
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s12_heltec_memory_pressure_eviction(cfg: ProtoConfig) -> ScenarioResult:
    """Heltec has bounded tables (MB_CAP=24, ANCHOR_CAP=128): 24 spam mailbox entries + 200 spam anchors arrive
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
            f"Heltec MB_CAP=24 evicted owner's legitimate command under relay spam (evictions={h.evictions})!",
            f"mb_remaining={[m.ev_id for m in h.mailbox[:4]]}",
        ))
    return ScenarioResult("S12_heltec_memory_pressure_eviction",
                          "Heltec bounded RAM (MB_CAP=24, ANCHOR_CAP=128) under relay spam from stranger keys",
                          violations, delivered and any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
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


def s14_hold_expiry_must_flood(cfg: ProtoConfig) -> ScenarioResult:
    """hold 6 h, report_every 6 (period 3 h). The ACKs of 12 and 13 are lost and the app misses the flood
    copies. At 13 the hold has run out: the hello carries MUST_FLOOD, so the app sends no KEEP_ANCHOR and
    holds 13 as candidate; the tag floods and moves. The app must never show the dead grid."""
    w = _base_world(cfg, include_heltec=False)
    w.tag.hold = 2           # 6 h
    w.tag.report_every = 6   # 3 h period
    w.tag.anchor = Grid(10, w.now_s, interval_s=1800, report_every=6)
    c = w.clients["app1"]
    c.hold = 2
    c.report_every = 6
    c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),), interval_s=1800, report_every=6)
    publish_anchors(w, "app1", list(range(11, 20)))
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)       # 11: KEEP ACK delivered (hold reset at t0 + 3 h)
    violations.extend(check_invariants(w))
    w.faults.drop_ack_for_n.add(12)
    w.faults.drop_report_to_client.add((12, CopyKind.FLOOD_HOME, "app1"))
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)       # 12: hold not out yet, KEEP lost, no flood
    for k in (1, 2, 3):
        tag_check_slot(w, k)
        violations.extend(check_invariants(w))
    w.faults.drop_ack_for_n.add(13)
    w.faults.drop_report_to_client.add((13, CopyKind.FLOOD_HOME, "app1"))
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)       # 13: hold out -> MUST_FLOOD, ACK lost, flood missed
    for k in (1, 2, 3):
        tag_check_slot(w, k)
        violations.extend(check_invariants(w))
    return ScenarioResult("S14_hold_expiry_must_flood",
                          "Hold runs out between reports: MUST_FLOOD blocks KEEP_ANCHOR; lost ACK + missed flood",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def s15_two_clients_keep_vs_reanchor_ack(cfg: ProtoConfig) -> ScenarioResult:
    """Two controllers with different knowledge: app2 (a restored control share, A unknown) sends a
    re-anchoring ACK for hello 11 and wins the RF race; app1 sends KEEP_ANCHOR. The tag moves to 11 and drops
    grid 10 at once. app1 must take the bridge's 'ack sent' note naming another event and stop showing 10."""
    w = _base_world(cfg, include_heltec=False, two_clients=True)
    w.clients = {"app2": w.clients["app2"], "app1": w.clients["app1"]}
    w.clients["app2"].a = None
    w.clients["app2"].known = False
    w.clients["app2"].seen = {}      # no history: anchor_delta = 1 points at a report it never had
    publish_anchors(w, "app1", list(range(11, 20)))
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)
    violations = check_invariants(w)
    return ScenarioResult("S15_two_clients_keep_vs_reanchor_ack",
                          "KEEP_ANCHOR client loses the RF race to a re-anchoring client; ACK note reconciles",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def s16_set_idle_interval_change(cfg: ProtoConfig) -> ScenarioResult:
    """SET_IDLE 60 -> 15 min. The tag applies it to cfg; its anchor grid keeps 60 min, so the answer carries
    SCHED_MISMATCH and CMD_ACK: the app drops A, the re-anchoring ACK moves the tag onto a 15 min grid."""
    w = _base_world(cfg, include_heltec=False)
    w.tag.interval_s = 3600
    w.tag.report_every = 1
    w.tag.anchor = Grid(10, w.now_s, interval_s=3600, report_every=1)
    c = w.clients["app1"]
    c.interval_s = 3600
    c.report_every = 1
    c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),), interval_s=3600, report_every=1)
    publish_anchors(w, "app1", list(range(11, 20)))
    spec = queue_command(w, "app1", "INTERVAL", new_interval_s=900, new_report_every=1)
    violations: list[InvariantViolation] = []
    w.now_s += 3600
    tag_wakeup(w, moved=False, has_fix=True)
    violations.extend(check_invariants(w))
    w.now_s += 900
    tag_wakeup(w, moved=False, has_fix=True)
    violations.extend(check_invariants(w))
    shown = c.shows_exact_schedule(w.now_s, cfg.claim_expiry)
    if shown is None or shown.interval_s != 900 or w.tag.anchor is None or w.tag.anchor.interval_s != 900:
        violations.append(InvariantViolation(
            "INV_SCHEDULE_RECOVERS", w.now_s, "schedule did not settle on the new 15 min grid",
            f"shown={shown} tag.anchor={w.tag.anchor}"))
    return ScenarioResult("S16_set_idle_interval_change",
                          "SET_IDLE 60->15 min: SCHED_MISMATCH + CMD_ACK re-anchor; app and tag settle on 15 min",
                          violations, any(cid == spec.cmd_id for cid, *_ in w.tag.executed_cmds),
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def s17_missed_flood_gap4_exact_delta(cfg: ProtoConfig) -> ScenarioResult:
    """Event report 11 (MUST_FLOOD): its ACK is lost, the tag floods 11 and the app misses the flood copy.
    Reports 12-14 are lost for the app (gap of 4). Report 15 says anchor_delta = 4: the app finds 11 in its
    seen table and shows grid 11 exactly. LT2 had to give up here (gap > 2)."""
    w = _base_world(cfg)
    w.faults.drop_ack_for_n.add(11)
    w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True, is_event=True)   # 11: MUST_FLOOD hello, ACK lost, flood missed
    violations.extend(check_invariants(w))
    for n in (12, 13, 14):
        for j in (CopyKind.HELLO, CopyKind.FLOOD_HOME):
            w.faults.drop_report_to_client.add((n, j, "app1"))
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True)
        violations.extend(check_invariants(w))
    w.now_s += w.tag.period_s
    w.faults.drop_ack_for_n.add(15)
    rep = tag_wakeup(w, moved=False, has_fix=True)            # 15: anchor_delta = 4
    violations.extend(check_invariants(w))
    c = w.clients["app1"]
    if not c.known or c.a is None or c.a.n != 11:
        violations.append(InvariantViolation(
            "INV_DELTA_RESOLVES", w.now_s, "anchor_delta did not resolve the grid after a gap of 4",
            f"delta={rep.anchor_delta if rep else None} a={c.a} known={c.known}"))
    return ScenarioResult("S17_missed_flood_gap4_exact_delta",
                          "Missed flood + 3 lost reports: anchor_delta = 4 resolves grid 11 exactly",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s18_console_schedule_edit(cfg: ProtoConfig) -> ScenarioResult:
    """The owner changes the interval over USB without the app (30 -> 15 min). The anchor grid keeps running
    30 min, so the app's claim stays true; the next hello carries SCHED_MISMATCH: the app drops A, sends no
    KEEP_ANCHOR, the tag re-anchors on the new schedule and the following report confirms it."""
    w = _base_world(cfg)
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)                  # 11: KEEP
    tag_console_set_schedule(w, interval_s=900)
    violations.extend(check_invariants(w))                    # old grid still runs: claim still true
    w.now_s += w.tag.period_s
    rep = tag_wakeup(w, moved=False, has_fix=True)            # 12: SCHED_MISMATCH -> unknown, re-anchor ACK
    violations.extend(check_invariants(w))
    mismatch_seen = rep is not None and rep.sched_mismatch
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)                  # 13: anchor_delta = 1, no mismatch
    violations.extend(check_invariants(w))
    c = w.clients["app1"]
    if not mismatch_seen or not c.known or c.a is None or c.a.n != 12 or c.a.interval_s != 900:
        violations.append(InvariantViolation(
            "INV_SCHEDULE_RECOVERS", w.now_s, "console schedule edit not detected or not recovered",
            f"mismatch_seen={mismatch_seen} a={c.a} known={c.known} tag.anchor={w.tag.anchor}"))
    return ScenarioResult("S18_console_schedule_edit",
                          "Unannounced USB interval edit: SCHED_MISMATCH -> unknown -> re-anchor on 15 min",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s19_must_flood_unacked_missed_flood(cfg: ProtoConfig) -> ScenarioResult:
    """PWA-only owner, ROUTED tag, report_every 6. Event report 11 goes as copy 11 with MUST_FLOOD; the PWA
    never ACKs copy 11, so the tag floods 11 and moves its anchor; the PWA misses the flood copy. After the 3
    slots of the previous grid the tag no longer listens on grid 10. An app that ignores MUST_FLOOD still
    shows grid 10 until report 12."""
    w = _base_world(cfg, include_heltec=False, pwa=True)
    w.topology = RadioTopology(direct_bridges=set(), routed_bridges={"py": ("R1",)}, flood_bridges={})
    w.tag.link = LinkMode.ROUTED
    w.tag.path = ("R1",)
    w.tag.report_every = 6
    w.tag.anchor = Grid(10, w.now_s, interval_s=1800, report_every=6)
    c = w.clients["app1"]
    c.report_every = 6
    c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),), interval_s=1800, report_every=6)
    w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True, is_event=True)
    violations.extend(check_invariants(w))
    for k in (1, 2, 3, 4):
        tag_check_slot(w, k)
        violations.extend(check_invariants(w))
    return ScenarioResult("S19_must_flood_unacked_missed_flood",
                          "PWA + ROUTED: unACKed MUST_FLOOD copy 11, missed flood, previous grid expires",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def s20_reboot_boot_report(cfg: ProtoConfig) -> ScenarioResult:
    """The tag reboots: no anchor until the boot report. The boot report has anchor_delta 0 and BOOT, so the
    app drops A and sends no KEEP_ANCHOR; its ACK re-anchors the tag and the next report confirms it.
    (Between the reboot and the boot report, 30 s, no app can know: checked from the boot report on.)"""
    w = _base_world(cfg)
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)                  # 11: KEEP
    w.now_s += 600
    tag_reboot(w)
    w.now_s += 30
    rep = tag_wakeup(w, moved=False, has_fix=True)            # 12: BOOT, anchor_delta 0
    violations.extend(check_invariants(w))
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)                  # 13: anchor_delta 1
    violations.extend(check_invariants(w))
    shown = w.clients["app1"].shows_exact_schedule(w.now_s, cfg.claim_expiry)
    if rep is None or not rep.boot or rep.anchor_delta != 0 or shown is None or shown.n != 12:
        violations.append(InvariantViolation(
            "INV_SCHEDULE_RECOVERS", w.now_s, "boot report did not reset and re-establish the schedule",
            f"boot={rep.boot if rep else None} delta={rep.anchor_delta if rep else None} shown={shown}"))
    return ScenarioResult("S20_reboot_boot_report",
                          "Reboot: boot report (anchor_delta 0) -> unknown -> re-anchor -> known again",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total,
                          w.bridges["heltec"].evictions)


def s21_missed_scheduled_flood_no_hello(cfg: ProtoConfig) -> ScenarioResult:
    """ROUTED tag, report_every 6. At report 11 it has moved: it forgets its path and floods at once (no
    hello, no MUST_FLOOD to warn). The app misses the only copy, so it learns nothing; the tag keeps grid 10
    for 3 slots and the next report is 6 slots away. Only a time limit on the claim keeps the app honest."""
    w = _base_world(cfg, include_heltec=False)
    w.topology = RadioTopology(direct_bridges=set(), routed_bridges={"py": ("R1",)}, flood_bridges={})
    w.tag.link = LinkMode.ROUTED
    w.tag.path = ("R1",)
    w.tag.report_every = 6
    w.tag.anchor = Grid(10, w.now_s, interval_s=1800, report_every=6)
    c = w.clients["app1"]
    c.report_every = 6
    c.a = Grid(10, w.now_s, vias=(tag_x(10, CopyKind.HELLO),), interval_s=1800, report_every=6)
    w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
    violations: list[InvariantViolation] = []
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=True, has_fix=True)
    violations.extend(check_invariants(w))
    for k in (1, 2, 3, 4, 5):
        tag_check_slot(w, k)
        violations.extend(check_invariants(w))
    return ScenarioResult("S21_missed_scheduled_flood_no_hello",
                          "Moved ROUTED tag floods at once, app misses it; previous grid expires before next report",
                          violations, None, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def _exec_packet(w, spec: CommandSpec) -> bool:
    """A copy of spec's command reaching the tag in its window (the delivery path itself is not under test)."""
    from .engine import _tag_execute_command
    from .state import CommandPacket
    pkt = CommandPacket(spec.cmd_id, spec.seq, spec.fp, spec.pt, spec.kind, spec.group, w.tag.n, 0, False, False,
                        (), None, f"pc:{spec.cmd_id}", "py", w.now_s)
    return _tag_execute_command(w, pkt)


def s42_late_replaced_entry_never_runs(cfg: ProtoConfig) -> ScenarioResult:
    """PROTOCOL.md 3 (0.12.0): A, its replacement B, then a late copy of A (a relay or bridge that never got the
    deletion, a reordered window). The tag runs commands only in cmd_seq order: A does not run again after B,
    and a command replaced before it ever ran does not run after its replacement (ExecIncreasing)."""
    from libretag.lt2 import seq_newer
    w = _base_world(cfg)
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)
    a = queue_command(w, "app1", "LOST", cmd_id="lost_a")
    b = queue_command(w, "app1", "NORMAL", cmd_id="normal_b")  # replaces A: the next number
    c = queue_command(w, "app1", "BEEP", cmd_id="beep_c")      # replaces B before B ran
    _exec_packet(w, a)
    _exec_packet(w, c)
    _exec_packet(w, b)  # replaced before it ran, arrives last
    _exec_packet(w, a)  # a late copy of A
    seqs = [s for _, s, _, _ in w.tag.executed_cmds]
    violations = check_invariants(w)
    if seqs != [a.seq, c.seq] or any(seq_newer(x, y) != y for x, y in zip(seqs, seqs[1:])):
        violations.append(InvariantViolation("INV_EXEC_INCREASING", w.now_s, f"executed seqs {seqs}", ""))
    return ScenarioResult("S42_late_replaced_entry_never_runs", "A, B, C; then B and a late A: neither runs",
                          violations, True, w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


def s43_new_app_old_firmware_tag(cfg: ProtoConfig) -> ScenarioResult:
    """Compatibility: a tag on firmware 0.11.x (one pair, no order) with a number from an old app's random pick.
    The new app's next number differs from the tag's pair, so the tag runs it, and the next report confirms it
    without the CMD_ACK flag."""
    w = _base_world(cfg)
    w.tag.old_firmware = True
    w.tag.last_cmd_seq, w.tag.last_cmd_fp = 200, 7
    w.now_s += w.tag.period_s
    tag_wakeup(w, moved=False, has_fix=True)
    spec = queue_command(w, "app1", "TRACK", cmd_id="track_new_app")
    ran = _exec_packet(w, spec)
    w.tag.cmd_ack_left = 0  # another controller ACKed the report with the flag
    w.now_s += 60
    tag_wakeup(w, moved=False, has_fix=True)
    violations = check_invariants(w)
    if not ran or not w.clients["app1"].pending.confirmed:
        violations.append(InvariantViolation("INV_COMMAND_LIVENESS", w.now_s,
                                             f"old tag ran={ran}, confirmed={w.clients['app1'].pending.confirmed}", ""))
    return ScenarioResult("S43_new_app_old_firmware_tag", "new app, tag 0.11.x: runs and confirms", violations, ran,
                          w.mesh_floods_total, w.mesh_direct_total, w.mesh_routed_total, 0)


SCENARIOS: list[Callable[[ProtoConfig], ScenarioResult]] = [
    s01_steady_near_zero_flood,
    s02_routed_heltec_cancels_fallback,
    s03_happy_path_keep_anchor,
    s04_missed_flood_plus_gap2,
    s05_gap3_second_client,
    s06_owner_nearby_dropped_quiet_report,
    s07_two_clients_same_seq_other_fp,
    s08_routine_hello_between_slots_p1_1,
    s09_owner_direct_overheard_p1_4,
    s10_heltec_tx_fail_retry_p1_2,
    s11_forged_done_claim_heltec_p1_3,
    s12_heltec_memory_pressure_eviction,
    s13_flood_budget_storm_24h,
    s14_hold_expiry_must_flood,
    s15_two_clients_keep_vs_reanchor_ack,
    s16_set_idle_interval_change,
    s17_missed_flood_gap4_exact_delta,
    s18_console_schedule_edit,
    s19_must_flood_unacked_missed_flood,
    s20_reboot_boot_report,
    s21_missed_scheduled_flood_no_hello,
    s42_late_replaced_entry_never_runs,
    s43_new_app_old_firmware_tag,
    *LADDER_SCENARIOS,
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
    """Exhaustively explore 2^9 = 512 fault combinations over 3 wake-ups and 3 check slots. Bits: drop the
    ACK of 11 / 12 / 13, the app misses flood copy 11, report 12 lost, owner nearby (BLE), wake-up 1 moved,
    guarded tag (hold 0), and 'pwa_routed': a PWA-only owner, a ROUTED tag (report_every 6) whose wake-up 1 is
    an event, so copy 11 carries MUST_FLOOD and the PWA never ACKs it. Invariants are checked after every
    wake-up and every slot."""
    sched_v = sil_v = bud_v = 0
    total_floods = max_floods = 0
    sample: str | None = None
    count = 0

    for (drop_ack1, miss_flood1, drop_rep2, drop_ack2, drop_ack3, owner_near, moved1, hold0,
         pwa_routed) in itertools.product((False, True), repeat=9):
        count += 1
        w = _base_world(cfg, include_heltec=False, pwa=pwa_routed)
        if pwa_routed:
            w.topology = RadioTopology(direct_bridges=set(), routed_bridges={"py": ("R1",)}, flood_bridges={})
            w.tag.link = LinkMode.ROUTED
            w.tag.path = ("R1",)
            w.tag.report_every = 6
            w.tag.anchor = Grid(10, w.now_s, interval_s=1800, report_every=6)
            c = w.clients["app1"]
            c.report_every = 6
            c.a = replace(c.a, report_every=6)
        w.tag.hold = 0 if hold0 else 4
        w.clients["app1"].hold = w.tag.hold
        if owner_near:
            w.clients["app1"].ble_sees_tag = True
        if drop_ack1:
            w.faults.drop_ack_for_n.add(11)
        if miss_flood1:
            w.faults.drop_report_to_client.add((11, CopyKind.FLOOD_HOME, "app1"))
        if drop_rep2:
            for j in (CopyKind.HELLO, CopyKind.ROUTED, CopyKind.FLOOD_HOME):
                w.faults.drop_report_copies.add((12, j))
        if drop_ack2:
            w.faults.drop_ack_for_n.add(12)
        if drop_ack3:
            w.faults.drop_ack_for_n.add(13)

        vs: list[InvariantViolation] = []
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=moved1, has_fix=True, owner_near=False, is_event=pwa_routed)   # n=11
        vs.extend(check_invariants(w))
        for k in (1, 2, 3, 4):
            tag_check_slot(w, k)
            vs.extend(check_invariants(w))
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, owner_near=owner_near)                    # n=12
        vs.extend(check_invariants(w))
        w.now_s += w.tag.period_s
        tag_wakeup(w, moved=False, has_fix=True, owner_near=owner_near)                    # n=13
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
                          f"owner={owner_near},moved1={moved1},hold0={hold0},pwa_routed={pwa_routed}): {v0.summary}")
        if has_sil:
            sil_v += 1
        if has_bud:
            bud_v += 1

    return BfsSummary(count, sched_v, sil_v, bud_v, total_floods / count, max_floods, sample)


CONFIGS: list[ProtoConfig] = [
    ProtoConfig.lt3(),
    ProtoConfig.lt3_apps_as_is(),
    ProtoConfig.lt3_no_must_flood_candidate(),
    ProtoConfig.lt3_no_claim_expiry(),
    ProtoConfig.lt3_no_ack_note(),
    ProtoConfig.lt3_fifo_heltec(),
    ProtoConfig.lt3_ladder_repeat_evidence(),
    ProtoConfig.lt3_ladder_0_11_1(),
    ProtoConfig.lt3_ladder_0_11_2_first(),
    ProtoConfig.lt3_ladder_0_11_2_review1(),
]


def export_vectors(path: Path) -> None:
    """Export canonical adversarial test vectors for cross-implementation conformance checks."""
    bundle = {
        "version": 2,
        "wire_format": "LT3",
        "firmware": "0.11.2",
        "app": "0.17.1",
        "generated_by": "formal.model.checker",
        "primary_config": ProtoConfig.lt3().name,
        "configs": {},
    }
    for cfg in CONFIGS:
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
            "expect_fail": list(cfg.expect_fail),
            "scenarios": rows,
            "fault_matrix": {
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

    unexpected = 0
    for cfg in CONFIGS:
        print(f"\n=== Protocol Config: {cfg.name} ===")
        failed: set[str] = set()
        for fn in SCENARIOS:
            r = fn(cfg)
            if r.violations:
                failed.add(r.name)
            expected = r.name in cfg.expect_fail
            if not r.violations:
                status = "PASS"
            else:
                status = "EXPECTED" if expected else f"FAIL ({len(r.violations)})"
            extra = f" [{r.description.split(': ')[-1]}]" if r.name == "S01_steady_near_zero_flood" else ""
            print(f"  [{status:10s}] {r.name:40s} floods={r.mesh_floods:2d} dir={r.mesh_direct:2d} rtd={r.mesh_routed:2d}{extra}")
            for v in r.violations[:2]:
                print(f"               -> {v.invariant}: {v.summary}")
        bfs = run_exhaustive_fault_matrix(cfg)
        print(f"  [EXHAUSTIVE] {bfs.states_explored} fault histories: "
              f"sched_viol={bfs.schedule_violations}, silence_viol={bfs.silence_violations}, "
              f"budget_viol={bfs.budget_violations}, avg_floods={bfs.avg_floods:.2f}, max_floods={bfs.max_floods}")
        if bfs.sample_counterexample:
            print(f"               sample: {bfs.sample_counterexample}")
        missing = set(cfg.expect_fail) - failed
        extra_fail = failed - set(cfg.expect_fail)
        matrix_bad = bfs.schedule_violations + bfs.silence_violations + bfs.budget_violations
        print(f"  Summary: {len(SCENARIOS) - len(failed)}/{len(SCENARIOS)} scenarios passed; "
              f"expected counterexamples {len(set(cfg.expect_fail) & failed)}/{len(cfg.expect_fail)}")
        if extra_fail or missing or (not cfg.expect_fail and matrix_bad):
            unexpected += 1
            print(f"  UNEXPECTED: failed={sorted(extra_fail)} expected-but-passed={sorted(missing)} matrix={matrix_bad}")

    bad = ladder_conformance()
    print(f"\n=== Ladder conformance with libretag.quietmesh / libretag.link: "
          f"{'OK' if not bad else f'{len(bad)} mismatches'} ===")
    for b in bad[:10]:
        print(f"  {b}")
    if bad:
        unexpected += 1

    if args.export_vectors:
        export_vectors(args.export_vectors)
        print(f"\nExported conformance vectors to {args.export_vectors}")
    if unexpected:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
