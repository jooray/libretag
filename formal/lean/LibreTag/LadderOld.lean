/-
  LibreTag formal model: the 0.11.0 and 0.11.1 flood-scope ladders (history, counterexamples)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag.Legacy

/-! ## 5.1 and 5.2: the ladders of firmware 0.11.0 and 0.11.1 (legacy)

Nothing here describes current firmware. These are the ladders that were replaced, kept for the
counterexamples that explain why (a repeat as evidence, the 24 h reset). The current ladder is in
LibreTag/Ladder.lean. Everything is in the namespace `LibreTag.Legacy`.

### 5.1 The 0.11.1 ladder

`m` scoped levels (narrow to wide, indices `0 .. m-1`), then unscoped at index `m`. After flood copy 0
at `lvl`, `evidence` is an ACK or a command (0.11.1; in 0.11.0 a heard repeat counted too).
`unscopedOk`: no unscoped flood in the last 24 h. Mirrors the 0.11.1 `lt_ladder_after_flood` (kept as
history and for the counterexamples; 0.11.2 is Section 5.3). -/

def ladderStep (m lvl : Nat) (evidence unscopedOk : Bool) : Nat :=
  if evidence then lvl
  else if lvl + 1 < m then lvl + 1
  else if lvl + 1 = m ∧ unscopedOk = true then m
  else 0

/-- Theorem 5a: evidence keeps the level that worked. -/
theorem ladder_evidence_keeps (m l : Nat) (u : Bool) : ladderStep m l true u = l := by
  simp [ladderStep]

/-- Theorem 5b: the level stays in range `0 .. m`. -/
theorem ladder_in_range (m l : Nat) (e u : Bool) (h : l ≤ m) : ladderStep m l e u ≤ m := by
  unfold ladderStep
  split
  · exact h
  · split
    · omega
    · split <;> omega

/-- Theorem 5c: without evidence the ladder reaches unscoped only when an unscoped flood is allowed
    (so, with the bookkeeping of `last_unscoped`, at most once in 24 h). -/
theorem ladder_unscoped_needs_ok (m l : Nat) (u : Bool) (hm : 0 < m)
    (h : ladderStep m l false u = m) : u = true := by
  unfold ladderStep at h
  simp only [Bool.false_eq_true, ↓reduceIte] at h
  split at h
  · omega
  · split at h
    · rename_i hc; exact hc.2
    · omega

/-- With unscoped not allowed, one step is `+1 mod m` on the scoped levels. -/
theorem ladder_step_mod (m x : Nat) (_hm : 0 < m) (hx : x < m) :
    ladderStep m x false false = (x + 1) % m := by
  unfold ladderStep
  simp only [Bool.false_eq_true, ↓reduceIte, and_false]
  split
  · rename_i h; exact (Nat.mod_eq_of_lt h).symm
  · have : x + 1 = m := by omega
    rw [this, Nat.mod_self]

def ladderRun (m l : Nat) : Nat → Nat
  | 0 => l
  | k + 1 => ladderStep m (ladderRun m l k) false false

/-- Theorem 5d: a tag that never gets an ACK (and may not go unscoped) cycles through its scoped
    levels: after `k` floods it is at `(l + k) mod m`. -/
theorem ladder_run_mod (m l k : Nat) (hm : 0 < m) (hl : l < m) : ladderRun m l k = (l + k) % m := by
  induction k with
  | zero => simp [ladderRun, Nat.mod_eq_of_lt hl]
  | succ k ih =>
    simp only [ladderRun]
    rw [ih, ladder_step_mod m _ hm (Nat.mod_lt _ hm), Nat.mod_add_mod]
    congr 1

/-- Theorem 5e (Košice): if a bridge is reachable only at scoped level `b`, the 0.11.1 ladder gets there
    within `m` floods from any start, without ever using unscoped. -/
theorem ladder_reaches_every_level (m l b : Nat) (hm : 0 < m) (hl : l < m) (hb : b < m) :
    ∃ k, k < m ∧ ladderRun m l k = b := by
  refine ⟨if l ≤ b then b - l else b + m - l, ?_, ?_⟩
  · split <;> omega
  · rw [ladder_run_mod m l _ hm hl]
    split
    · have : l + (b - l) = b := by omega
      rw [this, Nat.mod_eq_of_lt hb]
    · have : l + (b + m - l) = b + m := by omega
      rw [this, Nat.add_mod_right, Nat.mod_eq_of_lt hb]

def ladderRunRepeat (m l : Nat) : Nat → Nat
  | 0 => l
  | k + 1 => ladderStep m (ladderRunRepeat m l k) true false

/-- Theorem 5f (counterexample to 0.11.0): when the narrow scope is repeated nearby, a repeat counted as
    evidence keeps the tag at its level for ever, so a bridge reachable only on a wider level is never
    tried. This is why 0.11.1 counts only ACKs and commands. -/
theorem ladder_repeat_evidence_stuck (m l k : Nat) : ladderRunRepeat m l k = l := by
  induction k with
  | zero => rfl
  | succ k ih => simp [ladderRunRepeat, ih, ladder_evidence_keeps]

/-- Full ladder state (`lt_ladder_t`): level, whether it widened, and uptime seconds of last widening. -/
def LADDER_RESET_S : Nat := 86400

structure LadderState where
  lvl : Nat
  widened : Bool
  widenedAt : Nat
  deriving DecidableEq, Repr

/-- Mirrors the 0.11.1 `lt_ladder_reset` (24 h wall-clock reset, removed in 0.11.2). -/
def ladderReset (s : LadderState) (now : Nat) (nearAck areaChanged : Bool) : LadderState :=
  if nearAck || areaChanged || (s.widened && decide (now - s.widenedAt ≥ LADDER_RESET_S)) then
    { lvl := 0, widened := false, widenedAt := 0 }
  else
    s

/-- Mirrors the 0.11.1 `lt_level_next` (`m` scoped levels, unscoped at `m`). -/
def levelNext (m : Nat) (s : LadderState) (now : Nat) (unscopedOk : Bool) : Nat × LadderState :=
  let s1 := ladderReset s now false false
  let l := min s1.lvl m
  if m > 0 && l == m && !unscopedOk then
    (0, { lvl := 0, widened := false, widenedAt := 0 })
  else
    (l, s1)

/-- Theorem 5g (24 h reset): 24 h after widening, `ladderReset` returns to the narrowest level `0`. -/
theorem ladder_reset_24h (s : LadderState) (now : Nat)
    (hw : s.widened = true) (h24 : now - s.widenedAt ≥ LADDER_RESET_S) :
    (ladderReset s now false false).lvl = 0 := by
  unfold ladderReset
  simp [hw, h24]

/-- Theorem 5h (area or kraj change): entering or leaving an area/kraj resets immediately to `0`. -/
theorem ladder_reset_area (s : LadderState) (now : Nat) :
    (ladderReset s now false true).lvl = 0 := by
  simp [ladderReset]

/-- Theorem 5i (near ACK vs routed ACK): a near ACK resets to `0`; a routed ACK (within 24 h) keeps `lvl`. -/
theorem ladder_reset_near_ack (s : LadderState) (now : Nat) :
    (ladderReset s now true false).lvl = 0 := by
  simp [ladderReset]

theorem ladder_routed_ack_keeps (s : LadderState) (now : Nat)
    (h : s.widened = false ∨ now - s.widenedAt < LADDER_RESET_S) :
    (ladderReset s now false false).lvl = s.lvl := by
  unfold ladderReset
  cases h with
  | inl hf => simp [hf]
  | inr hlt =>
    have hge : ¬ (now - s.widenedAt ≥ LADDER_RESET_S) := by omega
    simp [hge]

/-- Theorem 5j (`levelNext` bounds and unscoped cap): `levelNext` stays in `0..m`, never picks unscoped
    when `unscopedOk = false` (`m > 0`), and resets to `0` after 24 h. -/
theorem levelNext_in_range (m : Nat) (s : LadderState) (now : Nat) (u : Bool) :
    (levelNext m s now u).1 ≤ m := by
  unfold levelNext
  dsimp only
  split
  · omega
  · exact Nat.min_le_right _ _

theorem levelNext_never_unscoped_when_disallowed (m : Nat) (s : LadderState) (now : Nat) (hm : 0 < m) :
    (levelNext m s now false).1 < m := by
  unfold levelNext
  dsimp only
  have hle : min (ladderReset s now false false).lvl m ≤ m := Nat.min_le_right _ _
  by_cases heq : min (ladderReset s now false false).lvl m = m
  · have hbe : (min (ladderReset s now false false).lvl m == m) = true := beq_iff_eq.mpr heq
    simp [hbe, hm]
  · have hbe : (min (ladderReset s now false false).lvl m == m) = false := beq_false_of_ne heq
    simp only [hbe, Bool.and_false, Bool.false_and, Bool.false_eq_true, ↓reduceIte]
    omega

theorem levelNext_24h_resets (m : Nat) (s : LadderState) (now : Nat) (u : Bool)
    (hw : s.widened = true) (h24 : now - s.widenedAt ≥ LADDER_RESET_S) :
    (levelNext m s now u).1 = 0 := by
  unfold levelNext
  have hr : ladderReset s now false false = { lvl := 0, widened := false, widenedAt := 0 } := by
    unfold ladderReset; simp [hw, h24]
  rw [hr]
  dsimp only
  split <;> simp


/-! ### 5.2 Counterexample to the 24 h reset (review F1)

A standing tag with a daily heartbeat (or a 24 h no-fix backoff) floods once every 24 h or a little
more, without copy 10. With the 0.11.1 / first 0.11.2 ladder, `levelNext` resets a widened ladder 24 h
after the widening, i.e. before every such flood, so copy 0 never leaves level 0 (in Košice
`[sk-ke, sk-vychod, sk, *]` with the bridge on `sk`, no heartbeat ever arrives). -/

/-- One flood of the old ladder without copy 10 and without evidence: copy 0 at `levelNext`, then one
    step of `ladderStep`, widened at `now` if it moved off level 0. -/
def oldFlood (m : Nat) (s : LadderState) (now : Nat) (u : Bool) : Nat × LadderState :=
  ((levelNext m s now u).1,
   { lvl := ladderStep m (levelNext m s now u).1 false false,
     widened := decide (0 < ladderStep m (levelNext m s now u).1 false false), widenedAt := now })

def oldRun (m : Nat) : LadderState → List Nat → List Nat
  | _, [] => []
  | s, t :: ts => (oldFlood m s t false).1 :: oldRun m (oldFlood m s t false).2 ts

/-- Times at least 24 h apart, the first at least 24 h after `prev`. -/
def Spaced : Nat → List Nat → Prop
  | _, [] => True
  | prev, t :: ts => prev + LADDER_RESET_S ≤ t ∧ Spaced t ts

/-- Theorem 5k (F1): with floods 24 h or more apart, the old ladder sends every copy 0 at level 0. -/
theorem old_ladder_daily_floods_stuck_at_0 (m : Nat) :
    ∀ (ts : List Nat) (s : LadderState) (prev : Nat),
      (s.lvl = 0 ∨ (s.widened = true ∧ s.widenedAt = prev)) → Spaced prev ts →
      ∀ c ∈ oldRun m s ts, c = 0 := by
  intro ts
  induction ts with
  | nil => intro s prev _ _ c hc; simp [oldRun] at hc
  | cons t ts ih =>
    intro s prev hs hsp c hc
    simp only [Spaced] at hsp
    have hl : (levelNext m s t false).1 = 0 := by
      rcases hs with h0 | ⟨hw, hat⟩
      · have hr : (ladderReset s t false false).lvl = 0 := by
          unfold ladderReset; split
          · rfl
          · exact h0
        unfold levelNext; dsimp only
        split
        · rfl
        · rw [hr]; simp
      · exact levelNext_24h_resets m s t false hw (by omega)
    simp only [oldRun, List.mem_cons] at hc
    rcases hc with hc | hc
    · rw [hc]; exact hl
    · refine ih _ t ?_ hsp.2 c hc
      simp only [oldFlood]
      by_cases h : 0 < ladderStep m (levelNext m s t false).1 false false
      · right; simp [h]
      · exact Or.inl (by omega)

end LibreTag.Legacy
