/-
  LibreTag formal model: phase watchdog across sleep (patch 0077)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 6. Phase Watchdog Across Sleep (firmware 0.11.1, patch 0077)

`phase_deadline()` runs on a 5 s timer that stops in sleep (`PH_SLEEP`). Without clearing `phase_was`
at wake-up, two consecutive wake-ups that enter the same phase (e.g. a listen-only `PH_CHECK` after a
`PH_CHECK` 30 min earlier) look like one phase lasting the whole sleep interval and stall after 5 s. -/

structure PhaseWatchdog where
  phaseWas : Option Nat
  phaseMs : Nat
  deriving DecidableEq, Repr

def phaseTick (w : PhaseWatchdog) (phase now lim : Nat) : Bool × PhaseWatchdog :=
  if w.phaseWas == some phase then
    if now - w.phaseMs ≥ lim then (true, { w with phaseMs := now })
    else (false, w)
  else
    (false, { phaseWas := some phase, phaseMs := now })

/-- Patch 0077 (`start_report`): clear `phase_was` at every wake-up. -/
def wakeReset (w : PhaseWatchdog) : PhaseWatchdog :=
  { w with phaseWas := none }

/-- Theorem 6a (counterexample to 0.11.0): without `wakeReset`, sleeping longer than `lim` between two
    wake-ups that enter the same phase `p` always triggers a false stall on the first tick. -/
theorem phase_watchdog_bug_without_reset (p t0 t1 lim : Nat) (hsleep : t1 - t0 ≥ lim) :
    (phaseTick ⟨some p, t0⟩ p t1 lim).1 = true := by
  simp [phaseTick, hsleep]

/-- Theorem 6b (patch 0077 soundness): with `wakeReset`, the first tick of a wake-up never stalls and
    arms `phaseMs := t1`, so any subsequent tick before `t1 + lim` never stalls either. -/
theorem phase_watchdog_fresh_with_reset (w : PhaseWatchdog) (p t1 t2 lim : Nat)
    (hwithin : t2 - t1 < lim) :
    let (s1, w1) := phaseTick (wakeReset w) p t1 lim
    s1 = false ∧ (phaseTick w1 p t2 lim).1 = false := by
  have hge : ¬ (t2 - t1 ≥ lim) := by omega
  simp [wakeReset, phaseTick, hge]

end LibreTag
