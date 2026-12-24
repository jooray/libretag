/-
  LibreTag formal model: the flood-scope ladder of firmware 0.11.2 and later (PROTOCOL.md 2.7)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 5.3 The flood-scope ladder (firmware 0.11.2 and later, PROTOCOL.md 2.7)

`m` scoped levels `0 .. m-1`, unscoped at `m` (the top; the C code counts `n_levels = m + 1`). The state
mirrors `lt_ladder_t`: `clock` is `widened_at_s` (when the level was first proven or last probed), `quiet`
(no copy 10 except in LOST and the unscoped copy 10), `proven` (an ACK or a command was attributed to a
flood at `lvl`), `miss` (unanswered floods in a row at the proven level), `from0` (this climb started at
level 0), `rounds` (unanswered rounds from level 0 in a row; quiet at `QUIET_ROUNDS = 2`), `probe` / `back`
(copy 0 at `lvl` probes one below the proven `back`), `bk` (failed probes in a row).

The functions follow the C core, firmware/lt_core: `lt_ladder_tick`, `lt_level_next` (lt_link.c),
`lt_ladder_after_flood`, `lt_ladder_evidence`, `lt_ladder_delivered`, `lt_ladder_reset` (lt_core.c), and the
gating of `important` in `lt_link_on_flood_result`. Where the Python reference (quietmesh.py, link.py)
differs, the C code is followed and the difference is stated: `Lad.afterFloodPy` and
`afterFlood_c_eq_py` below. The derived C field `widened` (`lvl > 0`) is not carried. Times are natural
numbers; the C code subtracts 32-bit uptime seconds. -/

def PROBE_S : Nat := 86400
def PROBE_MAX_S : Nat := 7 * 86400
def QUIET_ROUNDS : Nat := 2
def PROBE_BK_MAX : Nat := 3
def UNSCOPED_GAP_S : Nat := 86400 - 600

structure Lad where
  lvl : Nat
  clock : Nat
  quiet : Bool
  proven : Bool
  miss : Nat
  from0 : Bool
  probe : Bool
  back : Nat
  bk : Nat
  rounds : Nat
  deriving DecidableEq, Repr

/-- A fresh climb: everything zero, `from0`; `quiet`, `bk` and `rounds` only where the rules keep them. -/
def Lad.fresh (q : Bool) (bk r : Nat) : Lad :=
  { lvl := 0, clock := 0, quiet := q, proven := false, miss := 0, from0 := true, probe := false,
    back := 0, bk := bk, rounds := r }

/-- Evidence (ACK or command) attributed to a flood at `l`: proven there. The probe clock starts when a
    level is newly proven; more evidence at the same proven level (not a probe) keeps it. -/
def Lad.evidence (s : Lad) (l now : Nat) : Lad :=
  { lvl := l,
    clock := if s.proven = true ∧ s.probe = false ∧ s.lvl = l then s.clock else now,
    quiet := false, proven := true, miss := 0, from0 := false, probe := false, back := 0,
    bk := if s.probe = true ∧ l < s.back then 0 else s.bk, rounds := 0 }

/-- An answer that cannot be attributed to copy 0 (copy 10 was on air too): delivered, nothing proven. -/
def Lad.delivered (s : Lad) : Lad := { s with quiet := false, rounds := 0, miss := 0, from0 := false }

def probeWait (bk : Nat) : Nat := min (PROBE_S * 2 ^ (min bk 3)) PROBE_MAX_S

/-- Before a flood: a proven level above 0 probes one narrower when its time came. -/
def Lad.tick (s : Lad) (now : Nat) : Lad :=
  if s.proven = true ∧ s.probe = false ∧ 0 < s.lvl ∧ probeWait s.bk ≤ now - s.clock then
    { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 }
  else s

/-- The end of a round: one more unanswered round from level 0 if this climb was from level 0. -/
def roundsAfter (r : Nat) (from0 : Bool) : Nat := if from0 = true then min (r + 1) 255 else r

/-- `lt_level_next`: the level of copy 0. A level at the top (unscoped) or beyond goes back round to
    the narrowest whatever else holds: copy 0 is never unscoped when the list has a scoped level. A climb
    from level 0 that got here counts as a round. Time resets nothing. (Before the fix of 2026-12-18 this
    model wrapped only for a quiet ladder or a spent allowance; C and Python wrap always.) -/
def Lad.levelNext (m : Nat) (s : Lad) (now : Nat) : Nat × Lad :=
  if 0 < m ∧ m ≤ (s.tick now).lvl then
    (0, Lad.fresh ((s.tick now).quiet || decide (QUIET_ROUNDS ≤ roundsAfter (s.tick now).rounds (s.tick now).from0))
          (s.tick now).bk (roundsAfter (s.tick now).rounds (s.tick now).from0))
  else
    (min (s.tick now).lvl m, s.tick now)

/-- One more failed probe, at most `PROBE_BK_MAX`. -/
def bkNext (bk : Nat) : Nat := if bk < PROBE_BK_MAX then bk + 1 else bk

/-- `lt_ladder_after_flood`, at the copy 10 check: the level of copy 10 (or none) and the new ladder. `imp`
    is already gated by the link (`important && (!quiet || LOST)`). A failed probe goes back to the proven
    level and keeps `quiet`, `from0` and `rounds` as they are. Past the widest scoped level the ladder goes
    back round, and unscoped goes out only as this copy 10, whenever the allowance is free. -/
def Lad.afterFlood (m : Nat) (s : Lad) (ev imp uok : Bool) (now : Nat) : Option Nat × Lad :=
  if ev = true then (none, s.evidence s.lvl now)
  else if m = 0 then (none, s)
  else if s.probe = true then
    (if min s.back m = m ∧ uok = false then none else some (min s.back m),
     { s with lvl := min s.back m, clock := now, proven := true, miss := 0, probe := false, back := 0,
              bk := bkNext s.bk })
  else if s.proven = true ∧ s.miss = 0 then (none, { s with miss := 1 })
  else if m ≤ s.lvl + 1 then
    (if s.lvl + 1 = m ∧ uok = true then some m else none,
     Lad.fresh (s.quiet || decide (QUIET_ROUNDS ≤ roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
       s.bk (roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
  else
    (if imp = true then some (s.lvl + 1) else none,
     { s with lvl := s.lvl + 1, clock := now, proven := false, miss := 0,
              from0 := s.from0 || decide (s.lvl = 0) })

/-- The Python reference (`quietmesh.ladder_after_flood`). It differs from C in two branches: a failed
    probe clears `from0` and `rounds` and counts the back-off as `min (bk + 1) 3`; a climb writes
    `probe := false, back := 0`. `afterFlood_c_eq_py` shows that no reachable state tells them apart. -/
def Lad.afterFloodPy (m : Nat) (s : Lad) (ev imp uok : Bool) (now : Nat) : Option Nat × Lad :=
  if ev = true then (none, s.evidence s.lvl now)
  else if m = 0 then (none, s)
  else if s.probe = true then
    (if min s.back m = m ∧ uok = false then none else some (min s.back m),
     { lvl := min s.back m, clock := now, quiet := s.quiet, proven := true, miss := 0, from0 := false,
       probe := false, back := 0, bk := min (s.bk + 1) PROBE_BK_MAX, rounds := 0 })
  else if s.proven = true ∧ s.miss = 0 then (none, { s with miss := 1 })
  else if m ≤ s.lvl + 1 then
    (if s.lvl + 1 = m ∧ uok = true then some m else none,
     Lad.fresh (s.quiet || decide (QUIET_ROUNDS ≤ roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
       s.bk (roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
  else
    (if imp = true then some (s.lvl + 1) else none,
     { lvl := s.lvl + 1, clock := now, quiet := s.quiet, proven := false, miss := 0,
       from0 := s.from0 || decide (s.lvl = 0), probe := false, back := 0, bk := s.bk, rounds := s.rounds })

/-- What one flood sees: the time, whether an unscoped flood is allowed now (the 24 h allowance, see
    `Link` below), evidence attributed to copy 0 by the copy 10 check, whether the report is important, and
    LOST. Any of these may be chosen freely by the environment, so the theorems hold at any cadence. -/
structure FloodIn where
  now : Nat
  uok : Bool
  ev : Bool
  imp : Bool
  lost : Bool

/-- One flood: `lt_level_next` is planned and applied when copy 0 goes on air (`ladder_commit`), then
    `lt_link_on_flood_result` runs after the copy 10 wait. Returns (copy 0's level, copy 10's level) and
    the new ladder. -/
def Lad.flood (m : Nat) (s : Lad) (i : FloodIn) : (Nat × Option Nat) × Lad :=
  (((s.levelNext m i.now).1,
   ((s.levelNext m i.now).2.afterFlood m i.ev
      (i.imp && (!(s.levelNext m i.now).2.quiet || i.lost)) i.uok (i.now + 12)).1),
   ((s.levelNext m i.now).2.afterFlood m i.ev
      (i.imp && (!(s.levelNext m i.now).2.quiet || i.lost)) i.uok (i.now + 12)).2)

/-- The copy 0 levels of a sequence of floods. -/
def Lad.run (m : Nat) : Lad → List FloodIn → List Nat
  | _, [] => []
  | s, i :: is => (s.flood m i).1.1 :: Lad.run m (s.flood m i).2 is

theorem tick_unproven (s : Lad) (now : Nat) (h : s.proven = false) : s.tick now = s := by
  simp [Lad.tick, h]

theorem tick_quiet (s : Lad) (now : Nat) : (s.tick now).quiet = s.quiet := by
  unfold Lad.tick; split <;> rfl

theorem tick_rounds (s : Lad) (now : Nat) : (s.tick now).rounds = s.rounds := by
  unfold Lad.tick; split <;> rfl

theorem tick_lvl_lt (m : Nat) (s : Lad) (now : Nat) (h : s.lvl < m) : (s.tick now).lvl < m := by
  unfold Lad.tick; split
  · show s.lvl - 1 < m; omega
  · exact h

/-! ### Copy 0 is never unscoped -/

/-- Theorem 5s (copy 0 never unscoped, review M1). From ANY ladder state, at any time, the level of
    copy 0 is a scoped one whenever the list has a scoped level. No assumption on the state: a level saved
    at the top by an older firmware or a shorter list goes back round. Unscoped is only ever a copy 10. -/
theorem copy0_never_unscoped (m : Nat) (hm : 0 < m) (s : Lad) (now : Nat) : (s.levelNext m now).1 < m := by
  unfold Lad.levelNext
  by_cases hc : 0 < m ∧ m ≤ (s.tick now).lvl
  · rw [ite_eq_left hc]; exact hm
  · rw [ite_eq_right hc]
    show min (s.tick now).lvl m < m
    omega

theorem flood_copy0_scoped (m : Nat) (hm : 0 < m) (s : Lad) (i : FloodIn) : (s.flood m i).1.1 < m :=
  copy0_never_unscoped m hm s i.now

/-- Theorem 5t: over any sequence of floods from any state, with or without evidence, no copy 0 is
    unscoped. -/
theorem copy0_never_unscoped_run (m : Nat) (hm : 0 < m) :
    ∀ (ins : List FloodIn) (s : Lad), ∀ c ∈ Lad.run m s ins, c < m := by
  intro ins
  induction ins with
  | nil => intro s c hc; simp [Lad.run] at hc
  | cons i is ih =>
    intro s c hc
    simp only [Lad.run, List.mem_cons] at hc
    rcases hc with hc | hc
    · rw [hc]; exact flood_copy0_scoped m hm s i
    · exact ih _ c hc

theorem levelNext_scoped (m : Nat) (s : Lad) (now : Nat) (h : s.lvl < m) :
    s.levelNext m now = ((s.tick now).lvl, s.tick now) := by
  have ht := tick_lvl_lt m s now h
  unfold Lad.levelNext
  rw [ite_eq_right (fun hc => absurd hc.2 (by omega))]
  simp only [Prod.mk.injEq, and_true]; omega

/-- Theorem 5l (F1, no time reset): an unproven climb at a scoped level keeps its level whatever the
    time; `levelNext` does nothing to it. -/
theorem levelNext_unproven_keeps (m : Nat) (s : Lad) (now : Nat)
    (hpr : s.proven = false) (hl : s.lvl < m) : s.levelNext m now = (s.lvl, s) := by
  rw [levelNext_scoped m s now hl, tick_unproven s now hpr]

/-! ### Reachability: every scoped level is tried -/

/-- One unanswered flood of an unproven, non-probing ladder (`afterFlood`): it stays unproven and steps
    one level wider, or goes back round to 0 past the widest scoped level. -/
theorem afterFlood_unproven (m : Nat) (hm : 0 < m) (s : Lad) (imp uok : Bool) (now : Nat)
    (hpr : s.proven = false) (hpb : s.probe = false) :
    (s.afterFlood m false imp uok now).2.proven = false ∧
    (s.afterFlood m false imp uok now).2.probe = false ∧
    (s.lvl + 1 < m → (s.afterFlood m false imp uok now).2.lvl = s.lvl + 1) ∧
    (m ≤ s.lvl + 1 → (s.afterFlood m false imp uok now).2.lvl = 0) := by
  have hm0 : m ≠ 0 := by omega
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte, hm0, hpb, hpr, false_and]
  by_cases hc : m ≤ s.lvl + 1
  · rw [ite_eq_left hc]
    exact ⟨rfl, rfl, fun h => absurd h (by omega), fun _ => rfl⟩
  · rw [ite_eq_right hc]
    exact ⟨rfl, rfl, fun _ => rfl, fun h => absurd h hc⟩

/-- The relation between the level before a flood `l`, copy 0's level `c` and the level after `l'`. -/
def StepRel (m l c l' : Nat) : Prop :=
  (l < m ∧ c = l ∧ ((l + 1 < m ∧ l' = l + 1) ∨ (m ≤ l + 1 ∧ l' = 0))) ∨
  (m ≤ l ∧ c = 0 ∧ ((1 < m ∧ l' = 1) ∨ (m ≤ 1 ∧ l' = 0)))

/-- Theorem 5m: one flood without evidence, from any unproven, non-probing state, at any time, with any
    `uok`, `imp`, `lost`: the ladder stays unproven and the levels follow `StepRel`. -/
theorem flood_noev (m : Nat) (hm : 0 < m) (s : Lad) (i : FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false) (hev : i.ev = false) :
    (s.flood m i).2.proven = false ∧ (s.flood m i).2.probe = false ∧
    StepRel m s.lvl (s.flood m i).1.1 (s.flood m i).2.lvl := by
  have ht := tick_unproven s i.now hpr
  by_cases hlt : s.lvl < m
  · have hln := levelNext_unproven_keeps m s i.now hpr hlt
    rw [Lad.flood, hln, hev]
    obtain ⟨a, b, c, d⟩ := afterFlood_unproven m hm s
      (i.imp && (!s.quiet || i.lost)) i.uok (i.now + 12) hpr hpb
    refine ⟨a, b, Or.inl ⟨hlt, rfl, ?_⟩⟩
    by_cases h : s.lvl + 1 < m
    · exact Or.inl ⟨h, c h⟩
    · exact Or.inr ⟨by omega, d (by omega)⟩
  · obtain ⟨q, r, hln⟩ : ∃ q r, s.levelNext m i.now = (0, Lad.fresh q s.bk r) :=
      ⟨_, _, by unfold Lad.levelNext; rw [ht, ite_eq_left ⟨hm, by omega⟩]⟩
    rw [Lad.flood, hln, hev]
    obtain ⟨a, b, c, d⟩ := afterFlood_unproven m hm (Lad.fresh q s.bk r)
      (i.imp && (!(Lad.fresh q s.bk r).quiet || i.lost)) i.uok (i.now + 12) rfl rfl
    refine ⟨a, b, Or.inr ⟨by omega, rfl, ?_⟩⟩
    by_cases h : 1 < m
    · exact Or.inl ⟨h, c h⟩
    · exact Or.inr ⟨by omega, d (by show m ≤ 0 + 1; omega)⟩

/-- Floods still to come before copy 0 goes out at the scoped level `b`, from level `l`. -/
def dist (m b l : Nat) : Nat := if m ≤ l then b else if l ≤ b then b - l else m - l + b

theorem dist_lt (m b l : Nat) (hb : b < m) : dist m b l < m := by
  unfold dist; repeat' split
  all_goals omega

theorem dist_decreases (m b l c l' : Nat) (hb : b < m) (hc : c ≠ b)
    (hr : StepRel m l c l') : dist m b l' < dist m b l := by
  unfold StepRel at hr
  unfold dist
  repeat' split
  all_goals omega

theorem reach_within (m b : Nat) (hm : 0 < m) (hb : b < m) :
    ∀ (k : Nat) (s : Lad) (ins : List FloodIn),
      s.proven = false → s.probe = false → dist m b s.lvl < k → k ≤ ins.length →
      (∀ i ∈ ins, i.ev = false) → b ∈ (Lad.run m s ins).take k := by
  intro k
  induction k with
  | zero => intro s ins _ _ hd; omega
  | succ k ih =>
    intro s ins hpr hpb hd hlen hev
    match ins with
    | [] => simp at hlen
    | i :: is =>
      simp only [Lad.run, List.take_succ_cons, List.mem_cons]
      obtain ⟨a, b', r⟩ := flood_noev m hm s i hpr hpb (hev i (List.mem_cons_self ..))
      by_cases hcb : (s.flood m i).1.1 = b
      · exact Or.inl hcb.symm
      · refine Or.inr (ih _ is a b' ?_ (by simp at hlen; omega) (fun j hj => hev j (List.mem_cons_of_mem _ hj)))
        have := dist_decreases m b s.lvl _ _ hb hcb r
        omega

/-- Theorem 5n (reachability, F1 and F12.2): a ladder with no evidence (unproven, not probing) visits
    every scoped level with copy 0 within `m` floods (the number of scoped levels), from any level,
    whatever the times of the floods (a 24 h heartbeat included), whether unscoped is allowed, the reports
    are important, the ladder is quiet, or the tag is in LOST. -/
theorem ladder_reaches_every_level_any_cadence (m b : Nat) (hb : b < m) (s : Lad) (ins : List FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false)
    (hlen : m ≤ ins.length) (hev : ∀ i ∈ ins, i.ev = false) :
    b ∈ (Lad.run m s ins).take m :=
  reach_within m b (by omega) hb m s ins hpr hpb (dist_lt m b s.lvl hb) hlen hev

/-! ### Proven levels and probes -/

/-- Theorem 5o (F6.1): a proven scoped level survives one unanswered flood: copy 0 at the level, no
    copy 10, the level stays proven (one miss), and the next flood goes at the same level again
    (before the probe time). -/
theorem proven_survives_one_miss (m : Nat) (s : Lad) (i j : FloodIn)
    (hpr : s.proven = true) (hmiss : s.miss = 0) (hpb : s.probe = false) (hl : s.lvl < m)
    (hev : i.ev = false) (hi : i.now - s.clock < probeWait s.bk) (hj : j.now - s.clock < probeWait s.bk) :
    (s.flood m i).1 = (s.lvl, none) ∧ (s.flood m i).2.lvl = s.lvl ∧ (s.flood m i).2.proven = true ∧
    ((s.flood m i).2.flood m j).1.1 = s.lvl := by
  have ht : s.tick i.now = s := by
    unfold Lad.tick; rw [ite_eq_right (by omega)]
  have hln : s.levelNext m i.now = (s.lvl, s) := by rw [levelNext_scoped m s i.now hl, ht]
  have hm0 : m ≠ 0 := by omega
  have haf : ∀ imp uok now, s.afterFlood m false imp uok now = (none, { s with miss := 1 }) := by
    intro imp uok now
    unfold Lad.afterFlood
    simp [hm0, hpb, hpr, hmiss]
  rw [Lad.flood, hln, hev, haf]
  refine ⟨rfl, rfl, hpr, ?_⟩
  show (({ s with miss := 1 } : Lad).flood m j).1.1 = s.lvl
  have ht2 : ({ s with miss := 1 } : Lad).tick j.now = { s with miss := 1 } := by
    unfold Lad.tick; rw [ite_eq_right (by simp only; omega)]
  have hln2 : ({ s with miss := 1 } : Lad).levelNext m j.now = (s.lvl, { s with miss := 1 }) := by
    rw [levelNext_scoped m ({ s with miss := 1 } : Lad) j.now hl, ht2]
  rw [Lad.flood, hln2]

/-- Theorem 5p (24 h probe, failed): a proven scoped level `l > 0` whose probe time came probes `l - 1`
    with copy 0; without an answer, copy 10 goes at `l` whatever `imp`, `quiet` or LOST, and the ladder
    is proven at `l` again with one more failed probe. `quiet`, `from0` and `rounds` stay (C). -/
theorem probe_fails_back (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = true) (hpb : s.probe = false) (h0 : 0 < s.lvl) (hl : s.lvl < m)
    (hwait : probeWait s.bk ≤ i.now - s.clock) (hev : i.ev = false) :
    (s.flood m i).1 = (s.lvl - 1, some s.lvl) ∧ (s.flood m i).2.lvl = s.lvl ∧
    (s.flood m i).2.proven = true ∧ (s.flood m i).2.probe = false ∧
    (s.flood m i).2.bk = bkNext s.bk ∧ (s.flood m i).2.quiet = s.quiet ∧
    (s.flood m i).2.from0 = s.from0 ∧ (s.flood m i).2.rounds = s.rounds := by
  have ht : s.tick i.now = { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } := by
    unfold Lad.tick; rw [ite_eq_left ⟨hpr, hpb, h0, hwait⟩]
  have hln : s.levelNext m i.now =
      (s.lvl - 1, { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 }) := by
    rw [levelNext_scoped m s i.now hl, ht]
  have hm0 : m ≠ 0 := by omega
  have hne : s.lvl ≠ m := by omega
  have hmin : min s.lvl m = s.lvl := by omega
  have haf : ∀ imp uok now,
      ({ s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } : Lad).afterFlood m false imp uok now =
      (some s.lvl, { s with lvl := s.lvl, clock := now, proven := true, miss := 0, probe := false, back := 0,
                            bk := bkNext s.bk }) := by
    intro imp uok now
    unfold Lad.afterFlood
    simp [hm0, hmin, hne]
  rw [Lad.flood, hln, hev, haf]
  exact ⟨rfl, rfl, rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 5q (24 h probe, answered): the probe of `l - 1` gets evidence: `l - 1` is adopted, proven,
    and the probe back-off starts over. -/
theorem probe_answered_adopts (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = true) (hpb : s.probe = false) (h0 : 0 < s.lvl) (hl : s.lvl < m)
    (hwait : probeWait s.bk ≤ i.now - s.clock) (hev : i.ev = true) :
    (s.flood m i).1 = (s.lvl - 1, none) ∧ (s.flood m i).2.lvl = s.lvl - 1 ∧
    (s.flood m i).2.proven = true ∧ (s.flood m i).2.bk = 0 := by
  have ht : s.tick i.now = { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } := by
    unfold Lad.tick; rw [ite_eq_left ⟨hpr, hpb, h0, hwait⟩]
  have hln : s.levelNext m i.now =
      (s.lvl - 1, { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 }) := by
    rw [levelNext_scoped m s i.now hl, ht]
  have hlt : s.lvl - 1 < s.lvl := by omega
  have haf : ∀ imp uok now,
      ({ s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } : Lad).afterFlood m true imp uok now =
      (none, { lvl := s.lvl - 1, clock := now, quiet := false, proven := true, miss := 0, from0 := false,
               probe := false, back := 0, bk := 0, rounds := 0 }) := by
    intro imp uok now
    unfold Lad.afterFlood Lad.evidence
    simp [hlt]
  rw [Lad.flood, hln, hev, haf]
  exact ⟨rfl, rfl, rfl, rfl⟩

/-- Theorem 5r (probe clock): more evidence at the same proven level keeps the probe clock, so a level
    that is ACKed again and again is still probed 24 h after it was first proven. -/
theorem evidence_same_level_keeps_clock (s : Lad) (now : Nat)
    (hpr : s.proven = true) (hpb : s.probe = false) :
    (s.evidence s.lvl now).clock = s.clock := by
  simp [Lad.evidence, hpr, hpb]

/-! ## 7. Quiet ladder -/

theorem fresh_quiet (q : Bool) (bk r : Nat) : (Lad.fresh q bk r).quiet = q := rfl

/-- Theorem 7b: without evidence a quiet ladder stays quiet through a whole flood (every branch keeps
    `quiet`; only an answer (evidence or `delivered`), a routed or near ACK, an area change or a reboot
    clear it). -/
theorem quiet_sticky (m : Nat) (s : Lad) (i : FloodIn) (hq : s.quiet = true) (hev : i.ev = false) :
    (s.flood m i).2.quiet = true := by
  have hq1 : (s.levelNext m i.now).2.quiet = true := by
    unfold Lad.levelNext
    split
    · simp [Lad.fresh, tick_quiet, hq]
    · rw [tick_quiet]; exact hq
  simp only [Lad.flood, hev]
  generalize (s.levelNext m i.now).2 = t at hq1
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte]
  split
  · exact hq1
  · split
    · exact hq1
    · split
      · exact hq1
      · split
        · simp [Lad.fresh, hq1]
        · exact hq1

/-- Theorem 7d: outside LOST, a quiet unproven ladder sends no copy 10 except the unscoped one (copy 10
    at the top when the round ends and the allowance is free). -/
theorem quiet_copy10_only_unscoped_probe (m : Nat) (s : Lad) (i : FloodIn)
    (hq : s.quiet = true) (hpr : s.proven = false) (hpb : s.probe = false)
    (hev : i.ev = false) (hlost : i.lost = false) :
    (s.flood m i).1.2 = none ∨ (s.flood m i).1.2 = some m := by
  have ht := tick_unproven s i.now hpr
  have hpost : (s.levelNext m i.now).2.quiet = true ∧ (s.levelNext m i.now).2.proven = false ∧
      (s.levelNext m i.now).2.probe = false := by
    unfold Lad.levelNext; rw [ht]
    split
    · simp [Lad.fresh, hq]
    · exact ⟨hq, hpr, hpb⟩
  simp only [Lad.flood, hev, hlost]
  generalize (s.levelNext m i.now).2 = t at hpost
  obtain ⟨h1, h2, h3⟩ := hpost
  unfold Lad.afterFlood
  simp only [h1, h2, h3, Bool.false_eq_true, ↓reduceIte, Bool.not_true, Bool.or_false, Bool.and_false,
    false_and]
  split
  · exact Or.inl rfl
  · split
    · split
      · exact Or.inr rfl
      · exact Or.inl rfl
    · exact Or.inl rfl

theorem roundsAfter_zero (f : Bool) : roundsAfter 0 f < QUIET_ROUNDS := by
  unfold roundsAfter QUIET_ROUNDS; split <;> simp

/-- Theorem 7e (F6.1, one round is not enough): a ladder that is not quiet and has no unanswered round
    on record does not go quiet in one flood without evidence, so one lost round (a phone off for an
    hour, a few lost 3-hop ACKs) never silences copy 10. -/
theorem quiet_needs_two_rounds (m : Nat) (s : Lad) (i : FloodIn)
    (hq : s.quiet = false) (hr : s.rounds = 0) (hl : s.lvl < m) (hev : i.ev = false) :
    (s.flood m i).2.quiet = false := by
  rw [Lad.flood, levelNext_scoped m s i.now hl, hev]
  have hq1 : (s.tick i.now).quiet = false := by rw [tick_quiet]; exact hq
  have hr1 : (s.tick i.now).rounds = 0 := by rw [tick_rounds]; exact hr
  generalize s.tick i.now = t at hq1 hr1
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte]
  split
  · exact hq1
  · split
    · exact hq1
    · split
      · exact hq1
      · split
        · have := roundsAfter_zero (t.from0 || decide (t.lvl = 0))
          simp only [Lad.fresh, hq1, hr1, Bool.false_or]
          exact decide_eq_false (by omega)
        · exact hq1

/-- A quiet ladder has two unanswered rounds on record. -/
def Lad.QuietOk (s : Lad) : Prop := s.quiet = true → QUIET_ROUNDS ≤ s.rounds

theorem roundsAfter_ge2 (r : Nat) (f : Bool) (h : QUIET_ROUNDS ≤ r) : QUIET_ROUNDS ≤ roundsAfter r f := by
  unfold roundsAfter QUIET_ROUNDS at *; split <;> omega

theorem fresh_quietOk (q : Bool) (bk r : Nat) (h : q = true → QUIET_ROUNDS ≤ r) : (Lad.fresh q bk r).QuietOk := h

theorem wrap_quietOk (t : Lad) (f : Bool) (h : t.QuietOk) :
    (Lad.fresh (t.quiet || decide (QUIET_ROUNDS ≤ roundsAfter t.rounds f)) t.bk (roundsAfter t.rounds f)).QuietOk := by
  intro hq
  simp only [Lad.fresh, Bool.or_eq_true, decide_eq_true_eq] at hq ⊢
  rcases hq with hq | hq
  · exact roundsAfter_ge2 _ _ (h hq)
  · exact hq

theorem levelNext_quietOk (m : Nat) (s : Lad) (now : Nat) (h : s.QuietOk) : (s.levelNext m now).2.QuietOk := by
  have ht : (s.tick now).QuietOk := by
    intro hq; rw [tick_quiet] at hq; rw [tick_rounds]; exact h hq
  unfold Lad.levelNext
  split
  · exact wrap_quietOk _ _ ht
  · exact ht

theorem afterFlood_quietOk (m : Nat) (t : Lad) (ev imp uok : Bool) (now : Nat) (h : t.QuietOk) :
    (t.afterFlood m ev imp uok now).2.QuietOk := by
  unfold Lad.afterFlood
  split
  · intro hq; simp [Lad.evidence] at hq
  · split
    · exact h
    · split
      · exact h
      · split
        · exact h
        · split
          · exact wrap_quietOk _ _ h
          · exact h

/-- Theorem 7i (quiet means two rounds): every flood keeps "a quiet ladder has at least two unanswered
    rounds from level 0 on record", from any state that has it (a fresh ladder, a boot, any answer). -/
theorem flood_quietOk (m : Nat) (s : Lad) (i : FloodIn) (h : s.QuietOk) : (s.flood m i).2.QuietOk :=
  afterFlood_quietOk m _ _ _ _ _ (levelNext_quietOk m s i.now h)

/-- Theorem 7h: an answer that cannot be attributed to copy 0 ends quiet and the round count, and
    proves nothing: level, `proven` and the probe clock stay. `from0` is cleared, so the answered climb's
    wrap is not counted as an unanswered round. -/
theorem delivered_proves_nothing (s : Lad) :
    s.delivered.quiet = false ∧ s.delivered.rounds = 0 ∧ s.delivered.lvl = s.lvl ∧
    s.delivered.proven = s.proven ∧ s.delivered.clock = s.clock ∧ s.delivered.from0 = false :=
  ⟨rfl, rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 7f: LOST keeps copy 10 on a quiet ladder: an important unanswered flood at a scoped level
    below the widest one gets copy 10 one level wider. -/
theorem lost_keeps_copy10 (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false) (hl : s.lvl + 1 < m)
    (hev : i.ev = false) (himp : i.imp = true) (hlost : i.lost = true) :
    (s.flood m i).1 = (s.lvl, some (s.lvl + 1)) := by
  have hln := levelNext_unproven_keeps m s i.now hpr (by omega)
  have hm0 : m ≠ 0 := by omega
  simp only [Lad.flood, hln, hev, himp, hlost]
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte, hm0, hpb, hpr, false_and, Bool.or_true, Bool.and_self]
  rw [ite_eq_right (by omega)]

/-! ## 5.4 The ladder as a transition system: every event the tag applies (review M3)

Floods are one kind of event. The others, from main_tracker.cpp and lt_link.c: an answer that proves
nothing (`lt_ladder_delivered`: copy 10 was on air, the answer may belong to copy 11, or a command came at
a check slot), an answer attributed to copy 0 after the copy 10 check already ran (`ladder_answer` →
`lt_ladder_evidence` at the level copy 0 went out at), a routed ACK (`lt_link_on_ack` clears `quiet`), a
near ACK or an area change (`lt_ladder_reset`: a fresh climb), and a reboot (only `lvl` is saved).

A flood whose copy 10 check never runs is `copy0Only`: copy 0 went out (`ladder_commit` stored the level) and
an answer, or a command that starts the next report, closed the window first (`report_wide` returns). The
answer is then an event of its own. A probe can so still be running at the next flood. -/

inductive Ev where
  | flood (i : FloodIn)
  | copy0Only (now : Nat)
  | delivered
  | lateEvidence (l now : Nat)
  | routedAck
  | reset
  | reboot (l : Nat)

/-- After a reboot: the saved level, everything else cleared. -/
def Lad.boot (l : Nat) : Lad :=
  { lvl := l, clock := 0, quiet := false, proven := false, miss := 0, from0 := false, probe := false,
    back := 0, bk := 0, rounds := 0 }

def Lad.step (m : Nat) (s : Lad) : Ev → Lad
  | .flood i => (s.flood m i).2
  | .copy0Only now => (s.levelNext m now).2
  | .delivered => s.delivered
  | .lateEvidence l now => s.evidence l now
  | .routedAck => { s with quiet := false }
  | .reset => Lad.fresh false 0 0
  | .reboot l => Lad.boot l

def Lad.runEv (m : Nat) (s : Lad) (evs : List Ev) : Lad := evs.foldl (Lad.step m) s

/-- The copy 0 levels of the floods in a sequence of events. -/
def Lad.copy0s (m : Nat) : Lad → List Ev → List Nat
  | _, [] => []
  | s, .flood i :: es => (s.flood m i).1.1 :: Lad.copy0s m (s.step m (.flood i)) es
  | s, .copy0Only now :: es => (s.levelNext m now).1 :: Lad.copy0s m (s.step m (.copy0Only now)) es
  | s, e :: es => Lad.copy0s m (s.step m e) es

/-- Theorem 5u: over any sequence of events (floods with or without the copy 10 check, answers of every kind, ACKs, area changes, reboots
    at any saved level), from any state, no copy 0 is unscoped. -/
theorem copy0_never_unscoped_events (m : Nat) (hm : 0 < m) :
    ∀ (evs : List Ev) (s : Lad), ∀ c ∈ Lad.copy0s m s evs, c < m := by
  intro evs
  induction evs with
  | nil => intro s c hc; simp [Lad.copy0s] at hc
  | cons e es ih =>
    intro s c hc
    cases e with
    | flood i =>
      simp only [Lad.copy0s, List.mem_cons] at hc
      rcases hc with hc | hc
      · rw [hc]; exact flood_copy0_scoped m hm s i
      · exact ih _ c hc
    | copy0Only now =>
      simp only [Lad.copy0s, List.mem_cons] at hc
      rcases hc with hc | hc
      · rw [hc]; exact copy0_never_unscoped m hm s now
      · exact ih _ c hc
    | delivered => exact ih _ c hc
    | lateEvidence l now => exact ih _ c hc
    | routedAck => exact ih _ c hc
    | reset => exact ih _ c hc
    | reboot l => exact ih _ c hc

/-- The invariant of the reachable states: a probe runs only from a proven level; a proven level is not
    in a counted climb (`from0` clear, no unanswered round on record); the probe back-off is at most
    `PROBE_BK_MAX`; `back` is 0 outside a probe. -/
structure Lad.Ok (s : Lad) : Prop where
  probeProven : s.probe = true → s.proven = true
  provenClean : s.proven = true → s.from0 = false ∧ s.rounds = 0
  bkLe : s.bk ≤ PROBE_BK_MAX
  backZero : s.probe = false → s.back = 0

theorem fresh_ok (q : Bool) (bk r : Nat) (h : bk ≤ PROBE_BK_MAX) : (Lad.fresh q bk r).Ok :=
  ⟨fun hp => by simp [Lad.fresh] at hp, fun hp => by simp [Lad.fresh] at hp, h, fun _ => rfl⟩

theorem boot_ok (l : Nat) : (Lad.boot l).Ok :=
  ⟨fun hp => by simp [Lad.boot] at hp, fun hp => by simp [Lad.boot] at hp, by simp [Lad.boot, PROBE_BK_MAX],
    fun _ => rfl⟩

theorem evidence_ok (s : Lad) (l now : Nat) (h : s.Ok) : (s.evidence l now).Ok := by
  refine ⟨fun _ => rfl, fun _ => ⟨rfl, rfl⟩, ?_, fun _ => rfl⟩
  have := h.bkLe
  unfold Lad.evidence
  simp only
  split <;> omega

theorem delivered_ok (s : Lad) (h : s.Ok) : s.delivered.Ok :=
  ⟨h.probeProven, fun _ => ⟨rfl, rfl⟩, h.bkLe, h.backZero⟩

theorem tick_ok (s : Lad) (now : Nat) (h : s.Ok) : (s.tick now).Ok := by
  unfold Lad.tick
  split
  · rename_i hc
    exact ⟨fun _ => hc.1, h.provenClean, h.bkLe, fun hp => by simp at hp⟩
  · exact h

theorem levelNext_ok (m : Nat) (s : Lad) (now : Nat) (h : s.Ok) : (s.levelNext m now).2.Ok := by
  have ht := tick_ok s now h
  unfold Lad.levelNext
  split
  · exact fresh_ok _ _ _ ht.bkLe
  · exact ht

theorem bkNext_le (bk : Nat) (h : bk ≤ PROBE_BK_MAX) : bkNext bk ≤ PROBE_BK_MAX := by
  unfold bkNext; split <;> omega

theorem afterFlood_ok (m : Nat) (t : Lad) (ev imp uok : Bool) (now : Nat) (h : t.Ok) :
    (t.afterFlood m ev imp uok now).2.Ok := by
  unfold Lad.afterFlood
  split
  · exact evidence_ok t t.lvl now h
  · split
    · exact h
    · split
      · rename_i hp
        exact ⟨fun _ => rfl, fun _ => h.provenClean (h.probeProven hp), bkNext_le _ h.bkLe, fun _ => rfl⟩
      · rename_i hp
        split
        · exact ⟨h.probeProven, h.provenClean, h.bkLe, h.backZero⟩
        · split
          · exact fresh_ok _ _ _ h.bkLe
          · exact ⟨fun hp' => absurd hp' hp, fun hpr => by simp at hpr, h.bkLe, h.backZero⟩

theorem flood_ok (m : Nat) (s : Lad) (i : FloodIn) (h : s.Ok) : (s.flood m i).2.Ok :=
  afterFlood_ok m _ _ _ _ _ (levelNext_ok m s i.now h)

/-- Theorem 5v: every event keeps the invariant, so it holds in every state the tag can reach from a
    boot or a fresh climb. -/
theorem step_ok (m : Nat) (s : Lad) (e : Ev) (h : s.Ok) : (s.step m e).Ok := by
  cases e with
  | flood i => exact flood_ok m s i h
  | copy0Only now => exact levelNext_ok m s now h
  | delivered => exact delivered_ok s h
  | lateEvidence l now => exact evidence_ok s l now h
  | routedAck => exact ⟨h.probeProven, h.provenClean, h.bkLe, h.backZero⟩
  | reset => exact fresh_ok _ _ _ (by simp [PROBE_BK_MAX])
  | reboot l => exact boot_ok l

theorem runEv_ok (m : Nat) : ∀ (evs : List Ev) (s : Lad), s.Ok → (s.runEv m evs).Ok := by
  intro evs
  induction evs with
  | nil => intro s h; exact h
  | cons e es ih => intro s h; exact ih _ (step_ok m s e h)

/-- Theorem 5w (review M2: C and Python agree where it matters). In every reachable state the C
    `lt_ladder_after_flood` and the Python `ladder_after_flood` return the same copy 10 and the same
    ladder. They differ in the failed-probe branch (C keeps `from0` and `rounds`, Python clears them)
    and in how they write the back-off, but the invariant makes those fields equal there. -/
theorem afterFlood_c_eq_py (m : Nat) (s : Lad) (ev imp uok : Bool) (now : Nat) (h : s.Ok) :
    s.afterFlood m ev imp uok now = s.afterFloodPy m ev imp uok now := by
  obtain ⟨h1, h2, h3, h4⟩ := h
  unfold Lad.afterFlood Lad.afterFloodPy
  by_cases hev : ev = true
  · rw [ite_eq_left hev, ite_eq_left hev]
  · rw [ite_eq_right hev, ite_eq_right hev]
    by_cases hm : m = 0
    · rw [ite_eq_left hm, ite_eq_left hm]
    · rw [ite_eq_right hm, ite_eq_right hm]
      by_cases hp : s.probe = true
      · rw [ite_eq_left hp, ite_eq_left hp]
        obtain ⟨hf, hr⟩ := h2 (h1 hp)
        have hbk : bkNext s.bk = min (s.bk + 1) PROBE_BK_MAX := by
          unfold bkNext PROBE_BK_MAX at *; split <;> omega
        cases s
        simp_all
      · rw [ite_eq_right hp, ite_eq_right hp]
        have hb := h4 (by simpa using hp)
        have hpf : s.probe = false := by simpa using hp
        cases s
        simp_all

/-- The outside without agreement: a state that breaks the invariant (a probe with `from0` set) is
    treated differently by the two. No event sequence from a boot reaches it. -/
theorem afterFlood_c_ne_py_outside :
    let s : Lad := { lvl := 0, clock := 0, quiet := false, proven := true, miss := 0, from0 := true,
                     probe := true, back := 1, bk := 0, rounds := 1 }
    s.afterFlood 3 false false true 100 ≠ s.afterFloodPy 3 false false true 100 := by decide

/-! ## 5.5 The unscoped allowance (review M4)

`lt_idle_unscoped_ok(had, last, now)`: an unscoped flood is allowed when none went out yet or the last
one is at least `LT_UNSCOPED_GAP_S` (24 h - 10 min) old. `lt_link_on_flood_result` counts an unscoped
copy 10; one that never got on air does not count (0.11.3). The allowance lives in RAM: after a clean boot
it is free, which is outside this section. -/

structure Allow where
  had : Bool
  last : Nat
  deriving DecidableEq, Repr

def Allow.ok (a : Allow) (now : Nat) : Bool := !a.had || decide (UNSCOPED_GAP_S ≤ now - a.last)

structure Link where
  lad : Lad
  al : Allow

/-- One flood as the link sees it. `aired`: copy 10 got on air (listen-before-talk let it out). -/
structure LinkIn where
  now : Nat
  ev : Bool
  imp : Bool
  lost : Bool
  aired : Bool

def LinkIn.flood (k : Link) (i : LinkIn) : FloodIn := ⟨i.now, k.al.ok i.now, i.ev, i.imp, i.lost⟩

/-- An unscoped copy 10 went on air at this flood. -/
def Link.unscopedNow (m : Nat) (k : Link) (i : LinkIn) : Bool :=
  decide ((k.lad.flood m (i.flood k)).1.2 = some m) && decide (0 < m) && i.aired

def Link.flood (m : Nat) (k : Link) (i : LinkIn) : Link :=
  { lad := (k.lad.flood m (i.flood k)).2,
    al := if k.unscopedNow m i = true then ⟨true, i.now⟩ else k.al }

/-- The times of the unscoped floods of a run. -/
def Link.unscopedTimes (m : Nat) : Link → List LinkIn → List Nat
  | _, [] => []
  | k, i :: is =>
    if k.unscopedNow m i = true then i.now :: Link.unscopedTimes m (k.flood m i) is
    else Link.unscopedTimes m (k.flood m i) is

/-- Copy 10 goes out unscoped only with the allowance. -/
theorem copy10_unscoped_needs_allowance (m : Nat) (s : Lad) (ev imp uok : Bool) (now : Nat)
    (h : (s.afterFlood m ev imp uok now).1 = some m) : uok = true := by
  unfold Lad.afterFlood at h
  split at h
  · simp at h
  · split at h
    · simp at h
    · split at h
      · simp only at h
        split at h
        · simp at h
        · rename_i hc
          simp only [Option.some.injEq] at h
          cases huok : uok
          · exact absurd ⟨h, huok⟩ hc
          · rfl
      · split at h
        · simp at h
        · split at h
          · simp only at h
            split at h
            · rename_i hc; exact hc.2
            · simp at h
          · rename_i hc
            simp only at h
            split at h
            · simp only [Option.some.injEq] at h; omega
            · simp at h

/-- Each time is at least `lo`, and the next at least `UNSCOPED_GAP_S` later. -/
def GapFrom : Nat → List Nat → Prop
  | _, [] => True
  | lo, t :: ts => lo ≤ t ∧ GapFrom (t + UNSCOPED_GAP_S) ts

/-- Theorem 5x (unscoped at most once in 24 h - 10 min). Over any run of floods, in any mode, with any
    evidence, the unscoped floods are at least `UNSCOPED_GAP_S` apart, and the first comes no earlier
    than that after the last one before the run. Copy 0 is never unscoped (5s), so these are all of them. -/
theorem unscoped_gap (m : Nat) : ∀ (ins : List LinkIn) (k : Link),
    GapFrom (if k.al.had = true then k.al.last + UNSCOPED_GAP_S else 0) (Link.unscopedTimes m k ins) := by
  intro ins
  induction ins with
  | nil => intro k; exact trivial
  | cons i is ih =>
    intro k
    by_cases hu : k.unscopedNow m i = true
    · have hal : (k.flood m i).al = ⟨true, i.now⟩ := by unfold Link.flood; rw [ite_eq_left hu]
      have hrest := ih (k.flood m i)
      rw [hal] at hrest
      simp only [Link.unscopedTimes, ite_eq_left hu, GapFrom]
      refine ⟨?_, by simpa using hrest⟩
      have hu' := hu
      unfold Link.unscopedNow at hu'
      simp only [Bool.and_eq_true, decide_eq_true_eq] at hu'
      have hok := copy10_unscoped_needs_allowance m _ _ _ _ _ hu'.1.1
      show (if k.al.had = true then k.al.last + UNSCOPED_GAP_S else 0) ≤ i.now
      have hok' : k.al.ok i.now = true := hok
      unfold Allow.ok at hok'
      split
      · rename_i hh
        simp only [hh, Bool.not_true, Bool.false_or, decide_eq_true_eq] at hok'
        unfold UNSCOPED_GAP_S at *
        omega
      · omega
    · have hal : (k.flood m i).al = k.al := by unfold Link.flood; rw [ite_eq_right hu]
      have hrest := ih (k.flood m i)
      rw [hal] at hrest
      simp only [Link.unscopedTimes, ite_eq_right hu]
      exact hrest

end LibreTag
