/-
  LibreTag formal model: the rolling 24 h IDLE flood budget (PROTOCOL.md 2.5)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 1. Trace-Level Rolling 24 h IDLE Flood Budget -/

def DAY_S : Nat := 86400
def IDLE_FLOOD_BUDGET : Nat := 8

/-- A monotone sequence of wake-up timestamps starting at or after `lo`. -/
def MonotoneFrom (lo : Nat) : List Nat → Prop
  | [] => True
  | t :: rest => lo ≤ t ∧ MonotoneFrom t rest

/-- Every timestamp in `ts` is ≤ `hi`. -/
def AllLe (ts : List Nat) (hi : Nat) : Prop :=
  ∀ t, t ∈ ts → t ≤ hi

/-- Count of emitted timestamps inside the rolling 24 h window ending at arbitrary time `T`. -/
def windowCount (T : Nat) (emitted : List Nat) : Nat :=
  (emitted.filter (fun t => decide (t ≤ T) && decide (T - t < DAY_S))).length

/-- Trace-level budget property: for EVERY arbitrary wall-clock time `T`,
    the rolling 24 h window `[T - 86400, T]` contains at most 8 emitted IDLE floods. -/
def TraceWindowBound (emitted : List Nat) : Prop :=
  ∀ T : Nat, windowCount T emitted ≤ IDLE_FLOOD_BUDGET

/-- Tag flood-budget state tracking BOTH the tag's pruned sliding window (`active`)
    AND the complete unpruned history (`emitted`) of all IDLE floods ever transmitted. -/
structure BudgetTrace where
  lastT : Nat
  active : List Nat
  emitted : List Nat
  deriving DecidableEq, Repr

def pruneWindow (now : Nat) (ts : List Nat) : List Nat :=
  ts.filter (fun t => decide (now - t < DAY_S))

def stepIdleFlood (s : BudgetTrace) (now : Nat) : (Bool × BudgetTrace) :=
  let active' := pruneWindow now s.active
  if active'.length < IDLE_FLOOD_BUDGET then
    (true, { lastT := now, active := now :: active', emitted := now :: s.emitted })
  else
    (false, { lastT := now, active := active', emitted := s.emitted })

def runBudgetTrace (nows : List Nat) (s : BudgetTrace) : BudgetTrace :=
  nows.foldl (fun acc now => (stepIdleFlood acc now).2) s

theorem length_filter_imp {α : Type} (p q : α → Bool) (xs : List α)
    (h : ∀ x, x ∈ xs → p x = true → q x = true) :
    (xs.filter p).length ≤ (xs.filter q).length := by
  induction xs with
  | nil => simp
  | cons x rest ih =>
    have hrest : ∀ y, y ∈ rest → p y = true → q y = true :=
      fun y hy => h y (List.Mem.tail _ hy)
    have hrec := ih hrest
    simp only [List.filter_cons]
    cases hp : p x with
    | false =>
      cases hq : q x <;> simp <;> omega
    | true =>
      have hq : q x = true := h x (List.Mem.head _) hp
      simp [hq]
      omega

theorem filter_filter_eq {α : Type} (p q : α → Bool) (xs : List α) :
    (xs.filter p).filter q = xs.filter (fun x => p x && q x) := by
  induction xs with
  | nil => simp
  | cons x rest ih =>
    simp only [List.filter_cons]
    cases hp : p x with
    | false => simp [ih]
    | true =>
      cases hq : q x with
      | false => simp [hq, ih]
      | true => simp [hq, ih]

theorem filter_congr_mem {α : Type} (p q : α → Bool) (xs : List α)
    (h : ∀ x, x ∈ xs → p x = q x) :
    xs.filter p = xs.filter q := by
  induction xs with
  | nil => simp
  | cons x rest ih =>
    have hx := h x (List.Mem.head _)
    have hrest := ih (fun y hy => h y (List.Mem.tail _ hy))
    simp only [List.filter_cons, hx, hrest]

/-- Inductive invariant linking the tag's pruned `active` list to the complete unpruned `emitted` trace. -/
structure BudgetInv (s : BudgetTrace) : Prop where
  allLe : AllLe s.emitted s.lastT
  sync : s.active = s.emitted.filter (fun t => decide (s.lastT - t < DAY_S))
  bound : TraceWindowBound s.emitted

/-- Theorem 1a (Single-Step Trace Window Preservation):
    For ANY monotone step `now ≥ s.lastT`, `stepIdleFlood` preserves ALL THREE invariants:
    timestamps stay ≤ `now`, `active` stays exact, and EVERY 24 h window `[T - 86400, T]`
    in the unpruned trace `emitted` has length ≤ 8. -/
theorem stepIdleFlood_preserves_inv (s : BudgetTrace) (now : Nat)
    (hinv : BudgetInv s) (hmono : s.lastT ≤ now) :
    BudgetInv (stepIdleFlood s now).2 := by
  have hprune : pruneWindow now s.active = s.emitted.filter (fun t => decide (now - t < DAY_S)) := by
    unfold pruneWindow
    rw [hinv.sync, filter_filter_eq]
    apply filter_congr_mem
    intro t ht
    have htle : t ≤ s.lastT := hinv.allLe t ht
    by_cases hnow : now - t < DAY_S
    · have hlast : s.lastT - t < DAY_S := by omega
      simp [hnow, hlast]
    · simp [hnow]
  simp only [stepIdleFlood]
  split
  · rename_i hlt
    refine ⟨?_, ?_, ?_⟩
    · intro t ht
      cases ht with
      | head => exact Nat.le_refl now
      | tail _ hmem => exact Nat.le_trans (hinv.allLe t hmem) hmono
    · have h0 : decide (0 < DAY_S) = true := by decide
      simp only [List.filter_cons, Nat.sub_self, h0, ↓reduceIte, hprune]
    · intro T
      unfold windowCount
      simp only [List.filter_cons]
      by_cases hT : now ≤ T ∧ T - now < DAY_S
      · have hcond : (decide (now ≤ T) && decide (T - now < DAY_S)) = true := by
          simp [hT.1, hT.2]
        simp only [hcond, ↓reduceIte, List.length_cons]
        have hsub :
            (s.emitted.filter (fun t => decide (t ≤ T) && decide (T - t < DAY_S))).length ≤
            (s.emitted.filter (fun t => decide (now - t < DAY_S))).length := by
          apply length_filter_imp
          intro t ht hpred
          have htle : t ≤ s.lastT := hinv.allLe t ht
          simp only [Bool.and_eq_true, decide_eq_true_eq] at hpred
          simp only [decide_eq_true_eq]
          omega
        rw [hprune] at hlt
        omega
      · have hcond : (decide (now ≤ T) && decide (T - now < DAY_S)) = false := by
          by_cases h1 : now ≤ T
          · have h2 : ¬(T - now < DAY_S) := fun hh => hT ⟨h1, hh⟩
            simp [h1, h2]
          · simp [h1]
        simp only [hcond, Bool.false_eq_true, ↓reduceIte]
        exact hinv.bound T
  · refine ⟨?_, ?_, hinv.bound⟩
    · intro t ht
      exact Nat.le_trans (hinv.allLe t ht) hmono
    · exact hprune

theorem runBudgetTrace_preserves_inv (nows : List Nat) (s : BudgetTrace)
    (hinv : BudgetInv s) (hmono : MonotoneFrom s.lastT nows) :
    BudgetInv (runBudgetTrace nows s) := by
  induction nows generalizing s with
  | nil => exact hinv
  | cons now rest ih =>
    simp only [runBudgetTrace, List.foldl_cons]
    have hstep := stepIdleFlood_preserves_inv s now hinv hmono.1
    have hlast : (stepIdleFlood s now).2.lastT = now := by
      simp only [stepIdleFlood]; split <;> rfl
    apply ih (stepIdleFlood s now).2 hstep
    rw [hlast]
    exact hmono.2

/-- Theorem 1b (Multi-Step Trace-Level Rolling 24 h IDLE Flood Budget):
    Starting from an empty budget at any time `t0`, for ANY monotone sequence of wake-up
    timestamps `nows` and ANY arbitrary wall-clock time `T : Nat`, the number of IDLE
    fallback floods emitted in `[T - 86400, T]` NEVER exceeds 8. -/
theorem runBudgetTrace_windowBound (t0 : Nat) (nows : List Nat) (hmono : MonotoneFrom t0 nows) :
    TraceWindowBound (runBudgetTrace nows { lastT := t0, active := [], emitted := [] }).emitted := by
  have h0 : BudgetInv { lastT := t0, active := [], emitted := [] } :=
    { allLe := fun _ h => nomatch h
      sync := rfl
      bound := fun _ => by simp [windowCount, IDLE_FLOOD_BUDGET] }
  exact (runBudgetTrace_preserves_inv nows { lastT := t0, active := [], emitted := [] } h0 hmono).bound

end LibreTag
