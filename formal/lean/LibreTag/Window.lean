/-
  LibreTag formal model: timed sends against the listening slots, and the KEEP_ANCHOR prediction
  (PROTOCOL.md 2.6, 3.3, 3.4)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 11. A timed command lands in the slot's window

Times in ms, relative to the tag's own `t_k`. The tag listens from `-(g + 1000 e)` to `1000 W + g`
(`lt_slot_open_ms`, `lt_slot_close_ms`), with `g = 2000 + off / 10` ms for a slot `off` seconds after the
anchor (`lt_check_guard_ms`: 2 s and 100 ppm). The sender aims at `t_k + 1 s` on its own clock and sends the
fallback flood 12 s later. `err` is what its `t_k` differs from the tag's: clock drift since the anchor and
the error of the receive time it counts from. `lead`: it counts from the hello or routed copy, which went out
that much before the flood that set the tag's grid. `air`: from the send to the end of reception. -/

namespace Window

def guardMs (off : Nat) : Nat := 2000 + off / 10
def openMs (off e : Nat) : Int := -((guardMs off : Int) + 1000 * e)
def closeMs (off W : Nat) : Int := 1000 * W + guardMs off

def SEND_AFTER_MS : Nat := 1000
def FALLBACK_MS : Nat := 12000

/-- When the frame has arrived, on the tag's clock. `wait` is 0 or the 12 s of the fallback. -/
def arrival (err : Int) (lead air wait : Nat) : Int := SEND_AFTER_MS + err - lead + wait + air

/-- Theorem 11a: with an error inside the guard (2 s and 100 ppm), the command starts after the window opens
    and is received before it closes, when it needs at most `W - 1` seconds. `e` covers the lead of a
    sender that had only the first copy, as the tag computes it (rounded up to whole seconds). -/
theorem send_in_window (off W e lead air : Nat) (err : Int) (hlo : -(guardMs off : Int) ≤ err)
    (hhi : err ≤ guardMs off) (hlead : lead ≤ 1000 * e) (hair : SEND_AFTER_MS + air ≤ 1000 * W) :
    openMs off e ≤ arrival err lead 0 0 ∧ arrival err lead air 0 ≤ closeMs off W := by
  unfold openMs closeMs arrival SEND_AFTER_MS at *; omega

/-- Theorem 11b: the fallback flood 12 s later is received inside the window when it needs at most `W - 13`
    seconds: 17 s with the default window of 30 s. -/
theorem fallback_in_window (off W e lead air : Nat) (err : Int) (hlo : -(guardMs off : Int) ≤ err)
    (hhi : err ≤ guardMs off) (hlead : lead ≤ 1000 * e)
    (hair : SEND_AFTER_MS + FALLBACK_MS + air ≤ 1000 * W) :
    openMs off e ≤ arrival err lead 0 FALLBACK_MS ∧ arrival err lead air FALLBACK_MS ≤ closeMs off W := by
  unfold openMs closeMs arrival SEND_AFTER_MS FALLBACK_MS at *; omega

/-- The numbers for a slot 24 h after the anchor: 10.64 s of guard on each side. A sender whose error is
    larger than the guard can miss the opening of the window: with 12 s it is early. -/
theorem window_examples :
    guardMs 86400 = 10640 ∧ openMs 86400 0 = -10640 ∧ closeMs 86400 30 = 40640 ∧
    arrival (-12000) 0 0 0 < openMs 86400 0 := by decide

end Window

/-! ## 12. KEEP_ANCHOR: the app's decision and the tag's prediction

The tag writes `next_in` of a hello before the ACK comes, so it predicts whether the app will set
KEEP_ANCHOR (main_tracker.cpp, `reanchor`). The app decides in `shouldKeepAnchor` (Kotlin and JavaScript). A
wrong prediction only shifts `next_in`; the app reads the grid from the next `anchor_delta`. -/

namespace Keep

def MAX_AGE_MS : Nat := 6 * 3600 * 1000
def BUDGET_MS : Nat := 20 * 3600 * 1000

/-- What the hello or routed copy says and what the tag knows when it sends it. `gridOk`: a valid anchor whose
    grid matches the settings (else the report has SCHED_MISMATCH or `anchor_delta` 0). -/
structure Hello where
  idle : Bool
  boot : Bool
  cmdAck : Bool
  mustFlood : Bool
  gridOk : Bool
  deriving DecidableEq, Repr

def Hello.plain (h : Hello) : Bool := h.idle && !h.boot && !h.cmdAck && !h.mustFlood && h.gridOk

/-- `!reanchor`: the tag expects KEEP_ANCHOR. Its times are whole seconds. -/
def tagPredictsKeep (h : Hello) (ageS nextS : Nat) : Bool :=
  h.plain && decide (ageS < 6 * 3600) && decide (ageS + nextS < 20 * 3600)

/-- `shouldKeepAnchor`; `known`: the app knows `A` and has a `via` of it. Its age is in ms. -/
def appKeeps (h : Hello) (known : Bool) (ageMs nextS : Nat) : Bool :=
  h.plain && known && decide (ageMs < MAX_AGE_MS) && decide (ageMs + nextS * 1000 < BUDGET_MS)

/-- Theorem 12a: when the app sets KEEP_ANCHOR the tag had predicted it, as long as the app's age of the
    anchor is not below the tag's and the `next_in` it read is not below the tag's value. -/
theorem app_keep_was_predicted (h : Hello) (known : Bool) (ageMs nextApp ageS nextTag : Nat)
    (hage : ageS * 1000 ≤ ageMs) (hnext : nextTag ≤ nextApp) (hk : appKeeps h known ageMs nextApp = true) :
    tagPredictsKeep h ageS nextTag = true := by
  unfold appKeeps at hk
  unfold tagPredictsKeep
  simp only [Bool.and_eq_true] at hk
  have h6 := of_decide_eq_true hk.1.2
  have h20 := of_decide_eq_true hk.2
  unfold MAX_AGE_MS at h6
  unfold BUDGET_MS at h20
  have a1 : ageS < 6 * 3600 := by omega
  have a2 : ageS + nextTag < 20 * 3600 := by omega
  rw [hk.1.1.1, decide_eq_true a1, decide_eq_true a2]
  rfl

/-- Theorem 12b: the other way round the app needs `A` with a `via`, and `slack` ms of room for the report's
    delay and for the rounding of `next_in` (steps of 30 s and 15 min: up to 450 s too high). -/
theorem predicted_keep_is_kept (h : Hello) (ageMs nextApp ageS nextTag slack : Nat)
    (hd : ageMs + nextApp * 1000 ≤ ageS * 1000 + nextTag * 1000 + slack) (hd1 : ageMs ≤ ageS * 1000 + slack)
    (hp : h.plain = true) (h6 : ageS * 1000 + slack < MAX_AGE_MS)
    (h20 : ageS * 1000 + nextTag * 1000 + slack < BUDGET_MS) :
    tagPredictsKeep h ageS nextTag = true ∧ appKeeps h true ageMs nextApp = true := by
  unfold tagPredictsKeep appKeeps
  unfold MAX_AGE_MS BUDGET_MS at *
  have a1 : ageS < 6 * 3600 := by omega
  have a2 : ageS + nextTag < 20 * 3600 := by omega
  have a3 : ageMs < 6 * 3600 * 1000 := by omega
  have a4 : ageMs + nextApp * 1000 < 20 * 3600 * 1000 := by omega
  rw [hp, decide_eq_true a1, decide_eq_true a2, decide_eq_true a3, decide_eq_true a4]
  exact ⟨rfl, rfl⟩

/-- The two can differ near the 20 h limit: an anchor 5 h old and a next report in 14 h 59 min 40 s. The byte
    says 15 h, so the tag expects KEEP_ANCHOR and the app does not set it. -/
theorem keep_edge_example :
    let h : Hello := ⟨true, false, false, false, true⟩
    tagPredictsKeep h (5 * 3600) 53980 = true ∧ appKeeps h true (5 * 3600 * 1000) 54000 = false := by decide

end Keep

end LibreTag
