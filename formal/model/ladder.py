"""The flood-scope ladder (PROTOCOL.md 2.7, firmware 0.11.2): an independent model, its radio world, the
scenarios S22 to S41, and a conformance check against the reference `libretag.quietmesh` / `libretag.link`.

The radio world here is the part of MeshCore that decides whether a scoped flood reaches a bridge
(ZephCore RepeaterMesh::allowPacketForward, RegionMap::findMatch):

- a repeater forwards a scoped flood only when it carries exactly that region (regions are not
  inherited: a repeater with `sk-ke` and without `sk` drops `sk`), and an unscoped flood only when its
  wildcard `*` allows floods (the firmware default; SK and CZ communities ask operators to keep it);
- the tag hears a repeat from every repeater in range that forwards the scope;
- a bridge hears the flood when some chain of forwarding repeaters reaches it; it answers with an ACK
  only within `ack_max_hops` (PROTOCOL.md 4.3: 3 since 0.11.2, 2 before; a flood heard over more gets no
  ACK), the app has to be online to make it, and a routed ACK can be lost on the way back (`p_ack`).

The tag's rule is modelled from the final 0.11.2 rules text (after three reviews), not imported, so the
conformance check compares two independent writings of the same rule. The tracker glue is modelled
too: an answer proves copy 0's level only when copy 10 was not on air; otherwise the report was
delivered and nothing is proven. Three older ladders stay in the model for the ablations
(`ProtoConfig.ladder_rules`):

- "0.11.1": a 24 h wall-clock reset back to level 0, copy 10 after every unanswered flood;
- "0.11.2-first": 0.11.1 plus `quiet` set on every wrap (review F1, F6);
- "0.11.2-review1": the ladder after the first review: proven levels, probes, no time reset, but quiet
  after one round from level 0, every ACK restarting the probe clock, unscoped allowed as copy 0, a
  24 h gap, and an answer to copy 10 proving copy 10's level.
"""

from __future__ import annotations

import itertools
import random
from dataclasses import dataclass, field, fields

from .invariants import InvariantViolation
from .state import ProtoConfig

DAY_S = 86400
WIDE_AFTER_S = 12                 # copy 10 check: lt_scale_ms(12 s, preset), 12 s on SF7/62.5/CR5
PROBE_S = DAY_S                   # a proven wider level probes one narrower after 24 h ...
PROBE_BK_MAX = 3                  # ... then 48 h, 96 h, 192 h after failed probes ...
PROBE_MAX_S = 7 * DAY_S           # ... but at most 7 days
QUIET_ROUNDS = 2                  # unanswered rounds from level 0 in a row before the ladder goes quiet
UNSCOPED_GAP_S = DAY_S - 600      # one unscoped flood per 24 h - 10 min (slack for a daily heartbeat)

FINAL, REVIEW1, FIRST, V0111 = "0.11.2", "0.11.2-review1", "0.11.2-first", "0.11.1"


# ------------------------------------------------------------------ the tag's ladder (rules text)

@dataclass
class Ladder:
    lvl: int = 0
    widened_at: int | None = None     # the probe clock: when the level was first proven or last probed
    quiet: bool = False               # no copy 10 (except LOST and the unscoped copy 10) until an answer
    proven: bool = False              # an ACK or a command came for a flood at lvl
    miss: int = 0                     # unanswered floods in a row at the proven level
    from0: bool = False               # this climb started at level 0 and saw no evidence since
    probe: bool = False               # the copy 0 at lvl is a probe one below `back`
    back: int = 0                     # the proven level the probe returns to
    probe_bk: int = 0                 # failed probes in a row
    rounds: int = 0                   # unanswered rounds from level 0 in a row
    last_unscoped: int | None = None  # link layer (RAM): the last unscoped flood
    gap: int = UNSCOPED_GAP_S         # the allowance gap (24 h before the final 0.11.2)

    def unscoped_ok(self, now: int) -> bool:
        return self.last_unscoped is None or now - self.last_unscoped >= self.gap


def fresh_climb(lad: Ladder, quiet: bool = False, probe_bk: int = 0, rounds: int = 0) -> None:
    """Everything zero, from0 = true; `quiet`, `rounds` and `probe_bk` only where the rules keep them."""
    lad.lvl, lad.widened_at, lad.quiet, lad.proven, lad.miss = 0, None, quiet, False, 0
    lad.from0, lad.probe, lad.back, lad.probe_bk, lad.rounds = True, False, 0, probe_bk, rounds


def evidence_at(lad: Ladder, lvl: int, now: int, rules: str = FINAL) -> None:
    """Evidence (an ACK, near or routed, or a command over the mesh) attributed to a flood at `lvl`:
    proven there. The probe clock starts when a level is newly proven (or probed); more evidence at the
    same proven level keeps it (REVIEW1: every evidence restarted it). probe_bk starts over only when a
    probe worked (a level below the one it came from)."""
    bk = 0 if (lad.probe and lvl < lad.back) else lad.probe_bk
    same = rules == FINAL and lad.proven and not lad.probe and lad.lvl == lvl
    lad.lvl, lad.widened_at, lad.quiet, lad.proven, lad.miss = lvl, (lad.widened_at if same else now), False, True, 0
    lad.from0, lad.probe, lad.back, lad.probe_bk, lad.rounds = False, False, 0, bk, 0


def delivered(lad: Ladder) -> None:
    """lt_ladder_delivered: an answer that cannot be attributed to copy 0 (copy 10 was on air too):
    the report got through, nothing is proven, the level stays."""
    lad.quiet, lad.rounds, lad.miss, lad.from0 = False, 0, 0, False


def probe_wait(probe_bk: int) -> int:
    return min(PROBE_S << min(probe_bk, PROBE_BK_MAX), PROBE_MAX_S)


def tick(lad: Ladder, now: int) -> None:
    """Before a flood, step 1: a proven level above 0 probes one narrower when its time came."""
    if lad.proven and not lad.probe and lad.lvl > 0 and (
            lad.widened_at is None or now - lad.widened_at >= probe_wait(lad.probe_bk)):
        lad.back, lad.lvl, lad.probe, lad.miss = lad.lvl, lad.lvl - 1, True, 0


def _round_end(lad: Ladder, from0: bool) -> tuple[bool, int]:
    rounds = min(lad.rounds + 1, 255) if from0 else lad.rounds
    return lad.quiet or rounds >= QUIET_ROUNDS, rounds


def level_next(lad: Ladder, n: int, now: int, rules: str = FINAL) -> int:
    """The level of copy 0. Step 2 (a safety net: lvl reaches the top only from a saved level after a
    boot): at the top with a quiet ladder or no allowance, back round."""
    if rules == REVIEW1:
        return _r1_level_next(lad, n, now)
    if rules != FINAL:
        return _old_level_next(lad, n, now)
    tick(lad, now)
    top = n - 1
    lvl = min(lad.lvl, top)
    if n > 1 and lvl == top:  # copy 0 never unscoped (Fable review 4 finding 6)
        quiet, rounds = _round_end(lad, lad.from0)
        fresh_climb(lad, quiet, lad.probe_bk, rounds)
        lvl = 0
    return lvl


def after_flood(lad: Ladder, n: int, evidence: bool, important: bool, now: int, rules: str = FINAL) -> int | None:
    """At the copy 10 check after copy 0 at lad.lvl: the level of copy 10, or None. Mutates the ladder.
    `important` is already gated by the link (important and (not quiet or LOST))."""
    if rules == REVIEW1:
        return _r1_after_flood(lad, n, evidence, important, now)
    if rules != FINAL:
        return _old_after_flood(lad, n, evidence, important, now)
    if evidence:
        evidence_at(lad, lad.lvl, now)
        return None
    if n < 2:
        return None
    top, uok = n - 1, lad.unscoped_ok(now)
    if lad.probe:
        # the probe got no answer: copy 10 at the proven level whatever `important` or quiet
        back = min(lad.back, top)
        lad.lvl, lad.proven, lad.widened_at, lad.probe_bk = back, True, now, min(lad.probe_bk + 1, PROBE_BK_MAX)
        lad.probe, lad.back, lad.miss, lad.from0, lad.rounds = False, 0, 0, False, 0
        return None if (back == top and not uok) else back
    if lad.proven and lad.miss == 0:
        lad.miss = 1                   # most likely a lost ACK: stay, no copy 10
        return None
    nxt = lad.lvl + 1
    from0 = lad.from0 or lad.lvl == 0  # climbing off level 0 starts a climb from it
    lad.proven, lad.miss = False, 0
    if nxt >= top:
        # past the widest scoped level: back round; unscoped only ever as this copy 10, once a day
        quiet, rounds = _round_end(lad, from0)
        fresh_climb(lad, quiet, lad.probe_bk, rounds)
        return top if (nxt == top and uok) else None
    lad.lvl, lad.widened_at, lad.from0 = nxt, now, from0
    return nxt if important else None


def on_ack(lad: Ladder, routed: bool, rules: str = FINAL) -> None:
    """lt_link_on_ack: a near ACK starts a fresh climb (next to a bridge: the narrowest level); a routed
    one ends quiet (what it proves is decided by the tracker glue: evidence or delivered)."""
    if rules not in (FINAL, REVIEW1):
        lad.quiet = False
        if not routed:
            lad.lvl, lad.widened_at = 0, None
        return
    if routed:
        lad.quiet = False
    else:
        fresh_climb(lad)


def answer(lad: Ladder, lvl0: int, wide: int | None, now: int, rules: str = FINAL) -> None:
    """The tracker glue (ladder_answer) for an ACK or a command that came in the report window after the
    copy 10 check: it proves copy 0's level only when copy 10 was not on air; otherwise the report was
    delivered and nothing is proven. Older ladders: REVIEW1 proved copy 10's level; 0.11.1 restored
    copy 0's level only when no copy 10 went out."""
    if rules == FINAL:
        if wide is None:
            evidence_at(lad, lvl0, now)
        else:
            delivered(lad)
    elif rules == REVIEW1:
        _r1_evidence_at(lad, lvl0 if wide is None else wide, now)
    else:
        if wide is None:
            lad.lvl, lad.widened_at = lvl0, now
        lad.quiet = False


def on_command_at_check(lad: Ladder) -> None:
    """A command over the mesh at a check slot: delivered."""
    delivered(lad)


def on_area_change(lad: Ladder, rules: str = FINAL) -> None:
    """Entering or leaving an area, a new level list or country: a fresh climb, not quiet, rounds and
    probe back-off cleared."""
    if rules not in (FINAL, REVIEW1):
        lad.lvl, lad.widened_at, lad.quiet = 0, None, False
        return
    fresh_climb(lad)


def on_reboot(lad: Ladder, n_levels: int, now: int, rules: str = FINAL, reset_loop: bool = False) -> None:
    """Reboot: RAM is lost. cfg.lvl holds lvl (or `back` while a probe was in flight), but a top level
    whose allowance is spent was saved as 0. from0 = (lvl == 0). The unscoped allowance is free again,
    except after a reset loop (boot_resets > 1), where it counts as spent."""
    unscoped_spent = not lad.unscoped_ok(now)
    cur = lad.back if (rules == FINAL and lad.probe) else lad.lvl
    saved = 0 if (n_levels > 1 and cur >= n_levels - 1 and unscoped_spent) else cur
    gap = lad.gap
    if rules not in (FINAL, REVIEW1):
        # 0.11.1 / first 0.11.2 (patch 0079): widened_at = now arms the 24 h reset
        lad.lvl, lad.widened_at, lad.last_unscoped, lad.quiet = saved, (now if saved > 0 else None), None, False
        return
    for f in fields(Ladder):
        setattr(lad, f.name, f.default)
    lad.lvl, lad.gap = saved, gap
    if rules == FINAL:
        lad.from0 = saved == 0
        lad.last_unscoped = now if reset_loop else None


# ------------------------------------------------------------------ the ladder after the first review

def _r1_evidence_at(lad: Ladder, lvl: int, now: int) -> None:
    bk = 0 if (lad.probe and lvl < lad.back) else lad.probe_bk
    lad.lvl, lad.widened_at, lad.quiet, lad.proven, lad.miss = lvl, now, False, True, 0
    lad.from0, lad.probe, lad.back, lad.probe_bk = False, False, 0, bk


def _r1_level_next(lad: Ladder, n: int, now: int) -> int:
    tick(lad, now)
    top = n - 1
    lvl = min(lad.lvl, top)
    if n > 1 and lvl == top and (lad.quiet or not lad.unscoped_ok(now)):
        fresh_climb(lad, lad.quiet or lad.from0, lad.probe_bk)
        lvl = 0
    return lvl


def _r1_after_flood(lad: Ladder, n: int, evidence: bool, important: bool, now: int) -> int | None:
    if evidence:
        _r1_evidence_at(lad, lad.lvl, now)
        return None
    if n < 2:
        return None
    top, uok = n - 1, lad.unscoped_ok(now)
    if lad.probe:
        back = min(lad.back, top)
        lad.lvl, lad.proven, lad.widened_at, lad.probe_bk = back, True, now, min(lad.probe_bk + 1, PROBE_BK_MAX)
        lad.probe, lad.back, lad.miss, lad.from0 = False, 0, 0, False
        return None if (back == top and not uok) else back
    if lad.proven and lad.miss == 0:
        lad.miss = 1
        return None
    nxt = lad.lvl + 1
    lad.proven, lad.miss = False, 0
    if nxt > top or (nxt == top and (not uok or lad.quiet)):
        quiet = lad.quiet or (lad.from0 and nxt >= top)
        unscoped_probe = nxt == top and uok and lad.quiet
        fresh_climb(lad, quiet, lad.probe_bk)
        return top if unscoped_probe else None
    lad.lvl, lad.widened_at = nxt, now
    return nxt if important else None


# ------------------------------------------------------------------ the older ladders (ablations)

def _old_level_next(lad: Ladder, n: int, now: int) -> int:
    """0.11.1 / first 0.11.2: 24 h after the last widening back to 0 (lt_ladder_reset memsets the
    ladder, so quiet is cleared too: review F12.1); unscoped only once in 24 h, else back round, and the
    first 0.11.2 made every such wrap quiet."""
    if lad.widened_at is not None and now - lad.widened_at >= DAY_S:
        lad.lvl, lad.widened_at, lad.quiet = 0, None, False
    lvl = min(lad.lvl, n - 1)
    if n > 1 and lvl == n - 1 and not lad.unscoped_ok(now):
        lad.lvl, lad.widened_at, lvl, lad.quiet = 0, None, 0, True
    return lvl


def _old_after_flood(lad: Ladder, n: int, evidence: bool, important: bool, now: int) -> int | None:
    if evidence:
        lad.quiet = False
        return None
    if n < 2:
        return None
    top, nxt = n - 1, lad.lvl + 1
    if nxt > top or (nxt == top and not lad.unscoped_ok(now)):
        lad.lvl, lad.widened_at, lad.quiet = 0, None, True   # any wrap made the first 0.11.2 quiet
        return None
    lad.lvl, lad.widened_at = nxt, now
    return nxt if important else None


# ------------------------------------------------------------------ the radio world

@dataclass
class Repeater:
    name: str
    regions: frozenset[str]
    wildcard_flood: bool = True       # `*` allows flood (firmware default)
    hears_tag: bool = False

    def forwards(self, scope: str | None) -> bool:
        return self.wildcard_flood if scope is None else scope in self.regions


@dataclass
class LadderWorld:
    levels: list[str | None]                       # narrow to wide, None (unscoped) last
    repeaters: dict[str, Repeater]
    links: set[frozenset[str]]                     # repeater <-> repeater in range
    bridges: dict[str, set[str]]                   # bridge -> repeaters it hears
    bridge_hears_tag: set[str] = field(default_factory=set)
    app_online: bool = True
    p_ack: float = 1.0                             # a routed ACK reaches the tag (seeded, deterministic)
    rng: random.Random = field(default_factory=lambda: random.Random(1))
    ack_pattern: tuple[bool, ...] = ()             # fixed routed-ACK losses (cycled), instead of p_ack
    _acks_sent: int = 0
    log: list[dict] = field(default_factory=list)

    def flood(self, scope: str | None) -> tuple[bool, int | None]:
        """(a repeat is heard by the tag, hops to the nearest bridge or None)."""
        frontier = {r for r, rep in self.repeaters.items() if rep.hears_tag and rep.forwards(scope)}
        repeated = bool(frontier)
        best: int | None = 0 if self.bridge_hears_tag else None
        seen, hop = set(frontier), 1
        while frontier:
            for b, heard in self.bridges.items():
                if heard & frontier and (best is None or hop < best):
                    best = hop
            nxt = {r for r, rep in self.repeaters.items() if r not in seen and rep.forwards(scope)
                   and any(frozenset((r, f)) in self.links for f in frontier)}
            seen |= nxt
            frontier, hop = nxt, hop + 1
        return repeated, best

    def acks(self, cfg: ProtoConfig, hops: int | None) -> bool:
        """The bridge answers a flood it heard over `hops` and the ACK reaches the tag."""
        if hops is None or not self.app_online or hops > cfg.ack_max_hops:
            return False
        if hops == 0:
            return True
        if self.ack_pattern:
            self._acks_sent += 1
            return self.ack_pattern[(self._acks_sent - 1) % len(self.ack_pattern)]
        return self.p_ack >= 1.0 or self.rng.random() < self.p_ack


@dataclass
class TagRun:
    lad: Ladder = field(default_factory=Ladder)
    floods: int = 0
    copies10: int = 0
    unscoped_times: list[int] = field(default_factory=list)
    delivered_at: list[int] = field(default_factory=list)   # report times that reached a bridge
    acked_at: list[int] = field(default_factory=list)


def report(cfg: ProtoConfig, w: LadderWorld, run: TagRun, now: int, important: bool = True,
           lost: bool = False) -> None:
    """One report that floods (a FAR tag): copy 0 at the ladder's level, copy 10 after 12 s without
    evidence. The link layer gates `important` with quiet (except in LOST)."""
    rules = cfg.ladder_rules
    n = len(w.levels)
    lad = run.lad
    lad.gap = UNSCOPED_GAP_S if rules == FINAL else DAY_S
    lvl = level_next(lad, n, now, rules)
    probe = lad.probe
    copies = [(lvl, now)]
    rep0, hops0 = w.flood(w.levels[lvl])
    if w.levels[lvl] is None:
        run.unscoped_times.append(now)
        lad.last_unscoped = now                       # lt_link_on_flood_sent(unscoped)
    acked = w.acks(cfg, hops0)
    if acked:
        on_ack(lad, routed=hops0 > 0, rules=rules)
    evidence = acked or (not cfg.ladder_ack_evidence and rep0)
    gate_quiet = rules != V0111 and lad.quiet and not lost
    t10 = now + WIDE_AFTER_S
    wide = after_flood(lad, n, evidence, important and not gate_quiet, t10, rules)
    got = hops0 is not None
    if wide is not None:
        copies.append((wide, t10))
        run.copies10 += 1
        if w.levels[wide] is None:
            run.unscoped_times.append(t10)
            lad.last_unscoped = t10                   # lt_link_on_flood_result
        _, hops10 = w.flood(w.levels[wide])
        if hops10 is not None:
            got = True
            if w.acks(cfg, hops10):
                on_ack(lad, routed=hops10 > 0, rules=rules)
                if hops10 > 0:
                    answer(lad, lvl, wide, t10 + 2, rules)
                acked = True
    run.floods += 1
    if got:
        run.delivered_at.append(now)
    if acked:
        run.acked_at.append(now)
    w.log.append({"t": now, "copies": [(w.levels[l], t) for l, t in copies], "repeated": rep0,
                  "delivered": got, "acked": acked, "probe": probe, "lvl_next": lad.lvl,
                  "quiet": lad.quiet, "proven": lad.proven, "probe_bk": lad.probe_bk, "rounds": lad.rounds})


def _inv_unscoped(run: TagRun) -> list[InvariantViolation]:
    out = []
    ts = sorted(run.unscoped_times)
    for a, b in zip(ts, ts[1:]):
        if b - a < UNSCOPED_GAP_S:
            out.append(InvariantViolation("INV_UNSCOPED_24H", b, "two unscoped floods within 24 h - 10 min",
                                          f"at {a} s and {b} s"))
    return out


def _inv_delivery(w: LadderWorld, run: TagRun, within: int, what: str) -> list[InvariantViolation]:
    """A report reaches a bridge within `within` floods when some level reaches one."""
    first = min(range(len(w.log)), key=lambda i: (not w.log[i]["delivered"], i)) if w.log else 0
    if not w.log or not w.log[first]["delivered"] or first >= within:
        return [InvariantViolation("INV_LADDER_REACHES", w.log[-1]["t"] if w.log else 0,
                                   f"{what}: no report reached a bridge within {within} floods",
                                   str([(e["copies"], e["delivered"]) for e in w.log[:within]]))]
    return []


def _result(name: str, desc: str, violations: list[InvariantViolation], run: TagRun):
    from .checker import ScenarioResult
    return ScenarioResult(name, desc, violations, None, run.floods + run.copies10, 0, 0, 0)


def _kosice_world() -> LadderWorld:
    """Košice: the local repeaters carry sk-ke, sk-vychod and sk; no bridge in the east. A chain of `sk`
    repeaters (3 hops) leads to a Bratislava bridge; the macro-region does not cross the country."""
    reps = {
        "ke1": Repeater("ke1", frozenset({"sk", "sk-vychod", "sk-ke"}), hears_tag=True),
        "ke2": Repeater("ke2", frozenset({"sk", "sk-vychod", "sk-ke"}), hears_tag=True),
        "bb1": Repeater("bb1", frozenset({"sk", "sk-stred", "sk-bb"})),
        "ba1": Repeater("ba1", frozenset({"sk", "sk-zapad", "sk-ba"})),
    }
    links = {frozenset(p) for p in (("ke1", "ke2"), ("ke2", "bb1"), ("bb1", "ba1"))}
    return LadderWorld(["sk-ke", "sk-vychod", "sk", None], reps, links, {"ba": {"ba1"}})


def s22_kosice_bridge_only_on_country(cfg: ProtoConfig):
    """Košice: sk-ke and sk-vychod are repeated locally but reach no bridge; only sk (or unscoped) does.
    With a repeat as evidence the tag stays on sk-ke for ever; with ACK evidence it reaches sk on the
    second report at the latest (copy 10 of the first)."""
    w = _kosice_world()
    run = TagRun()
    for i in range(6):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_delivery(w, run, 2, "Košice") + _inv_unscoped(run)
    return _result("S22_kosice_bridge_only_on_country",
                   "Repeated narrow scopes reach no bridge; the ladder must still reach sk", v, run)


def s23_no_bridge_cycles(cfg: ProtoConfig):
    """No bridge anywhere, 3 days of TRACK at 30 min: the scoped levels cycle, unscoped at most once in
    24 h, never more than one copy 10 per report."""
    w = _kosice_world()
    w.bridges = {}
    run = TagRun()
    for i in range(3 * 48):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_unscoped(run)
    if run.copies10 > run.floods:
        v.append(InvariantViolation("INV_COPY10_BOUND", 0, "more copies 10 than reports", f"{run.copies10}"))
    scoped = [s for s in w.levels if s is not None]
    used = {c[0] for e in w.log[:len(scoped)] for c in e["copies"]}
    if not set(scoped) <= used:
        v.append(InvariantViolation("INV_LADDER_COVERS", 0, "a scoped level was not tried in one cycle",
                                    f"used {sorted(map(str, used))}"))
    return _result("S23_no_bridge_cycles", "No bridge: scoped levels cycle, unscoped once in 24 h", v, run)


def s24_routed_ack_keeps_level(cfg: ProtoConfig):
    """The bridge is 2 hops away on sk only: after the first routed ACK every later report goes straight
    to sk with no copy 10."""
    w = _kosice_world()
    w.links.discard(frozenset(("bb1", "ba1")))
    w.bridges = {"bb": {"bb1"}}          # ke2 -> bb1 -> bridge: 2 hops, on sk
    w.repeaters["bb1"] = Repeater("bb1", frozenset({"sk"}))
    run = TagRun()
    for i in range(6):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_delivery(w, run, 2, "routed ACK") + _inv_unscoped(run)
    late = [e for e in w.log[2:] if len(e["copies"]) > 1 or not e["acked"]]
    if late:
        v.append(InvariantViolation("INV_LEVEL_KEPT", late[0]["t"], "the level that got an ACK was not kept",
                                    str(late[0])))
    return _result("S24_routed_ack_keeps_level", "A routed ACK keeps the level: later reports need no copy 10",
                   v, run)


def s25_near_bridge_narrowest(cfg: ProtoConfig):
    """A bridge hears the tag directly: every report stays at the narrowest level."""
    w = _kosice_world()
    w.bridge_hears_tag = True
    run = TagRun()
    for i in range(4):
        report(cfg, w, run, 1000 + i * 1800)
    v = []
    if run.copies10 or any(e["copies"][0][0] != w.levels[0] for e in w.log):
        v.append(InvariantViolation("INV_NEAR_NARROW", 0, "a tag next to a bridge widened", str(w.log)))
    return _result("S25_near_bridge_narrowest", "Near ACK: the narrowest level, no copy 10", v, run)


def s26_wildcard_denied(cfg: ProtoConfig):
    """A mesh that denies unscoped floods (`region denyf *`, as some German meshes want): the bridge is
    reachable on the country scope only; the ladder must find it without relying on unscoped."""
    w = _kosice_world()
    for r in w.repeaters.values():
        r.wildcard_flood = False
    w.links.discard(frozenset(("bb1", "ba1")))
    w.bridges = {"bb": {"bb1"}}
    run = TagRun()
    for i in range(4):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_delivery(w, run, 2, "wildcard denied") + _inv_unscoped(run)
    return _result("S26_wildcard_denied", "Unscoped floods denied: the ladder still reaches the country scope",
                   v, run)


def s27_flat_country_wildcard_denied(cfg: ProtoConfig):
    """A country with one flat region (Hungary `hu`, Switzerland `ch`; 0.11.1 country scopes) whose
    repeaters deny unscoped floods (meshcore.ch): the levels are [country, unscoped]. The bridge is 3 hops
    away on the country scope (no ACK before 0.11.2; since then a routed ACK over 3 repeaters). Every
    report must still reach it, unscoped at most once in 24 h, and copy 10 (the only possible widening)
    at most once in 24 h.

    Part B (review F12.3): the same country with nobody answering (the owner's phone off for 3 days; the
    bridge still hears and publishes every report). This is the no-ACK, quiet path of a 2-level
    wildcard-denied country: every report must still arrive, so copy 0 never goes out unscoped."""
    def world() -> LadderWorld:
        reps = {
            "c1": Repeater("c1", frozenset({"ch"}), wildcard_flood=False, hears_tag=True),
            "c2": Repeater("c2", frozenset({"ch"}), wildcard_flood=False),
            "c3": Repeater("c3", frozenset({"ch"}), wildcard_flood=False),
        }
        links = {frozenset(p) for p in (("c1", "c2"), ("c2", "c3"))}
        return LadderWorld(["ch", None], reps, links, {"zh": {"c3"}})

    days = 3
    v: list[InvariantViolation] = []
    runs = []
    for part, online in (("A", True), ("B", False)):
        w = world()
        w.app_online = online
        run = TagRun()
        for i in range(days * 48):
            report(cfg, w, run, 1000 + i * 1800)
        v += _inv_unscoped(run)
        if len(run.delivered_at) != run.floods:
            lost = [e for e in w.log if not e["delivered"]]
            v.append(InvariantViolation("INV_LADDER_REACHES", lost[0]["t"],
                                        f"part {part}: a report did not reach the bridge",
                                        f"{run.floods - len(run.delivered_at)} of {run.floods} lost, first {lost[0]}"))
        if run.copies10 > days + 1:
            v.append(InvariantViolation("INV_COPY10_BOUND", 0, f"part {part}: copy 10 more than once in 24 h",
                                        f"{run.copies10}"))
        if not online and run.acked_at:
            v.append(InvariantViolation("INV_SCENARIO", 0, "part B got an ACK", ""))
        runs.append(run)
    runs[0].floods += runs[1].floods
    runs[0].copies10 += runs[1].copies10
    return _result("S27_flat_country_wildcard_denied",
                   "One country region, unscoped denied, bridge 3 hops away (A) or nobody answering (B): "
                   "every report arrives", v, runs[0])


def s28_area_change_resets_ladder(cfg: ProtoConfig):
    """Tag widens to `sk` in Košice, then enters `sk-ba` where a local bridge is reachable on `sk-ba`
    (2 hops). The kraj/area change resets the ladder immediately to level 0 (`sk-ba`), so the tag does
    not keep flooding `sk`."""
    w_ke = _kosice_world()
    run = TagRun()
    # Widen in Košice to sk (report 1 tries sk-ke then copy 10 sk-vychod; report 2 tries sk-vychod then sk)
    report(cfg, w_ke, run, 1000)
    report(cfg, w_ke, run, 2800)
    # Move to Bratislava (area/kraj changed -> reset to 0)
    on_area_change(run.lad, cfg.ladder_rules)
    reps_ba = {
        "ba1": Repeater("ba1", frozenset({"sk", "sk-zapad", "sk-ba"}), hears_tag=True),
        "ba2": Repeater("ba2", frozenset({"sk", "sk-zapad", "sk-ba"})),
    }
    w_ba = LadderWorld(["sk-ba", "sk-zapad", "sk", None], reps_ba, {frozenset(("ba1", "ba2"))}, {"ba": {"ba2"}})
    report(cfg, w_ba, run, 4600)
    v = _inv_unscoped(run)
    if w_ba.log[0]["copies"][0][0] != "sk-ba" or len(w_ba.log[0]["copies"]) != 1 or not w_ba.log[0]["acked"]:
        v.append(InvariantViolation("INV_AREA_RESET", 4600,
                                    "area/kraj change did not reset the ladder to the narrowest scope",
                                    str(w_ba.log[0])))
    return _result("S28_area_change_resets_ladder",
                   "Entering a new kraj resets the ladder to level 0 immediately", v, run)


def s29_r29_hold_flood_repeat_vs_silent(cfg: ProtoConfig):
    """R29 (PROTOCOL 2.7): a `hold` flood that is neither ACKed nor heard repeated sets `again=True`
    (one extra flood at the next report). When a nearby repeater DOES repeat it without an ACK, R29
    does NOT set `again`, while the 0.11.1 ladder still widens to find a bridge on a wider scope."""
    from libretag import link as L
    from libretag.lt2 import Mode

    v: list[InvariantViolation] = []
    run = TagRun()
    # Part A: silent hold flood (no repeat, no ACK) -> again=True
    s_a = L.LinkState()
    in_a = L.LinkIn(now_s=1000, mode=Mode.IDLE, has_fix=True, lat_e7=487000000, lon_e7=212500000, acc_m=5)
    L.on_ack(s_a, in_a, L.Ack(hold=4))
    in_hold = L.LinkIn(now_s=1000 + 12 * 3600, mode=Mode.IDLE, has_fix=True, lat_e7=487000000, lon_e7=212500000, acc_m=5)
    o_hold = L.decide(s_a, in_hold)
    L.on_flood_sent(s_a, in_hold, o_hold)
    L.on_flood_result(s_a, in_hold, 4, evidence=False, o=o_hold, repeated=False)
    if not s_a.again:
        v.append(InvariantViolation("INV_R29_AGAIN", in_hold.now_s,
                                    "silent hold flood (no repeat, no ACK) did not arm R29 again", str(s_a)))
    # Part B: repeated hold flood without ACK -> R29 again stays False, ladder widens in 0.11.1
    s_b = L.LinkState()
    L.on_ack(s_b, in_a, L.Ack(hold=4))
    o_b = L.decide(s_b, in_hold)
    L.on_flood_sent(s_b, in_hold, o_b)
    ev_b = not cfg.ladder_ack_evidence  # 0.11.0 treated a heard repeat as evidence; 0.11.1 does not
    wide_b = L.on_flood_result(s_b, in_hold, 4, evidence=ev_b, o=o_b, repeated=True)
    if s_b.again:
        v.append(InvariantViolation("INV_R29_REPEAT_STOPS_AGAIN", in_hold.now_s,
                                    "repeated hold flood wrongly armed R29 again", str(s_b)))
    if wide_b != 1 or s_b.lad.lvl != 1:
        v.append(InvariantViolation("INV_LADDER_WIDENS_ON_REPEAT", in_hold.now_s,
                                    "repeated hold flood without ACK failed to widen the ladder",
                                    f"wide={wide_b} lvl={s_b.lad.lvl}"))
    run.floods = 2
    run.copies10 = 1 if wide_b is not None else 0
    return _result("S29_r29_hold_flood_repeat_vs_silent",
                   "R29: repeat stops extra hold flood but still widens the 0.11.1 ladder", v, run)


def s30_reboot_ladder_persistence(cfg: ProtoConfig):
    """Reboot: the ladder's RAM (and the unscoped allowance) is lost, cfg.lvl is kept.
    1. After an unscoped copy 10 spends the allowance, rebooting 5 min later must not send copy 0
       unscoped on boot (cfg.lvl saves 0 instead of an already-spent unscoped level).
    2. Rebooting in the same kraj at a scoped level (`sk`, lvl 2) keeps lvl 2, but not as proven: the
       first unanswered flood after boot climbs on. Time does not reset it (that check is S35/S36).
    3. After a reset loop (boot_resets > 1) the allowance counts as spent: a tag crashing and rebooting
       never floods unscoped more than once in 24 h - 10 min. (A clean reboot frees it.)
    4. A reboot while a probe is in flight keeps the proven level (`back`), not the probed one."""
    rules = cfg.ladder_rules
    w = _kosice_world()
    w.bridges = {}
    run = TagRun()
    # Part 1: reach country -> copy 10 unscoped, then reboot 5 min later
    run.lad = Ladder(lvl=2, widened_at=1000, last_unscoped=None)
    report(cfg, w, run, 2000)  # copy 0 at sk (2), copy 10 at unscoped (3) -> unscoped_times=[2012]
    on_reboot(run.lad, len(w.levels), 2300, rules)
    report(cfg, w, run, 2330)  # boot report 30 s after reboot
    v = _inv_unscoped(run)
    if w.log[-1]["copies"][0][0] is None:
        v.append(InvariantViolation("INV_REBOOT_UNSCOPED", 2330,
                                    "boot report fired a second unscoped flood after reboot", str(w.log[-1])))
    # Part 2: reboot at scoped level 2 (sk) in same kraj -> kept on boot, not proven
    lad2 = Ladder(lvl=2, widened_at=1000, proven=True, last_unscoped=None)
    on_reboot(lad2, 4, 5000, rules)
    if level_next(lad2, 4, 5030, rules) != 2:
        v.append(InvariantViolation("INV_REBOOT_KEEP_SCOPED", 5030,
                                    "reboot in the same kraj lost persisted scoped level 2", str(lad2)))
    after_flood(lad2, 4, False, False, 5042, rules)
    if lad2.lvl == 2:
        v.append(InvariantViolation("INV_REBOOT_NOT_PROVEN", 5042,
                                    "an unanswered flood after reboot kept the level as if proven", str(lad2)))
    # Part 3: a reset loop right after an unscoped copy 10, then a day of TRACK reports, no bridge
    w3 = _kosice_world()
    w3.bridges = {}
    run3 = TagRun()
    run3.lad = Ladder(lvl=2, widened_at=1000)
    report(cfg, w3, run3, 2000)
    on_reboot(run3.lad, len(w3.levels), 2300, rules, reset_loop=True)
    for i in range(48):
        report(cfg, w3, run3, 2330 + i * 1800)
    v += [InvariantViolation(x.invariant, x.t_s, "after a reset loop: " + x.summary, x.detail)
          for x in _inv_unscoped(run3)]
    # Part 4: reboot with a probe of sk-vychod in flight (proven at sk)
    lad4 = Ladder(lvl=1, widened_at=1000, proven=True, probe=True, back=2)
    on_reboot(lad4, 4, 5000, rules)
    if rules in (FINAL, REVIEW1) and lad4.lvl != 2:
        v.append(InvariantViolation("INV_REBOOT_PROBE_BACK", 5000, "a reboot during a probe saved the probed level",
                                    str(lad4)))
    run.floods += run3.floods
    run.copies10 += run3.copies10
    return _result("S30_reboot_ladder_persistence",
                   "Reboot: no unscoped copy 0, scoped level kept but not proven, reset loop spends the "
                   "allowance, a probe keeps its proven level", v, run)


def s31_late_routed_ack_keeps_copy0_level(cfg: ProtoConfig):
    """Late routed ACK after 12 s (patch 0079): copy 0 goes out at `sk` (lvl 2) while unscoped is
    disallowed (already used today). At t + 12 s no ACK has arrived yet, so after_flood wraps lvl to 0
    without sending copy 10. At t + 14 s (still in the 60 s listen window) the routed ACK for copy 0
    arrives: the tag must restore lvl = 2 (`sk`) instead of keeping the wrapped 0."""
    w = _kosice_world()
    w.links.discard(frozenset(("bb1", "ba1")))
    w.bridges = {"bb": {"bb1"}}  # 2 hops on sk
    run = TagRun()
    run.lad = Ladder(lvl=2, widened_at=1000, last_unscoped=1000)  # unscoped already spent today
    rules = cfg.ladder_rules
    now = 2000
    lvl0 = level_next(run.lad, len(w.levels), now, rules)
    wide = after_flood(run.lad, len(w.levels), False, True, now + WIDE_AFTER_S, rules)
    # No copy 10 went out (wide is None), and lad.lvl wrapped to 0. Now routed ACK for copy 0 arrives at +14 s:
    on_ack(run.lad, True, rules)
    answer(run.lad, lvl0, wide, now + 14, rules)
    # Next report must start at sk (lvl 2) and get ACKed on copy 0 with no copy 10
    report(cfg, w, run, now + 1800)
    v = _inv_unscoped(run)
    if lvl0 != 2 or wide is not None or w.log[-1]["copies"][0][0] != "sk" or len(w.log[-1]["copies"]) != 1:
        v.append(InvariantViolation("INV_LATE_ROUTED_ACK_LVL", now + 1800,
                                    "late routed ACK after 12 s wrap did not keep copy 0's level sk",
                                    f"lvl0={lvl0} wide={wide} next={w.log[-1]}"))
    return _result("S31_late_routed_ack_keeps_copy0_level",
                   "Late routed ACK after 12 s wrap restores copy 0's level", v, run)


def s32_border_copy1_with_flood(cfg: ProtoConfig):
    """Copy 1 (border / previous network, PROTOCOL 2.7): sent only together with flood copy 0 (never
    with copy 10 or a zero-hop hello), does not double-advance the ladder, and delivers across the
    neighbouring network when the home network has no bridge."""
    w_home = _kosice_world()
    w_home.bridges = {}
    reps_alt = {"at1": Repeater("at1", frozenset({"at"}), hears_tag=True)}
    w_alt = LadderWorld(["at", None], reps_alt, set(), {"wien": {"at1"}})
    run = TagRun()
    now = 1000
    # Copy 0 floods on home network (no bridge); copy 1 floods simultaneously on alt network (country scope)
    rules = cfg.ladder_rules
    lvl0 = level_next(run.lad, len(w_home.levels), now, rules)
    rep0, hops0 = w_home.flood(w_home.levels[lvl0])
    _, hops1 = w_alt.flood("at")  # copy 1 on alt network
    acked = hops0 is not None and hops0 <= cfg.ack_max_hops
    evidence = acked or (not cfg.ladder_ack_evidence and rep0)
    wide = after_flood(run.lad, len(w_home.levels), evidence, True, now + WIDE_AFTER_S, rules)
    run.floods += 2  # copy 0 + copy 1
    if wide is not None:
        run.copies10 += 1  # copy 10 on home network ONLY (no second copy 1)
    v = _inv_unscoped(run)
    if hops1 is None:
        v.append(InvariantViolation("INV_COPY1_DELIVERS", now, "copy 1 did not reach border bridge", ""))
    # Ladder advanced at most once (not twice for copy 0 + copy 1)
    if run.lad.lvl > 1:
        v.append(InvariantViolation("INV_COPY1_NO_DOUBLE_STEP", now,
                                    "copy 1 double-advanced the home ladder", f"lvl={run.lad.lvl}"))
    return _result("S32_border_copy1_with_flood",
                   "Border copy 1 rides with copy 0 only, delivers on alt net without double-stepping ladder", v, run)


LADDER_SCENARIOS = [s22_kosice_bridge_only_on_country, s23_no_bridge_cycles, s24_routed_ack_keeps_level,
                    s25_near_bridge_narrowest, s26_wildcard_denied, s27_flat_country_wildcard_denied,
                    s28_area_change_resets_ladder, s29_r29_hold_flood_repeat_vs_silent,
                    s30_reboot_ladder_persistence, s31_late_routed_ack_keeps_copy0_level,
                    s32_border_copy1_with_flood]


def s33_kosice_3hop_ack_settles(cfg: ProtoConfig):
    """Košice, the bridge 3 hops away on sk (0.11.2: a routed ACK comes back over 3 repeaters). The ladder
    finds sk and stays there: from the third report on, one copy per report at sk, every one ACKed."""
    w = _kosice_world()
    run = TagRun()
    for i in range(8):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_delivery(w, run, 2, "Košice 3 hops") + _inv_unscoped(run)
    late = [e for e in w.log[3:] if len(e["copies"]) > 1 or e["copies"][0][0] != "sk" or not e["acked"]]
    if late:
        v.append(InvariantViolation("INV_LADDER_SETTLES", late[0]["t"], "the ladder did not settle on sk",
                                    str(late[0])))
    return _result("S33_kosice_3hop_ack_settles", "Bridge 3 hops away on sk: an ACK settles the ladder", v, run)


def s34_no_answer_goes_quiet(cfg: ProtoConfig):
    """Nobody answers (no bridge, or the owner's phone off for days): copy 10 stops after two unanswered
    rounds from level 0 in a row (LT_QUIET_ROUNDS), the ladder still steps through every scoped level,
    unscoped at most once per 24 h - 10 min, and only as copy 10. LOST keeps copy 10.

    Premise (final 0.11.2): a booted tag at level 0 has from0 = true, and climbing off level 0 counts as
    a climb from it, so the first two rounds count; quiet comes at the end of the second round. Each
    round ends with an unscoped copy 10 when the allowance is free, whatever quiet. So: at most
    2 (n - 1) copies 10 in the first two rounds, then only the daily unscoped one."""
    w = _kosice_world()
    w.app_online = False
    run = TagRun()
    days = 3
    for i in range(days * 48):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_unscoped(run)
    n = len(w.levels)
    head = 2 * (n - 1)
    tail10 = [c for e in w.log[head:] for c in e["copies"][1:]]
    if run.copies10 > head + days or any(c[0] is not None for c in tail10) or (
            cfg.ladder_rules != V0111 and not w.log[-1]["quiet"]):
        v.append(InvariantViolation("INV_QUIET", 0, "copy 10 kept going after a whole unanswered climb from level 0",
                                    f"{run.copies10} copies 10 in {run.floods} reports; after report {head}: "
                                    f"{[c[0] for c in tail10][:8]}"))
    scoped = [s for s in w.levels if s is not None]
    for start in (48, 96):
        used = {c[0] for e in w.log[start:start + len(scoped) + 1] for c in e["copies"]}
        if not set(scoped) <= used:
            v.append(InvariantViolation("INV_LADDER_COVERS", w.log[start]["t"], "quiet: a scoped level was skipped",
                                        f"used {sorted(map(str, used))}"))
    w2 = _kosice_world()
    w2.app_online = False
    run2 = TagRun()
    for i in range(20):
        report(cfg, w2, run2, 1000 + i * 120, lost=True)
    if run2.copies10 < 10:
        v.append(InvariantViolation("INV_LOST_WIDE", 0, "LOST lost its copy 10", f"{run2.copies10}"))
    return _result("S34_no_answer_goes_quiet", "Nobody answers: copy 10 stops after one cycle, except in LOST",
                   v, run)


LADDER_SCENARIOS += [s33_kosice_3hop_ack_settles, s34_no_answer_goes_quiet]


# ------------------------------------------------------------------ 0.11.2 after the review (F1, F6, F12)

HEARTBEAT_S = DAY_S + 20          # IDLE heartbeat / 24 h no-fix backoff: the wake-up grid plus a GPS search


def _kosice_sk_only() -> LadderWorld:
    """Košice with the bridge reachable on sk only: 3 hops (ke2 -> bb1 -> ba1), repeaters deny `*`."""
    w = _kosice_world()
    for r in w.repeaters.values():
        r.wildcard_flood = False
    return w


def s35_idle_heartbeat_four_levels(cfg: ProtoConfig):
    """Review F1: a standing IDLE FAR tag in Košice [sk-ke, sk-vychod, sk, unscoped] sends only its daily
    heartbeat (every 24 h + 20 s, not important: no copy 10), and the bridge is on sk only (3 hops). The
    0.11.1 ladder reset to level 0 24 h after the last widening, i.e. before every heartbeat, so it never
    got past sk-vychod. 0.11.2: time never resets an unproven climb; the tag reaches sk on the third
    heartbeat and stays (the 24 h probe of sk-vychod fails and copy 10 at sk still delivers)."""
    w = _kosice_sk_only()
    run = TagRun()
    days = 30
    for i in range(days):
        report(cfg, w, run, 1000 + i * HEARTBEAT_S, important=False)
    v = _inv_unscoped(run)
    late = [e for e in w.log[2:] if not e["delivered"]]
    if late:
        v.append(InvariantViolation("INV_HEARTBEAT_DELIVERED", late[0]["t"],
                                    f"{len(late)} of {days - 2} heartbeats from day 2 on did not reach the bridge",
                                    str([e["copies"] for e in w.log[:5]])))
    unsettled = [e for e in w.log[2:] if not any(c[0] == "sk" for c in e["copies"])]
    if unsettled:
        v.append(InvariantViolation("INV_LADDER_SETTLES", unsettled[0]["t"], "the ladder did not settle on sk",
                                    str(unsettled[0])))
    return _result("S35_idle_heartbeat_four_levels",
                   "24 h heartbeats in 4-level Košice: the ladder settles on sk and delivers", v, run)


def s36_indoor_nofix_backoff(cfg: ProtoConfig):
    """Review F1: an indoor FAR tag without a fix floods at its 24 h no-fix backoff (not important: no
    copy 10) in a subregion country [cz-jm, cz, unscoped] with the bridge 2 hops away on cz. The 0.11.1
    ladder reset to level 0 before every flood and never left it. 0.11.2: the second flood goes at cz."""
    reps = {
        "b1": Repeater("b1", frozenset({"cz", "cz-jm"}), hears_tag=True),
        "o1": Repeater("o1", frozenset({"cz", "cz-sm"})),
    }
    w = LadderWorld(["cz-jm", "cz", None], reps, {frozenset(("b1", "o1"))}, {"ostrava": {"o1"}})
    run = TagRun()
    for i in range(10):
        report(cfg, w, run, 1000 + i * HEARTBEAT_S, important=False)
    v = _inv_unscoped(run)
    if not any(c[0] != "cz-jm" for e in w.log for c in e["copies"]):
        v.append(InvariantViolation("INV_LADDER_LEAVES_0", w.log[-1]["t"], "the ladder never left level 0",
                                    str([e["copies"] for e in w.log[:4]])))
    v += _inv_delivery(w, run, len(w.levels), "no-fix backoff")
    if len(run.delivered_at) < len(w.log) - 1:
        v.append(InvariantViolation("INV_HEARTBEAT_DELIVERED", 0, "no-fix floods lost after the ladder found cz",
                                    f"{len(run.delivered_at)} of {len(w.log)}"))
    return _result("S36_indoor_nofix_backoff",
                   "24 h no-fix backoff: the ladder leaves level 0 and reaches the bridge's level", v, run)


def _at_sk(e: dict) -> bool:
    """Copy 0 at sk, or the 24 h probe of sk-vychod with copy 10 at sk."""
    return e["copies"][0][0] == "sk" or (e["probe"] and e["copies"][1:2] == [("sk", e["t"] + WIDE_AFTER_S)])


def s37_lossy_3hop_ack_keeps_level(cfg: ProtoConfig):
    """Review F6.1: the bridge is 3 hops away on sk (repeaters deny `*`) and routed ACKs get lost on the
    way back. TRACK every 30 min for 100 h.

    Part A, a fixed loss pattern (every third ACK lost, p = 0.67, never two in a row): the proven level
    survives each lost ACK (stay, no copy 10), the tag never leaves sk (except the 24 h probe, whose copy
    10 goes at sk) and never goes quiet, every report arrives. The first 0.11.2 went quiet after one lost
    ACK at the top scoped level.

    Part B, p = 0.65 (seeded, deterministic): one lost ACK after a proven sk keeps sk; quiet never starts
    without a climb from level 0; delivery stays at 85 % or more. Two lost ACKs in a row do climb on, and
    an ACK for copy 10 then only counts as delivered, so the ladder can still go quiet (see README)."""
    v: list[InvariantViolation] = []
    runs = []
    for part, pattern, p in (("A", (True, True, False), 1.0), ("B", (), 0.65)):
        w = _kosice_sk_only()
        w.ack_pattern, w.p_ack, w.rng = pattern, p, random.Random(2026)
        run = TagRun()
        for i in range(200):
            report(cfg, w, run, 1000 + i * 1800)
        runs.append(run)
        v += _inv_unscoped(run)
        first = next((i for i, e in enumerate(w.log) if e["acked"]), None)
        if first is None or first > 2:
            v.append(InvariantViolation("INV_LADDER_SETTLES", 0, f"part {part}: no ACK at sk within 3 reports",
                                        str([e["copies"] for e in w.log[:4]])))
            continue
        log = w.log[first:]
        for a, b, c in zip(log, log[1:], log[2:]):
            # a ACKed and proven, b at sk unanswered (one miss): c still goes at sk
            if a["acked"] and a["proven"] and b["copies"][0][0] == "sk" and not b["acked"] and not _at_sk(c):
                v.append(InvariantViolation("INV_ONE_MISS_KEEPS", c["t"], f"part {part}: one lost ACK moved "
                                            "the ladder off sk", f"{b} -> {c}"))
                break
        for i in range(1, len(log)):
            if log[i]["quiet"] and not log[i - 1]["quiet"]:
                since = next((j for j in range(i - 1, -1, -1) if log[j]["proven"]), -1)
                if not any(e["copies"][0][0] == "sk-ke" for e in log[since + 1:i + 1]):
                    v.append(InvariantViolation("INV_QUIET_NEEDS_CLIMB_FROM_0", log[i]["t"],
                                                f"part {part}: quiet started without a climb from level 0",
                                                f"{log[since] if since >= 0 else None} -> {log[i]}"))
                    break
        rate = len(run.delivered_at) / run.floods
        if part == "A":
            bad = next((e for e in log[1:] if e["quiet"] or not _at_sk(e) or not e["delivered"]), None)
            if bad is not None:
                v.append(InvariantViolation("INV_LEVEL_KEPT", bad["t"] if bad else 0, "part A: a lost ACK (never two "
                                            "in a row) moved the ladder off sk or made it quiet",
                                            f"delivery {rate:.1%}, first {bad}"))
        elif rate < 0.85:
            v.append(InvariantViolation("INV_DELIVERY", 0, "part B: delivery under 85 % on a lossy 3-hop link",
                                        f"{rate:.1%} ({len(run.delivered_at)}/{run.floods}), {run.copies10} copies 10"))
    if len(runs) == 2:
        runs[0].floods += runs[1].floods
        runs[0].copies10 += runs[1].copies10
    return _result("S37_lossy_3hop_ack_keeps_level", "Lossy 3-hop ACK: a proven level survives one lost ACK, "
                   "no quiet from a proven level", v, runs[0])


def s38_quiet_flat_country_copy0_scoped(cfg: ProtoConfig):
    """Review F6.3: a 2-level country [ch, unscoped] whose repeaters deny `*`; the bridge hears ch over 4
    repeaters (no ACK). The ladder goes quiet; once 24 h have passed since its last unscoped flood, the
    first 0.11.2 moved to unscoped without copy 10 and sent the next copy 0 unscoped, which no repeater
    forwards: one lost report a day. 0.11.2: a quiet ladder probes unscoped only as copy 10."""
    reps = {f"c{i}": Repeater(f"c{i}", frozenset({"ch"}), wildcard_flood=False, hears_tag=i == 1) for i in range(1, 5)}
    links = {frozenset((f"c{i}", f"c{i + 1}")) for i in range(1, 4)}
    w = LadderWorld(["ch", None], reps, links, {"be": {"c4"}})
    run = TagRun()
    days = 4
    for i in range(days * 48):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_unscoped(run)
    bad = [e for e in w.log if e["copies"][0][0] is None]
    if bad:
        v.append(InvariantViolation("INV_QUIET_COPY0_SCOPED", bad[0]["t"], "copy 0 went out unscoped",
                                    f"{len(bad)} times, first {bad[0]}"))
    if len(run.delivered_at) != run.floods:
        v.append(InvariantViolation("INV_LADDER_REACHES", 0, "a report did not reach the bridge",
                                    f"{run.floods - len(run.delivered_at)} of {run.floods} lost"))
    if run.copies10 > days + 1:
        v.append(InvariantViolation("INV_COPY10_BOUND", 0, "copy 10 more than once in 24 h", f"{run.copies10}"))
    return _result("S38_quiet_flat_country_copy0_scoped",
                   "Quiet 2-level wildcard-denied country: copy 0 never unscoped, every report arrives", v, run)


def s39_probe_narrower(cfg: ProtoConfig):
    """The 24 h probe. Košice, bridge on sk only (3 hops).

    Part A, daily heartbeats (24 h + 20 s, not important: no copy 10 on a plain climb): once sk is
    proven, the first flood 24 h later probes sk-vychod; it fails and copy 10 goes at sk anyway (whatever
    `important`), so the report arrives. The daily ACKs at sk do not restart the probe clock (it runs
    from when the level was first proven or last probed), so the next probes come after 48 h and 96 h.
    Part B: a bridge then appears behind a sk-vychod-only repeater; the next probe (7 days later, 192 h
    capped) is answered and the tag adopts sk-vychod with the back-off cleared; the probe of sk-ke 24 h
    after that fails back to sk-vychod with copy 10.
    Part C, TRACK every 30 min with every report ACKed at sk: the probe still comes 24 h after sk was
    proven, and a sk-vychod bridge that appeared meanwhile is adopted (before the final 0.11.2 every
    ACK restarted the clock and such a tag never probed)."""
    v: list[InvariantViolation] = []
    w = _kosice_sk_only()
    w.repeaters["pv"] = Repeater("pv", frozenset({"sk-vychod"}), wildcard_flood=False)
    run = TagRun()
    t = 1000
    for _ in range(10):
        report(cfg, w, run, t, important=False)
        t += HEARTBEAT_S
    log_a = list(w.log)
    proven = next((e for e in log_a if e["acked"]), None)
    probes = [e for e in log_a if e["probe"]]
    if proven is None or not probes:
        v.append(InvariantViolation("INV_PROBE", 0, "part A: no proven level or no probe in 10 days",
                                    f"proven={proven} {[e['copies'] for e in log_a[:4]]}"))
        return _result("S39_probe_narrower", "24 h probe of the narrower level", v, run)
    p1 = probes[0]
    if p1["t"] - proven["t"] != HEARTBEAT_S or p1["copies"] != [("sk-vychod", p1["t"]),
                                                               ("sk", p1["t"] + WIDE_AFTER_S)]:
        v.append(InvariantViolation("INV_PROBE", p1["t"], "part A: the first flood 24 h after sk was proven "
                                    "is not a probe of sk-vychod with copy 10 at sk", f"proven at {proven['t']}: {p1}"))
    if any(not e["delivered"] for e in log_a if e["t"] > proven["t"]):
        v.append(InvariantViolation("INV_PROBE_DELIVERS", 0, "part A: a report after sk was proven did not arrive",
                                    str([e["copies"] for e in log_a])))
    gaps = [b["t"] - a["t"] for a, b in zip(probes, probes[1:])]
    if gaps != [2 * HEARTBEAT_S, 4 * HEARTBEAT_S]:
        v.append(InvariantViolation("INV_PROBE_BACKOFF", 0, "part A: failed probes did not back off 48 h, 96 h",
                                    f"probe gaps {gaps}"))
    w.links.add(frozenset(("ke2", "pv")))
    w.bridges["pv"] = {"pv"}
    w.log.clear()
    for _ in range(9):
        report(cfg, w, run, t, important=False)
        t += HEARTBEAT_S
    adopted = next((i for i, e in enumerate(w.log) if e["probe"] and e["acked"]
                    and e["copies"][0][0] == "sk-vychod" and len(e["copies"]) == 1), None)
    if adopted is None or adopted + 2 > len(w.log):
        v.append(InvariantViolation("INV_PROBE_ADOPTS", t, "part B: a working narrower level was not adopted",
                                    str([e for e in w.log if e["probe"]][:3])))
    else:
        nxt = w.log[adopted + 1]
        if w.log[adopted]["t"] - probes[-1]["t"] != 7 * HEARTBEAT_S:
            v.append(InvariantViolation("INV_PROBE_BACKOFF", w.log[adopted]["t"], "part B: the fourth probe did "
                                        "not wait 7 days", f"{probes[-1]['t']} then {w.log[adopted]['t']}"))
        if w.log[adopted]["probe_bk"] != 0 or w.log[adopted]["lvl_next"] != 1:
            v.append(InvariantViolation("INV_PROBE_ADOPTS", nxt["t"], "part B: an answered probe did not prove "
                                        "sk-vychod with the back-off cleared", str(w.log[adopted])))
        if nxt["copies"] != [("sk-ke", nxt["t"]), ("sk-vychod", nxt["t"] + WIDE_AFTER_S)] or not nxt["delivered"]:
            v.append(InvariantViolation("INV_PROBE_FAILS_BACK", nxt["t"], "part B: 24 h later the probe of sk-ke "
                                        "did not fail back to sk-vychod", str(nxt)))
    # Part C: TRACK, ACKed every 30 min
    w = _kosice_sk_only()
    w.repeaters["pv"] = Repeater("pv", frozenset({"sk-vychod"}), wildcard_flood=False)
    run_c = TagRun()
    t = 1000
    for i in range(2 * 48):
        if i == 4:
            w.links.add(frozenset(("ke2", "pv")))
            w.bridges["pv"] = {"pv"}
        report(cfg, w, run_c, t)
        t += 1800
    proven = next((e for e in w.log if e["acked"] and e["proven"]), None)
    probe = next((e for e in w.log if e["probe"]), None)
    if proven is None or probe is None or not probe["acked"] or probe["lvl_next"] != 1 \
            or probe["t"] - proven["t"] > DAY_S + 1800:
        v.append(InvariantViolation("INV_PROBE_ACKED_LEVEL", t, "part C: an ACKed level was not probed within "
                                    "24 h 30 min, or the working narrower level was not adopted",
                                    f"proven={proven} probe={probe}"))
    run.floods += run_c.floods
    run.copies10 += run_c.copies10
    return _result("S39_probe_narrower",
                   "24 h probe: a failed probe delivers via copy 10 at the proven level, a working one is adopted",
                   v, run)


LADDER_SCENARIOS += [s35_idle_heartbeat_four_levels, s36_indoor_nofix_backoff, s37_lossy_3hop_ack_keeps_level,
                     s38_quiet_flat_country_copy0_scoped, s39_probe_narrower]


def _ch_world(hops: int = 4) -> LadderWorld:
    """[ch, *], every repeater denies `*`, the bridge hears ch over `hops` repeaters."""
    reps = {f"c{i}": Repeater(f"c{i}", frozenset({"ch"}), wildcard_flood=False, hears_tag=i == 1)
            for i in range(1, hops + 1)}
    links = {frozenset((f"c{i}", f"c{i + 1}")) for i in range(1, hops)}
    return LadderWorld(["ch", None], reps, links, {"be": {f"c{hops}"}})


def s40_ch_day_after_unscoped_copy10(cfg: ProtoConfig):
    """Copy 0 is never unscoped, also the day after an unscoped copy 10 (final 0.11.2: unscoped is only
    ever a copy 10). [ch, *], repeaters deny `*`, bridge 4 hops away (no ACK); a daily heartbeat (important)
    every 24 h + 20 s, and one every 24 h - 5 min. After the ladder after the first review sent copy 10
    unscoped on day 0, its level was the top; on day 1 the allowance was free again and copy 0 went out
    unscoped, which no Swiss repeater forwards: the day's heartbeat was lost. With a 24 h - 5 min cadence
    the 24 h - 10 min gap also lets the daily unscoped copy 10 go out every day."""
    v: list[InvariantViolation] = []
    runs = []
    for cadence in (HEARTBEAT_S, DAY_S - 300):
        w = _ch_world()
        run = TagRun()
        runs.append(run)
        for i in range(10):
            report(cfg, w, run, 1000 + i * cadence)
        v += _inv_unscoped(run)
        bad = [e for e in w.log if e["copies"][0][0] is None]
        if bad:
            v.append(InvariantViolation("INV_COPY0_SCOPED", bad[0]["t"], f"cadence {cadence} s: copy 0 went out "
                                        "unscoped", f"{len(bad)} times, first {bad[0]}"))
        if len(run.delivered_at) != run.floods:
            lost = next(e for e in w.log if not e["delivered"])
            v.append(InvariantViolation("INV_LADDER_REACHES", lost["t"], f"cadence {cadence} s: a heartbeat did "
                                        "not reach the bridge", str(lost)))
        if cfg.ladder_rules == FINAL and cadence < DAY_S:
            daily = sum(1 for e in w.log if any(c[0] is None for c in e["copies"][1:]))
            if daily != len(w.log):
                v.append(InvariantViolation("INV_UNSCOPED_DAILY", 0, "a heartbeat 24 h - 5 min after the last one "
                                            "did not get its unscoped copy 10", f"{daily} of {len(w.log)}"))
    runs[0].floods += runs[1].floods
    runs[0].copies10 += runs[1].copies10
    return _result("S40_ch_day_after_unscoped_copy10",
                   "[ch, *] daily heartbeats: copy 0 never unscoped the day after an unscoped copy 10", v, runs[0])


def s41_quiet_after_two_rounds(cfg: ProtoConfig):
    """Quiet needs two unanswered rounds from level 0 in a row (LT_QUIET_ROUNDS). Košice, bridge on sk only
    (3 hops), TRACK every 30 min, starting with a fresh climb (an area change).
    Part A: the owner's phone is off for one round (3 reports), then back: the ladder never goes quiet,
    copy 10 keeps going, and the tag settles on sk. (After the first review one round made it quiet.)
    Part B: the phone stays off: the ladder is not quiet after the first round and is quiet after the
    second, and then sends no copy 10 except the daily unscoped one (denied here, so none reaches)."""
    v: list[InvariantViolation] = []
    runs = []
    for part, off in (("A", 3), ("B", 10 ** 6)):
        w = _kosice_sk_only()
        run = TagRun()
        runs.append(run)
        on_area_change(run.lad, cfg.ladder_rules)
        for i in range(24):
            w.app_online = i >= off
            report(cfg, w, run, 1000 + i * 1800)
        v += _inv_unscoped(run)
        if part == "A":
            q = next((e for e in w.log if e["quiet"]), None)
            if q is not None:
                v.append(InvariantViolation("INV_QUIET_TWO_ROUNDS", q["t"], "part A: one unanswered round made "
                                            "the ladder quiet", str(q)))
            if not any(e["acked"] and e["copies"][0][0] == "sk" for e in w.log[off:off + 4]):
                v.append(InvariantViolation("INV_LADDER_SETTLES", 0, "part A: no ACK at sk within 4 reports after "
                                            "the phone came back", str([e["copies"] for e in w.log[off:off + 4]])))
        else:
            if w.log[2]["quiet"] or not w.log[5]["quiet"]:
                v.append(InvariantViolation("INV_QUIET_TWO_ROUNDS", w.log[5]["t"], "part B: quiet not exactly after "
                                            "the second unanswered round",
                                            str([(e["copies"], e["quiet"], e["rounds"]) for e in w.log[:7]])))
            scoped10 = [e for e in w.log[6:] if any(c[0] is not None for c in e["copies"][1:])]
            if scoped10:
                v.append(InvariantViolation("INV_QUIET", scoped10[0]["t"], "part B: a quiet ladder sent a scoped "
                                            "copy 10", str(scoped10[0])))
    runs[0].floods += runs[1].floods
    runs[0].copies10 += runs[1].copies10
    return _result("S41_quiet_after_two_rounds", "Quiet only after two unanswered rounds from level 0", v, runs[0])


LADDER_SCENARIOS += [s40_ch_day_after_unscoped_copy10, s41_quiet_after_two_rounds]


# ------------------------------------------------------------------ conformance with the reference

_FIELDS = ("lvl", "widened_at", "quiet", "proven", "miss", "from0", "probe", "back", "probe_bk", "rounds")


def _state(lad) -> tuple:
    return tuple(getattr(lad, f) for f in _FIELDS)


def _states(n: int):
    """Ladder states for n levels: every lvl, quiet, proven, miss, from0, rounds (0, 1), probe (with every
    back above lvl), a few probe back-offs, and two probe clocks."""
    for lvl, qu, pr, miss, f0, bk, rd in itertools.product(range(n), (False, True), (False, True), (0, 1),
                                                           (False, True), (0, 1, 3), (0, 1)):
        yield Ladder(lvl, 50 if (lvl or pr) else None, qu, pr, miss, f0, False, 0, bk, rd)
        if pr and lvl:
            yield Ladder(lvl, 7, qu, pr, miss, f0, False, 0, bk, rd)
        for back in range(lvl + 1, n):
            yield Ladder(lvl, 50, qu, pr, miss, f0, True, back, bk, rd)


def _mine(st: Ladder, last_unscoped: int | None = None) -> Ladder:
    return Ladder(*_state(st), last_unscoped=last_unscoped)


def _ref(lad: Ladder):
    from libretag import quietmesh as q
    return q.Ladder(*_state(lad))


def _last(uok: bool, now: int, edge: bool = False) -> int | None:
    """last_unscoped such that unscoped is (not) allowed at `now`; `edge`: right at the 24 h - 10 min gap."""
    if uok:
        return now - UNSCOPED_GAP_S if edge else None
    return now - UNSCOPED_GAP_S + 1 if edge else now - 100


def _link(st: Ladder, last: int | None):
    from libretag import link as L
    s = L.LinkState()
    s.lad = _ref(st)
    s.unscoped_ok, s.last_unscoped_s = (False, 0) if last is None else (True, last)
    return s


def conformance() -> list[str]:
    """Exhaustive over small inputs: this model's ladder equals the reference, return value AND post-state
    (lvl, widened_at, quiet, proven, miss, from0, probe, back, probe_bk, rounds):
    - after_flood vs quietmesh.ladder_after_flood, varying the whole state, evidence, important, unscoped_ok;
    - level_next (with the probe tick) vs link.level_next, varying the state, the time since the level
      was proven or probed, and the unscoped allowance (also right at the 24 h - 10 min edge);
    - the link gating of copy 10 (quiet, LOST) and the unscoped bookkeeping vs link.on_flood_result;
    - near and routed ACKs vs link.on_ack, attributed evidence vs quietmesh.ladder_evidence,
      delivered vs quietmesh.ladder_delivered, area change vs quietmesh.ladder_reset. Returns mismatches."""
    from libretag import link as L
    from libretag import quietmesh as q
    from libretag.lt2 import Mode

    bad: list[str] = []
    now = 1000
    for n in (1, 2, 3, 4):
        for st in _states(n):
            for ev, imp, uok in itertools.product((False, True), repeat=3):
                mine = _mine(st, _last(uok, now))
                wide = after_flood(mine, n, ev, imp, now)
                ref_w, ref = q.ladder_after_flood(_ref(st), n, ev, imp, now, unscoped_ok=uok)
                if (wide, _state(mine)) != (ref_w, _state(ref)):
                    bad.append(f"after_flood n={n} {st} ev={ev} imp={imp} uok={uok}: model "
                               f"{(wide, _state(mine))} ref {(ref_w, _state(ref))}")
            for dt, uok, edge in itertools.product((100, DAY_S - 1, DAY_S, 2 * DAY_S, 4 * DAY_S, 8 * DAY_S),
                                                   (False, True), (False, True)):
                t = 50 + dt
                last = _last(uok, t, edge)
                mine = _mine(st, last)
                got = level_next(mine, n, t)
                s = _link(st, last)
                ref_l = L.level_next(s, t, Mode.TRACK, n)
                if (got, _state(mine)) != (ref_l, _state(s.lad)):
                    bad.append(f"level_next n={n} {st} dt={dt} uok={uok} edge={edge}: model {(got, _state(mine))} "
                               f"ref {(ref_l, _state(s.lad))}")
            for ev, imp, uok, mode in itertools.product((False, True), (False, True), (False, True),
                                                         (Mode.TRACK, Mode.LOST)):
                last = _last(uok, now)
                mine = _mine(st, last)
                gated = imp and (not mine.quiet or mode == Mode.LOST)
                wide = after_flood(mine, n, ev, gated, now)
                if wide is not None and n > 1 and wide == n - 1:
                    mine.last_unscoped = now
                s = _link(st, last)
                ref_w = L.on_flood_result(s, L.LinkIn(now_s=now, mode=mode), n, ev, L.LinkOut(important=imp),
                                          repeated=True)
                ref_last = s.last_unscoped_s if s.unscoped_ok else None
                if (wide, _state(mine), mine.last_unscoped) != (ref_w, _state(s.lad), ref_last):
                    bad.append(f"on_flood_result n={n} {st} ev={ev} imp={imp} uok={uok} {mode.name}: model "
                               f"{(wide, _state(mine), mine.last_unscoped)} ref {(ref_w, _state(s.lad), ref_last)}")
            for routed in (False, True):
                mine = _mine(st)
                on_ack(mine, routed)
                s = _link(st, None)
                path = [b"\x01", b"\x02"] if routed else []
                L.on_ack(s, L.LinkIn(now_s=now), L.Ack(routed=routed, hash_size=1 if routed else 0, path=path))
                if _state(mine) != _state(s.lad):
                    bad.append(f"on_ack routed={routed} n={n} {st}: model {_state(mine)} ref {_state(s.lad)}")
            for lvl in range(n):
                mine = _mine(st)
                evidence_at(mine, lvl, now)
                ref = q.ladder_evidence(_ref(st), lvl, now)
                if _state(mine) != _state(ref):
                    bad.append(f"evidence lvl={lvl} n={n} {st}: model {_state(mine)} ref {_state(ref)}")
            for name, mine_f, ref_f in (("delivered", delivered, q.ladder_delivered),
                                        ("area change", on_area_change,
                                         lambda x: q.ladder_reset(x, now, area_changed=True))):
                mine = _mine(st)
                mine_f(mine)
                ref = ref_f(_ref(st))
                if _state(mine) != _state(ref):
                    bad.append(f"{name} n={n} {st}: model {_state(mine)} ref {_state(ref)}")
    return bad
