"""The flood-scope ladder (PROTOCOL.md 2.7, firmware 0.11.1): an independent model, its radio world, the
scenarios S22 to S27, and a conformance check against the reference `libretag.quietmesh` / `libretag.link`.

The radio world here is the part of MeshCore that decides whether a scoped flood reaches a bridge
(ZephCore RepeaterMesh::allowPacketForward, RegionMap::findMatch):

- a repeater forwards a scoped flood only when it carries exactly that region (regions are not
  inherited: a repeater with `sk-ke` and without `sk` drops `sk`), and an unscoped flood only when its
  wildcard `*` allows floods (the firmware default; SK and CZ communities ask operators to keep it);
- the tag hears a repeat from every repeater in range that forwards the scope;
- a bridge hears the flood when some chain of forwarding repeaters reaches it; it answers with an ACK
  only within 2 hops (PROTOCOL.md 4.3: a flood heard over 3 or more hops gets no ACK), and the app has
  to be online to make it.

The tag's rule is modelled from the protocol text, not imported, so the conformance check compares two
independent writings of the same rule.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from .invariants import InvariantViolation
from .state import ProtoConfig

DAY_S = 86400
WIDE_AFTER_S = 12


# ------------------------------------------------------------------ the tag's ladder (protocol text)

@dataclass
class Ladder:
    lvl: int = 0
    widened_at: int | None = None
    last_unscoped: int | None = None

    def unscoped_ok(self, now: int) -> bool:
        return self.last_unscoped is None or now - self.last_unscoped >= DAY_S


def level_next(lad: Ladder, n: int, now: int) -> int:
    """The level of copy 0: 24 h after the last widening back to 0; unscoped only once in 24 h."""
    if lad.widened_at is not None and now - lad.widened_at >= DAY_S:
        lad.lvl, lad.widened_at = 0, None
    lvl = min(lad.lvl, n - 1)
    if n > 1 and lvl == n - 1 and not lad.unscoped_ok(now):
        lad.lvl, lad.widened_at, lvl = 0, None, 0
    return lvl


def after_flood(lad: Ladder, n: int, evidence: bool, important: bool, now: int) -> int | None:
    """After copy 0 without (or with) evidence: the level of copy 10, or None. Mutates the ladder."""
    if evidence or n < 2:
        return None
    top, nxt = n - 1, lad.lvl + 1
    if nxt > top or (nxt == top and not lad.unscoped_ok(now)):
        if lad.lvl:
            lad.lvl, lad.widened_at = 0, None
        return None
    lad.lvl, lad.widened_at = nxt, now
    return nxt if important else None


def on_ack(lad: Ladder, routed: bool) -> None:
    if not routed:
        lad.lvl, lad.widened_at = 0, None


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


@dataclass
class TagRun:
    lad: Ladder = field(default_factory=Ladder)
    floods: int = 0
    copies10: int = 0
    unscoped_times: list[int] = field(default_factory=list)
    delivered_at: list[int] = field(default_factory=list)   # report times that reached a bridge
    acked_at: list[int] = field(default_factory=list)


def report(cfg: ProtoConfig, w: LadderWorld, run: TagRun, now: int, important: bool = True) -> None:
    """One report that floods (a FAR tag): copy 0 at the ladder's level, copy 10 after 12 s without evidence."""
    n = len(w.levels)
    lvl = level_next(run.lad, n, now)
    copies = [(lvl, now)]
    rep0, hops0 = w.flood(w.levels[lvl])
    acked = w.app_online and hops0 is not None and hops0 <= 2
    if w.levels[lvl] is None:
        run.unscoped_times.append(now)
        run.lad.last_unscoped = now          # lt_link_on_flood_sent(unscoped)
    if acked:
        on_ack(run.lad, routed=hops0 > 0)
    evidence = acked or (not cfg.ladder_ack_evidence and rep0)
    wide = after_flood(run.lad, n, evidence, important, now + WIDE_AFTER_S)
    delivered = hops0 is not None
    if wide is not None:
        copies.append((wide, now + WIDE_AFTER_S))
        run.copies10 += 1
        if w.levels[wide] is None:
            run.unscoped_times.append(now + WIDE_AFTER_S)
            run.lad.last_unscoped = now + WIDE_AFTER_S   # lt_link_on_flood_result
        _, hops10 = w.flood(w.levels[wide])
        if hops10 is not None:
            delivered = True
            if w.app_online and hops10 <= 2:
                on_ack(run.lad, routed=hops10 > 0)
                acked = True
    run.floods += 1
    if delivered:
        run.delivered_at.append(now)
    if acked:
        run.acked_at.append(now)
    w.log.append({"t": now, "copies": [(w.levels[l], t) for l, t in copies], "repeated": rep0,
                  "delivered": delivered, "acked": acked, "lvl_next": run.lad.lvl})


def _inv_unscoped(run: TagRun) -> list[InvariantViolation]:
    out = []
    ts = sorted(run.unscoped_times)
    for a, b in zip(ts, ts[1:]):
        if b - a < DAY_S:
            out.append(InvariantViolation("INV_UNSCOPED_24H", b, "two unscoped floods within 24 h",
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
    away on the country scope, so no ACK ever comes. Every report must still reach it, unscoped at most
    once in 24 h, and copy 10 (the only possible widening) at most once in 24 h."""
    reps = {
        "c1": Repeater("c1", frozenset({"ch"}), wildcard_flood=False, hears_tag=True),
        "c2": Repeater("c2", frozenset({"ch"}), wildcard_flood=False),
        "c3": Repeater("c3", frozenset({"ch"}), wildcard_flood=False),
    }
    links = {frozenset(p) for p in (("c1", "c2"), ("c2", "c3"))}
    w = LadderWorld(["ch", None], reps, links, {"zh": {"c3"}})
    run = TagRun()
    days = 3
    for i in range(days * 48):
        report(cfg, w, run, 1000 + i * 1800)
    v = _inv_unscoped(run)
    if len(run.delivered_at) != run.floods:
        v.append(InvariantViolation("INV_LADDER_REACHES", 0, "a report did not reach the bridge",
                                    f"{run.floods - len(run.delivered_at)} of {run.floods} lost"))
    if run.copies10 > days + 1:
        v.append(InvariantViolation("INV_COPY10_BOUND", 0, "copy 10 more than once in 24 h", f"{run.copies10}"))
    return _result("S27_flat_country_wildcard_denied",
                   "One country region, unscoped denied, bridge 3 hops away: every report arrives", v, run)


LADDER_SCENARIOS = [s22_kosice_bridge_only_on_country, s23_no_bridge_cycles, s24_routed_ack_keeps_level,
                    s25_near_bridge_narrowest, s26_wildcard_denied, s27_flat_country_wildcard_denied]


# ------------------------------------------------------------------ conformance with the reference

def conformance() -> list[str]:
    """Exhaustive over small inputs: this model's after_flood equals quietmesh.ladder_after_flood, and the
    link layer's level_next equals libretag.link.level_next. Returns mismatches."""
    from libretag import link as L
    from libretag import quietmesh as q
    from libretag.lt2 import Mode

    bad = []
    for n, lvl, ev, imp, uok in itertools.product((2, 3, 4), range(4), (False, True), (False, True),
                                                  (False, True)):
        if lvl >= n:
            continue
        mine = Ladder(lvl, 50 if lvl else None, None if uok else 1000)
        wide = after_flood(mine, n, ev, imp, 1000)
        ref_w, ref = q.ladder_after_flood(q.Ladder(lvl, 50 if lvl else None), n, ev, imp, 1000, unscoped_ok=uok)
        if (wide, mine.lvl) != (ref_w, ref.lvl):
            bad.append(f"after_flood n={n} lvl={lvl} ev={ev} imp={imp} uok={uok}: model {(wide, mine.lvl)} "
                       f"ref {(ref_w, ref.lvl)}")
    for n, lvl, uok, dt in itertools.product((2, 3, 4), range(4), (False, True), (100, DAY_S + 1)):
        if lvl >= n:
            continue
        mine = Ladder(lvl, 0 if lvl else None, None if uok else 0)
        got = level_next(mine, n, dt)
        s = L.LinkState()
        s.lad = q.Ladder(lvl, 0 if lvl else None)
        s.unscoped_ok, s.last_unscoped_s = (False, 0) if uok else (True, 0)
        ref = L.level_next(s, dt, Mode.TRACK, n)
        if got != ref:
            bad.append(f"level_next n={n} lvl={lvl} uok={uok} t={dt}: model {got} ref {ref}")
    return bad
