/-
  LibreTag formal model: the axiom check.
  SPDX-License-Identifier: MIT

  `lake build` fails here when any theorem or definition of the LibreTag modules depends on an axiom other
  than the three standard ones of Lean 4 (`propext`, `Classical.choice`, `Quot.sound`). A `sorry` shows up
  as `sorryAx` and `native_decide` as `Lean.ofReduceBool` or `Lean.trustCompiler`, so both fail the build.
-/
import Lean
import LibreTag.Budget
import LibreTag.Schedule
import LibreTag.Bridge
import LibreTag.Mailbox
import LibreTag.LadderOld
import LibreTag.Ladder
import LibreTag.Watchdog
import LibreTag.CmdOrder
import LibreTag.CmdOrderVectors
import LibreTag.QuietMeshVectors
import LibreTag.CmdRoundVectors
import LibreTag.Answer
import LibreTag.Claims
import LibreTag.Window

open Lean Elab Command

/-- Collect the axioms of every public theorem and definition whose module starts with `LibreTag`. -/
elab "#check_libretag_axioms" : command => do
  let env ← getEnv
  let allowed : List Name := [``propext, ``Classical.choice, ``Quot.sound]
  let mut thms : Nat := 0
  let mut defs : Nat := 0
  let mut used : Array Name := #[]
  let mut bad : Array (Name × Name) := #[]
  for (name, info) in env.constants.map₁ do
    let some idx := env.getModuleIdxFor? name | continue
    let mod := env.header.moduleNames[idx.toNat]!
    unless (`LibreTag).isPrefixOf mod do continue
    if name.isInternal then continue
    match info with
    | .thmInfo _ => thms := thms + 1
    | .defnInfo _ => defs := defs + 1
    | _ => continue
    let axs ← liftCoreM (collectAxioms name)
    for a in axs do
      unless used.contains a do used := used.push a
      unless allowed.contains a do bad := bad.push (name, a)
  unless bad.isEmpty do
    throwError "axioms outside the standard three: {bad}"
  logInfo m!"{thms} theorems and {defs} definitions checked; axioms used: {used.qsort Name.lt}"

#check_libretag_axioms

-- The main theorems, one by one (the output is part of the build log).
#print axioms LibreTag.runBudgetTrace_windowBound
#print axioms LibreTag.LT3.lt3_schedule_sound
#print axioms LibreTag.LT3.report_move_keeps_old_grid
#print axioms LibreTag.LT3.old_grid_three_slots
#print axioms LibreTag.LT3.at_most_two_grids
#print axioms LibreTag.LT3.second_move_drops_first_grid
#print axioms LibreTag.done_claim_needs_no_own_send
#print axioms LibreTag.Round.delayed_send_age
#print axioms LibreTag.Round.hint_only_delays
#print axioms LibreTag.Round.hint_never_settles
#print axioms LibreTag.Round.takeover_after_winner
#print axioms LibreTag.Round.wait_fits_window
#print axioms LibreTag.heltecInsertV2_cap
#print axioms LibreTag.heltecInsertV2_spam_never_evicts_owner
#print axioms LibreTag.heltecInsertV2_never_evicts_inflight
#print axioms LibreTag.copy0_never_unscoped_events
#print axioms LibreTag.ladder_reaches_every_level_any_cadence
#print axioms LibreTag.runEv_ok
#print axioms LibreTag.afterFlood_c_eq_py
#print axioms LibreTag.unscoped_gap
#print axioms LibreTag.flood_quietOk
#print axioms LibreTag.Legacy.old_ladder_daily_floods_stuck_at_0
#print axioms LibreTag.phase_watchdog_fresh_with_reset
#print axioms LibreTag.CmdOrder.execs_increasing
#print axioms LibreTag.CmdOrder.no_command_twice
#print axioms LibreTag.CmdOrder.never_older_after_newer
#print axioms LibreTag.CmdOrder.behind_never_runs
#print axioms LibreTag.CmdOrder.executed_never_again
#print axioms LibreTag.CmdOrder.take_idempotent
#print axioms LibreTag.CmdOrder.wrap_255_to_1
#print axioms LibreTag.CmdOrder.stale_within_window
#print axioms LibreTag.CmdOrder.old_looks_new_after_128
#print axioms LibreTag.CmdOrder.nextSeq_new_for_tag
#print axioms LibreTag.CmdOrder.superseded_never_runs
#print axioms LibreTag.CmdOrder.confirmed_was_executed
#print axioms LibreTag.CmdOrder.requeue_only_without_gap
#print axioms LibreTag.Answer.no_lost_retry
#print axioms LibreTag.Answer.timed_send_then_no_second_command
#print axioms LibreTag.Answer.take_core
#print axioms LibreTag.Answer.cmd_ack_three_reports
#print axioms LibreTag.Claim.one_winner
#print axioms LibreTag.AckRank.near_wins
#print axioms LibreTag.Window.fallback_in_window
#print axioms LibreTag.Keep.app_keep_was_predicted
