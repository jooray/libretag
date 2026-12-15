/-
  LibreTag LT3 / Quiet Mesh: formal protocol model and machine-checked proofs (Lean 4)
  Target release: firmware 0.11.2, app 0.17.1.
  SPDX-License-Identifier: MIT

  The theorems are about the transition functions written below, not directly about the C, Kotlin,
  Python or JavaScript sources. The executable model in formal/model/ binds the app's anchor rule to
  host/src/libretag/quietmesh.py and runs adversarial scenarios against all actors; the shared vectors in
  docs/vectors/ tie the implementations together.

  Proven (0 sorry, standard axioms only):
    1. Rolling 24 h IDLE flood budget: for any monotone sequence of wake-up times, every 24 h window of
       the full trace holds at most 8 IDLE fallback floods (events and command answers are outside the
       budget; the counter is in RAM and restarts at boot, PROTOCOL.md 2.5).
    2. LT3 schedule soundness: the app's anchor state, computed only from the reports it receives
       (anchor_delta, SCHED_MISMATCH, MUST_FLOOD, sched_cfg, copy kind), its own ACKs and its own clock,
       never claims a grid the tag does not listen on. An inductive invariant over arbitrary traces with
       dropped copies, ACKs and notes, any KEEP_ANCHOR policy and schedule changes (SET_IDLE or USB
       console), plus counterexamples showing that the MUST_FLOOD candidate rule, the time limit on the
       claim, and the ACK-note precondition are each needed.
    3. Bridge command lifecycle (P1.1 unsent group close, P1.2 failed TX retry, P1.3 done-claim rejection,
       P1.4 zero-hop overhearing).
    4. Heltec bounded-RAM eviction (MB_CAP = 24): capacity bound, spam never evicts an owner entry, timed
       entries never evict untimed owner entries.
    5. Flood-scope ladder. 0.11.1: evidence keeps the level, the level stays in range, unscoped only
       when allowed, a tag without ACKs cycles through its scoped levels; counterexamples: with a repeat
       as evidence (0.11.0) the tag never leaves its level, and with the 24 h reset a tag that floods
       once a day never leaves level 0 (review F1). 0.11.2, final (Section 5.3, the whole state of
       `lt_ladder_t` and the step the tag runs per flood): without evidence copy 0 visits every scoped
       level within m + 1 floods at any cadence, a proven level survives one miss, a failed 24 h probe
       sends copy 10 at the proven level, an answered one is adopted, more evidence at the same level
       keeps the probe clock.
    6. Phase watchdog across sleep (patch 0077).
    7. Quiet ladder and unscoped (0.11.2), about the same step function: copy 0 is never unscoped, a
       quiet ladder stays quiet until an answer and sends no copy 10 outside LOST except the unscoped
       one, one unanswered round never makes a ladder quiet, an unattributed answer proves nothing.
    8. The tag's answer to a command (firmware 0.11.4, bridges 0.8.3): a regular report can follow the
       one before by just the listen window, so no time rule tells the answer apart (counterexamples);
       waiting for the owner's deletion never drops a retry and sends no second command when the app
       deleted in time; a repeat in the window of a report that carried CMD_ACK makes no extra report
       and keeps the confirmation pending.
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


/-! ## 2. LT3 schedule soundness: an oracle-free app over arbitrary traces with drops

  The app's anchor state is computed only from what it observes: the reports it receives
  (`anchor_delta`, `SCHED_MISMATCH`, `MUST_FLOOD`, `sched_cfg`, copy kind) and its own ACKs. It never reads the
  tag's state. The theorem says that whenever the app claims an exact schedule, the tag listens on that grid.

  Abstraction: a grid is `(n, cfg)`, the anchor report and the schedule configuration (`interval_min`,
  `report_every`) it runs. Its `t0` is the first transmission time of report `n`, which tag and app agree on up
  to the early window `e` and the guard of PROTOCOL.md 2.6 (checked with real times by the executable model).
  Time is counted in slots (`tick`). The app's `due` is the slot of the next report announced by `next_in` in
  the last report it received; `since` counts slots since then. The app's own clock gives both.

  The tag's ghost counter `lag` counts anchor moves the app has had no sign of: floods whose every copy it
  missed, and which no report it received announced (`MUST_FLOOD`). It is never read by the app. -/

namespace LT3

def DELTA_STALE : Nat := 65535
def SEEN_KEEP : Nat := 64
def PREV_GRID_SLOTS : Nat := 3

/-- A schedule grid: anchor report `n` and the schedule configuration `cfg` it runs. -/
structure Grid where
  n : Nat
  cfg : Nat
  deriving DecidableEq, Repr

/-- The tag (main_tracker.cpp, quietmesh.TagSchedule). `lag` is a ghost variable for the proof only. -/
structure Tag where
  anchor : Option Grid
  prev : Option Grid
  prevLeft : Nat
  cfg : Nat
  lastN : Nat
  lag : Nat
  deriving DecidableEq, Repr

/-- The tag listens on `g`: its anchor grid, or the previous grid while its slots last. -/
def Tag.isActive (t : Tag) (g : Grid) : Prop :=
  t.anchor = some g ∨ (t.prev = some g ∧ 0 < t.prevLeft)

instance (t : Tag) (g : Grid) : Decidable (t.isActive g) := by
  unfold Tag.isActive; infer_instance

/-- `anchor_delta` of report `n` (lt_sched_anchor_delta_for): 0 no anchor, else `n - n_a`, 65535 stale. -/
def Tag.delta (t : Tag) (n : Nat) : Nat :=
  match t.anchor with
  | none => 0
  | some a => if n ≤ a.n then 0 else min (n - a.n) DELTA_STALE

/-- `SCHED_MISMATCH` (main_tracker.cpp sched_mismatch): the anchor grid runs another schedule than cfg. -/
def Tag.mismatch (t : Tag) : Bool :=
  match t.anchor with
  | none => false
  | some a => a.cfg != t.cfg

/-- The app: quietmesh.AppAnchor (`a`, at most one candidate, `known`, `last_n`, `seen`) plus its clock. -/
structure App where
  a : Option Grid
  cand : Option Grid
  known : Bool
  lastN : Nat
  seen : List Nat
  since : Nat
  due : Nat
  deriving DecidableEq, Repr

def hasN (o : Option Grid) (m : Nat) : Bool :=
  match o with
  | some g => g.n == m
  | none => false

/-- `AppAnchor.on_report`, first sighting of report `n` (`n > last_n`). -/
def App.first (app : App) (n : Nat) (flood : Bool) (delta : Nat) (mm : Bool) (cfg : Nat)
    (live : Bool) (due : Nat) : App :=
  let seen' := (n :: app.seen).filter (fun k => decide (n ≤ k + SEEN_KEEP))
  if flood then
    { a := some ⟨n, cfg⟩, cand := none, known := true, lastN := n, seen := seen', since := 0, due := due }
  else
    let res : Option Grid :=
      if mm || delta == 0 || decide (DELTA_STALE ≤ delta) then none
      else if hasN app.a (n - delta) || hasN app.cand (n - delta) || seen'.contains (n - delta) then
        some ⟨n - delta, cfg⟩
      else none
    { a := res, cand := (if live && !hasN res n then some ⟨n, cfg⟩ else none), known := res.isSome,
      lastN := n, seen := seen', since := 0, due := due }

/-- `AppAnchor.on_report`, a further copy of the newest report (`n = last_n`). -/
def App.again (app : App) (n : Nat) (flood : Bool) (cfg : Nat) (live : Bool) : App :=
  if flood then
    { app with a := (if hasN app.a n then app.a else some ⟨n, cfg⟩), cand := none, known := true }
  else if live && !hasN app.cand n && !hasN app.a n then
    { app with cand := some ⟨n, cfg⟩ }
  else app

/-- `AppAnchor.on_report` (quietmesh.py, LT3): older reports are history only. -/
def App.onReport (app : App) (n : Nat) (flood : Bool) (delta : Nat) (mm : Bool) (cfg : Nat)
    (live : Bool) (due : Nat) : App :=
  if n < app.lastN then app
  else if n = app.lastN then app.again n flood cfg live
  else app.first n flood delta mm cfg live due

/-- What the UI claims as the exact schedule: `A` while known, no candidate pending, and the announced next
    report not yet overdue by a full slot (`since ≤ due`). -/
def App.claims (app : App) : Option Grid :=
  if app.known && app.cand.isNone && decide (app.since ≤ app.due) then app.a else none

/-- One report of the tag and what happens in its listen window. Every field is chosen by the
    environment (radio, relays, other controllers, the app's own choices); `Rep.valid` restricts them. -/
structure Rep where
  n : Nat
  floodFirst : Bool   -- the first copy is a flood (FAR tag); else a hello or routed copy
  mf : Bool           -- MUST_FLOOD on the hello or routed copy
  obs : Bool          -- the app received the first copy (live)
  ackSent : Bool      -- the app sent a live ACK
  keep : Bool         -- ... with KEEP_ANCHOR (any policy: the theorem does not depend on it)
  ackOk : Bool        -- the ACK reached the tag
  foreign : Bool      -- another controller's re-anchoring ACK reached the tag first; its bridge note reached the app
  floodObs : Bool     -- the app received a flood copy of the report (when the tag flooded)
  due : Nat           -- next_in of this report, in slots
  deriving DecidableEq, Repr

/-- The tag floods report `r.n`: its first copy is a flood, or MUST_FLOOD and no ACK in the window. -/
def tagFloods (r : Rep) : Bool :=
  r.floodFirst || (r.mf && !r.foreign && !r.ackOk)

/-- TagSchedule.on_flood_sent: the anchor moves to `n`, the old anchor stays 3 slots as `prev`. -/
def Tag.flood (t : Tag) (n : Nat) : Tag :=
  match t.anchor with
  | some a => { t with anchor := some ⟨n, t.cfg⟩, prev := some a, prevLeft := PREV_GRID_SLOTS }
  | none => { t with anchor := some ⟨n, t.cfg⟩ }

/-- An ACK in the window of report `n` that re-anchors (TagSchedule.on_window_ack): anchor `n`, no `prev`. -/
def Tag.reanchor (t : Tag) (n : Nat) : Tag :=
  { t with anchor := some ⟨n, t.cfg⟩, prev := none, prevLeft := 0 }

/-- The tag's side of a report (main_tracker.cpp): flood, ACK with or without KEEP_ANCHOR (honoured only on
    a valid anchor whose grid matches cfg), a foreign ACK, or nothing. -/
def Tag.report (t : Tag) (r : Rep) : Tag :=
  let t0 := { t with lastN := r.n }
  if r.floodFirst then
    let t1 := t0.flood r.n
    if r.foreign || (r.ackOk && !r.keep) then { t1 with prev := none, prevLeft := 0 } else t1
  else if r.foreign then t0.reanchor r.n
  else if r.ackOk then
    (if r.keep && t.anchor.isSome && !t.mismatch then t0 else t0.reanchor r.n)
  else if r.mf then t0.flood r.n
  else t0

/-- The app's side of a report: the PWA/Android call sequence (on_report, then on_report again with
    live_ack for a candidate, then the flood copy if it comes). `mfRule`: MUST_FLOOD makes `n` a candidate.
    A note naming another controller's ACK makes `n` a candidate when our own ACK was KEEP_ANCHOR. -/
def App.report (mfRule : Bool) (t : Tag) (app : App) (r : Rep) : App :=
  let d := t.delta r.n
  let mm := t.mismatch
  let c := t.cfg
  if r.obs then
    let a1 := app.onReport r.n r.floodFirst d mm c false r.due
    let live := !r.floodFirst && ((r.ackSent && !r.keep) || (mfRule && r.mf) || (r.foreign && r.keep))
    let a2 := if live then a1.onReport r.n false d mm c true r.due else a1
    if tagFloods r && !r.floodFirst && r.floodObs then a2.onReport r.n true d mm c false r.due else a2
  else if tagFloods r && r.floodObs then app.onReport r.n true d mm c false r.due
  else app

/-- The ghost `lag`: reset by any report the app received; one more for a flood it missed entirely. -/
def nextLag (t : Tag) (r : Rep) : Nat :=
  if r.obs || (tagFloods r && r.floodObs) then 0
  else if tagFloods r then t.lag + 1 else t.lag

inductive Step where
  | report (r : Rep)
  /-- A slot passes: the previous grid loses a slot; the app's clock moves on. -/
  | tick
  /-- The tag's schedule configuration changes: SET_IDLE, or an unannounced USB console edit. -/
  | cfgChange (c : Nat)
  deriving DecidableEq, Repr

def step (mfRule : Bool) (s : Tag × App) : Step → Tag × App
  | .report r => ({ s.1.report r with lag := nextLag s.1 r }, App.report mfRule s.1 s.2 r)
  | .tick => ({ s.1 with prevLeft := s.1.prevLeft - 1 }, { s.2 with since := s.2.since + 1 })
  | .cfgChange c => ({ s.1 with cfg := c }, s.2)

/-- What the environment may do. Report counters grow; the app ACKs only what it received; a foreign ACK is
    covered when the app ACKed the report itself and got the bridge's note. A flood the app misses entirely is
    no earlier than the next report the app was told of, and such floods are at least one slot apart. -/
def Step.valid (t : Tag) (app : App) : Step → Prop
  | .report r =>
      t.lastN < r.n ∧ (r.ackSent = true → r.obs = true) ∧ (r.ackOk = true → r.ackSent = true) ∧
      (r.foreign = true → r.obs = true ∧ r.ackSent = true) ∧
      (tagFloods r = true → r.obs = false → r.floodObs = false → t.lag + app.due ≤ app.since)
  | _ => True

def run (mfRule : Bool) (s : Tag × App) (acts : List Step) : Tag × App :=
  acts.foldl (step mfRule) s

def ValidRun (mfRule : Bool) : (Tag × App) → List Step → Prop
  | _, [] => True
  | s, act :: rest => act.valid s.1 s.2 ∧ ValidRun mfRule (step mfRule s act) rest

/-- The inductive invariant. With no unseen move the app's grid is the tag's anchor; with one, it is the
    tag's previous grid and that grid has slots left until the app's claim expires. -/
structure Inv (t : Tag) (app : App) : Prop where
  lastN : app.lastN ≤ t.lastN
  lagDue : 1 ≤ t.lag → app.due + t.lag ≤ app.since + 1
  exact : ∀ g, app.known = true → app.cand = none → app.a = some g → t.lag = 0 → t.anchor = some g
  prevOk : ∀ g, app.known = true → app.cand = none → app.a = some g → t.lag = 1 →
    t.prev = some g ∧ app.due + PREV_GRID_SLOTS ≤ t.prevLeft + app.since

/-! ### Lemmas about the app's report handling -/

@[simp] theorem hasN_none (m : Nat) : hasN none m = false := rfl

theorem onReport_first (app : App) (n : Nat) (fl : Bool) (d : Nat) (mm : Bool) (c : Nat) (lv : Bool)
    (due : Nat) (h : app.lastN < n) :
    app.onReport n fl d mm c lv due = app.first n fl d mm c lv due := by
  unfold App.onReport
  have h1 : ¬ n < app.lastN := by omega
  have h2 : ¬ n = app.lastN := by omega
  simp [h1, h2]

theorem onReport_again (app : App) (n : Nat) (fl : Bool) (d : Nat) (mm : Bool) (c : Nat) (lv : Bool)
    (due : Nat) (h : app.lastN = n) :
    app.onReport n fl d mm c lv due = app.again n fl c lv := by
  unfold App.onReport
  subst h
  simp

@[simp] theorem first_lastN (app : App) (n : Nat) (fl : Bool) (d : Nat) (mm : Bool) (c : Nat) (lv : Bool)
    (due : Nat) : (app.first n fl d mm c lv due).lastN = n := by
  unfold App.first; cases fl <;> simp

@[simp] theorem again_lastN (app : App) (n : Nat) (fl : Bool) (c : Nat) (lv : Bool) :
    (app.again n fl c lv).lastN = app.lastN := by
  unfold App.again; split <;> (try split) <;> rfl

@[simp] theorem first_flood_a (app : App) (n d : Nat) (mm : Bool) (c : Nat) (lv : Bool) (due : Nat) :
    (app.first n true d mm c lv due).a = some ⟨n, c⟩ := by simp [App.first]

@[simp] theorem first_flood_cand (app : App) (n d : Nat) (mm : Bool) (c : Nat) (lv : Bool) (due : Nat) :
    (app.first n true d mm c lv due).cand = none := by simp [App.first]

@[simp] theorem first_flood_known (app : App) (n d : Nat) (mm : Bool) (c : Nat) (lv : Bool) (due : Nat) :
    (app.first n true d mm c lv due).known = true := by simp [App.first]

@[simp] theorem first_cheap_cand (app : App) (n d : Nat) (mm : Bool) (c : Nat) (due : Nat) :
    (app.first n false d mm c false due).cand = none := by simp [App.first]

@[simp] theorem again_flood_cand (app : App) (n c : Nat) (lv : Bool) :
    (app.again n true c lv).cand = none := by simp [App.again]

@[simp] theorem again_flood_known (app : App) (n c : Nat) (lv : Bool) :
    (app.again n true c lv).known = true := by simp [App.again]

theorem again_flood_a (app : App) (n c : Nat) (lv : Bool) (hno : hasN app.a n = false) :
    (app.again n true c lv).a = some ⟨n, c⟩ := by
  simp [App.again, hno]

theorem again_live (app : App) (n c : Nat) (hno : hasN app.a n = false) (hc : app.cand = none) :
    app.again n false c true = { app with cand := some ⟨n, c⟩ } := by
  simp [App.again, hno, hc]

/-- A hello or routed copy seen first resolves `A` only to a report before `n`. -/
theorem first_cheap_a_lt (app : App) (n d : Nat) (mm : Bool) (c : Nat) (lv : Bool) (due : Nat) (g : Grid)
    (hn : 0 < n) (h : (app.first n false d mm c lv due).a = some g) : g.n < n := by
  unfold App.first at h
  simp only [Bool.false_eq_true, ↓reduceIte] at h
  split at h
  · simp at h
  · rename_i hc
    split at h
    · simp only [Option.some.injEq] at h
      subst h
      have hd : d ≠ 0 := by
        intro h0; apply hc; simp [h0]
      show n - d < n
      omega
    · simp at h

theorem first_cheap_noN (app : App) (n d : Nat) (mm : Bool) (c : Nat) (lv : Bool) (due : Nat)
    (hn : 0 < n) : hasN (app.first n false d mm c lv due).a n = false := by
  cases h : (app.first n false d mm c lv due).a with
  | none => rfl
  | some g =>
    have := first_cheap_a_lt app n d mm c lv due g hn h
    simp only [hasN, beq_eq_false_iff_ne, ne_eq]
    omega

/-- The heart of LT3: a resolved `A` from a hello or routed copy is exactly the tag's anchor. -/
theorem first_cheap_exact (app : App) (t : Tag) (n : Nat) (lv : Bool) (due : Nat) (g : Grid)
    (h : (app.first n false (t.delta n) t.mismatch t.cfg lv due).a = some g) :
    t.anchor = some g ∧ t.mismatch = false := by
  unfold App.first at h
  simp only [Bool.false_eq_true, ↓reduceIte] at h
  split at h
  · simp at h
  · rename_i hc
    split at h
    · simp only [Option.some.injEq] at h
      subst h
      simp only [Bool.or_eq_true, beq_iff_eq, decide_eq_true_eq, not_or] at hc
      obtain ⟨⟨hmm, hd0⟩, hst⟩ := hc
      unfold Tag.delta at hd0 hst ⊢
      unfold Tag.mismatch at hmm
      cases ha : t.anchor with
      | none => simp [ha] at hd0
      | some a =>
        simp only [ha] at hd0 hst hmm ⊢
        have hle : ¬ n ≤ a.n := by intro hh; simp [hh] at hd0
        simp only [hle, ↓reduceIte] at hd0 hst ⊢
        have hmin : min (n - a.n) DELTA_STALE = n - a.n := by
          unfold DELTA_STALE at hst ⊢; omega
        rw [hmin]
        have hcfg : a.cfg = t.cfg := by simpa using hmm
        refine ⟨?_, by simp [Tag.mismatch, ha, hcfg]⟩
        have hn : n - (n - a.n) = a.n := by omega
        rw [hn, ← hcfg]
    · simp at h

/-! ### Lemmas about the tag -/

@[simp] theorem flood_anchor (t : Tag) (n : Nat) : (t.flood n).anchor = some ⟨n, t.cfg⟩ := by
  unfold Tag.flood; cases t.anchor <;> rfl

@[simp] theorem flood_lastN (t : Tag) (n : Nat) : (t.flood n).lastN = t.lastN := by
  unfold Tag.flood; cases t.anchor <;> rfl

theorem flood_prev (t : Tag) (n : Nat) (a : Grid) (h : t.anchor = some a) :
    (t.flood n).prev = some a ∧ (t.flood n).prevLeft = PREV_GRID_SLOTS := by
  unfold Tag.flood; rw [h]; exact ⟨rfl, rfl⟩

@[simp] theorem reanchor_anchor (t : Tag) (n : Nat) : (t.reanchor n).anchor = some ⟨n, t.cfg⟩ := rfl

@[simp] theorem reanchor_lastN (t : Tag) (n : Nat) : (t.reanchor n).lastN = t.lastN := rfl

theorem tag_report_lastN (t : Tag) (r : Rep) : (t.report r).lastN = r.n := by
  unfold Tag.report
  cases r.floodFirst <;> cases r.foreign <;> cases r.ackOk <;> cases r.keep <;> cases r.mf <;>
    simp <;> split <;> simp

/-! ### Preservation -/

theorem tick_preserves (t : Tag) (app : App) (h : Inv t app) :
    Inv { t with prevLeft := t.prevLeft - 1 } { app with since := app.since + 1 } := by
  refine ⟨h.lastN, ?_, ?_, ?_⟩
  · intro hl; have := h.lagDue hl; simp only at this ⊢; omega
  · intro g hk hc ha hl; exact h.exact g hk hc ha hl
  · intro g hk hc ha hl
    obtain ⟨hp, hs⟩ := h.prevOk g hk hc ha hl
    refine ⟨hp, ?_⟩
    simp only at hs ⊢
    omega

theorem cfg_preserves (t : Tag) (app : App) (c : Nat) (h : Inv t app) :
    Inv { t with cfg := c } app :=
  ⟨h.lastN, h.lagDue, h.exact, h.prevOk⟩

/-- The app's handling of a report it received, written out: first sighting, the candidate, the flood copy. -/
theorem report_obs_eq (mfRule : Bool) (t : Tag) (app : App) (r : Rep) (hobs : r.obs = true)
    (hlt : app.lastN < r.n) :
    App.report mfRule t app r =
      (let a1 := app.first r.n r.floodFirst (t.delta r.n) t.mismatch t.cfg false r.due
       let a2 := if (!r.floodFirst && ((r.ackSent && !r.keep) || (mfRule && r.mf) || (r.foreign && r.keep)))
         then a1.again r.n false t.cfg true else a1
       if tagFloods r && !r.floodFirst && r.floodObs then a2.again r.n true t.cfg false else a2) := by
  unfold App.report
  simp only [hobs, ↓reduceIte]
  rw [onReport_first _ _ _ _ _ _ _ _ hlt]
  split <;> split <;> simp only [onReport_again, first_lastN, again_lastN]

theorem report_obs_lastN (mfRule : Bool) (t : Tag) (app : App) (r : Rep) (hobs : r.obs = true)
    (hlt : app.lastN < r.n) : (App.report mfRule t app r).lastN = r.n := by
  rw [report_obs_eq mfRule t app r hobs hlt]
  simp only
  split <;> split <;> simp

/-- A report the app received: afterwards the app's claim, if any, is exactly the tag's anchor. -/
theorem report_obs_exact (t : Tag) (app : App) (r : Rep) (hv : (Step.report r).valid t app)
    (hlast : app.lastN ≤ t.lastN) (hobs : r.obs = true) (g : Grid)
    (hc : (App.report true t app r).cand = none)
    (ha : (App.report true t app r).a = some g) :
    (t.report r).anchor = some g := by
  obtain ⟨hn, hsent, hok, hfor, _⟩ := hv
  have hlt : app.lastN < r.n := by omega
  have hpos : 0 < r.n := by omega
  rw [report_obs_eq true t app r hobs hlt] at hc ha
  simp only at hc ha
  cases hff : r.floodFirst with
  | true =>
    -- the first copy is a flood: A = (n, cfg); the tag's anchor is n whatever the ACK did
    simp only [hff, tagFloods, Bool.not_true, Bool.false_and, Bool.and_false, Bool.false_eq_true,
      ↓reduceIte, first_flood_a, Option.some.injEq] at ha
    subst ha
    unfold Tag.report
    simp only [hff, ↓reduceIte]
    split <;> simp
  | false =>
    have hno := first_cheap_noN app r.n (t.delta r.n) t.mismatch t.cfg false r.due hpos
    have hc1 := first_cheap_cand app r.n (t.delta r.n) t.mismatch t.cfg r.due
    simp only [hff, Bool.not_false, Bool.true_and, Bool.and_true, Bool.true_and] at hc ha
    by_cases hlive : ((r.ackSent && !r.keep) || r.mf || (r.foreign && r.keep)) = true
    · -- a candidate was added: only a flood copy of n clears it, and then A = n = the tag's anchor
      simp only [hlive, ↓reduceIte, again_live _ _ _ hno hc1] at hc ha
      by_cases hfl : (tagFloods r && r.floodObs) = true
      · simp only [hfl, ↓reduceIte] at ha
        simp only [App.again, hno, Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at ha
        subst ha
        simp only [Bool.and_eq_true, tagFloods, hff, Bool.false_or] at hfl
        obtain ⟨⟨⟨hmf, hnf⟩, hna⟩, _⟩ := hfl
        simp only [Bool.not_eq_true'] at hnf hna
        unfold Tag.report
        simp [hff, hnf, hna, hmf]
      · simp only [hfl, Bool.false_eq_true, ↓reduceIte] at hc
        simp at hc
    · simp only [hlive, Bool.false_eq_true, ↓reduceIte] at hc ha
      simp only [Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true', not_or, not_and] at hlive
      obtain ⟨⟨hnotre, hnmf⟩, hnfk⟩ := hlive
      have hmf : r.mf = false := by simpa using hnmf
      have hfl : tagFloods r = false := by simp [tagFloods, hff, hmf]
      simp only [hfl, Bool.false_and, Bool.false_eq_true, ↓reduceIte] at ha
      have hex := first_cheap_exact app t r.n false r.due g ha
      have hnfor : r.foreign = false := by
        cases hf : r.foreign
        · rfl
        · obtain ⟨_, hs⟩ := hfor hf
          cases hkp : r.keep
          · exact absurd (hnotre hs) (by simp [hkp])
          · exact absurd (hnfk hf) (by simp [hkp])
      unfold Tag.report
      simp only [hff, hnfor, hmf, Bool.false_eq_true, ↓reduceIte]
      cases hak : r.ackOk
      · simp [hex.1]
      · have hs := hok hak
        have hkp : r.keep = true := by
          cases hk' : r.keep
          · exact absurd (hnotre hs) (by simp [hk'])
          · rfl
        simp [hkp, hex.1, hex.2]

/-- Theorem 2a (single step): every valid step preserves `Inv` (with the MUST_FLOOD candidate rule). -/
theorem step_preserves_inv (t : Tag) (app : App) (act : Step)
    (h : Inv t app) (hv : act.valid t app) :
    Inv (step true (t, app) act).1 (step true (t, app) act).2 := by
  cases act with
  | tick => exact tick_preserves t app h
  | cfgChange c => exact cfg_preserves t app c h
  | report r =>
    simp only [step]
    have hv' := hv
    obtain ⟨hn, hsent, hok, hfor, hmiss⟩ := hv
    have hlt : app.lastN < r.n := by have := h.lastN; omega
    cases hobs : r.obs with
    | true =>
      have hlag : nextLag t r = 0 := by simp [nextLag, hobs]
      refine ⟨?_, ?_, ?_, ?_⟩
      · simp only [tag_report_lastN, report_obs_lastN true t app r hobs hlt]; exact Nat.le_refl _
      · intro hl; simp only [hlag] at hl; omega
      · intro g _ hc ha _
        exact report_obs_exact t app r hv' h.lastN hobs g hc ha
      · intro g _ _ _ hl; simp only [hlag] at hl; omega
    | false =>
      have hns : r.ackSent = false := by
        cases hs : r.ackSent
        · rfl
        · exact absurd (hsent hs) (by simp [hobs])
      have hnok : r.ackOk = false := by
        cases ho : r.ackOk
        · rfl
        · exact absurd (hok ho) (by simp [hns])
      have hnfor : r.foreign = false := by
        cases hf : r.foreign
        · rfl
        · exact absurd (hfor hf).1 (by simp [hobs])
      cases hfl : tagFloods r with
      | false =>
        -- nothing moved: only the tag's counter grows
        have hmf : r.mf = false ∧ r.floodFirst = false := by
          simp [tagFloods, hnfor, hnok] at hfl; exact ⟨hfl.2, hfl.1⟩
        have htag : t.report r = { t with lastN := r.n } := by
          simp [Tag.report, hmf.1, hmf.2, hnfor, hnok]
        have happ : App.report true t app r = app := by simp [App.report, hobs, hfl]
        have hlag : nextLag t r = t.lag := by simp [nextLag, hobs, hfl]
        rw [htag, happ, hlag]
        exact ⟨by have := h.lastN; simp only; omega, h.lagDue, h.exact, h.prevOk⟩
      | true =>
        have htag : t.report r = ({ t with lastN := r.n }).flood r.n := by
          unfold Tag.report
          cases hff : r.floodFirst
          · simp only [tagFloods, hff, hnfor, hnok, Bool.false_or, Bool.not_false, Bool.and_true] at hfl
            simp [hnfor, hnok, hfl]
          · simp [hnfor, hnok]
        cases hfo : r.floodObs with
        | true =>
          -- the app got a flood copy: A = n = the tag's anchor
          have hlag : nextLag t r = 0 := by simp [nextLag, hobs, hfl, hfo]
          have happ : App.report true t app r =
              app.first r.n true (t.delta r.n) t.mismatch t.cfg false r.due := by
            simp only [App.report, hobs, hfl, hfo, Bool.and_self, ↓reduceIte, Bool.false_eq_true]
            exact onReport_first _ _ _ _ _ _ _ _ hlt
          rw [htag, happ, hlag]
          refine ⟨?_, ?_, ?_, ?_⟩
          · simp
          · intro hl; simp at hl
          · intro g _ _ ha _
            simp only [first_flood_a, Option.some.injEq] at ha
            subst ha
            simp
          · intro g _ _ _ hl; simp at hl
        | false =>
          -- a flood the app missed entirely: the app is unchanged, the old anchor becomes prev
          have hlag : nextLag t r = t.lag + 1 := by simp [nextLag, hobs, hfl, hfo]
          have happ : App.report true t app r = app := by simp [App.report, hobs, hfl, hfo]
          have hdue := hmiss hfl hobs hfo
          rw [htag, happ, hlag]
          refine ⟨?_, ?_, ?_, ?_⟩
          · have := h.lastN; simp only [flood_lastN]; omega
          · intro _; simp only; omega
          · intro g _ _ _ hl; simp at hl
          · intro g hk hc ha hl
            have hl0 : t.lag = 0 := by simp only at hl; omega
            have hanc := h.exact g hk hc ha hl0
            obtain ⟨hp, hpl⟩ := flood_prev { t with lastN := r.n } r.n g hanc
            simp only [hp, hpl, PREV_GRID_SLOTS, true_and]
            unfold PREV_GRID_SLOTS at hpl
            omega

/-- Theorem 2b: the invariant gives soundness. Whenever the app claims grid `g`, the tag listens on `g`. -/
theorem inv_sound (t : Tag) (app : App) (h : Inv t app) (g : Grid) (hcl : app.claims = some g) :
    t.isActive g := by
  unfold App.claims at hcl
  split at hcl
  · rename_i hcond
    simp only [Bool.and_eq_true, Option.isNone_iff_eq_none, decide_eq_true_eq] at hcond
    obtain ⟨⟨hk, hc⟩, hs⟩ := hcond
    by_cases h0 : t.lag = 0
    · exact Or.inl (h.exact g hk hc hcl h0)
    · by_cases h1 : t.lag = 1
      · obtain ⟨hp, hpl⟩ := h.prevOk g hk hc hcl h1
        refine Or.inr ⟨hp, ?_⟩
        simp only [PREV_GRID_SLOTS] at hpl
        omega
      · have := h.lagDue (by omega)
        omega
  · simp at hcl

/-- Theorem 2c (trace level): from any state satisfying `Inv`, after ANY valid trace of reports (with any
    drops of copies, ACKs and notes, any KEEP_ANCHOR policy), slots and schedule changes, `Inv` still holds. -/
theorem run_preserves_inv (acts : List Step) (s : Tag × App) (h : Inv s.1 s.2)
    (hv : ValidRun true s acts) : Inv (run true s acts).1 (run true s acts).2 := by
  induction acts generalizing s with
  | nil => exact h
  | cons act rest ih =>
    simp only [run, List.foldl_cons]
    exact ih (step true s act) (step_preserves_inv s.1 s.2 act h hv.1) hv.2

/-- Theorem 2d (LT3 schedule soundness): after any valid trace, whenever the app claims an exact schedule,
    the tag actually listens on that grid. -/
theorem lt3_schedule_sound (acts : List Step) (s : Tag × App) (h : Inv s.1 s.2)
    (hv : ValidRun true s acts) (g : Grid) (hcl : (run true s acts).2.claims = some g) :
    (run true s acts).1.isActive g :=
  inv_sound _ _ (run_preserves_inv acts s h hv) g hcl

/-- A fresh app (no grid yet) and any tag with no ghost lag satisfy `Inv`. -/
theorem inv_fresh (t : Tag) (app : App) (hl : app.lastN ≤ t.lastN) (ha : app.a = none) (hlag : t.lag = 0) :
    Inv t app :=
  ⟨hl, fun h => by omega, fun g _ _ h => by simp [ha] at h, fun g _ _ h => by simp [ha] at h⟩

/-- An app that holds exactly the tag's anchor also satisfies `Inv`. -/
theorem inv_synced (t : Tag) (app : App) (hl : app.lastN ≤ t.lastN) (ha : app.a = t.anchor) (hlag : t.lag = 0) :
    Inv t app :=
  ⟨hl, fun h => by omega, fun g _ _ h _ => by rw [← ha]; exact h, fun g _ _ _ h => by omega⟩

/-! ### Counterexamples: why each rule is needed -/

def g10 : Grid := ⟨10, 7⟩
def tag0 : Tag := { anchor := some g10, prev := none, prevLeft := 0, cfg := 7, lastN := 10, lag := 0 }
def app0 : App := { a := some g10, cand := none, known := true, lastN := 10, seen := [10], since := 0, due := 6 }

/-- A hello or routed copy with MUST_FLOOD that the app receives but does not ACK (the PWA never ACKs copy 11;
    a report that arrives after 40 s gets no live ACK), the flood missed, 3 slots: the tag no longer listens on
    grid 10. -/
def mfTrace : List Step :=
  [.report { n := 11, floodFirst := false, mf := true, obs := true, ackSent := false, keep := false,
             ackOk := false, foreign := false, floodObs := false, due := 6 }, .tick, .tick, .tick]

/-- Theorem 2e: the apps as they are (MUST_FLOOD not passed to AppAnchor) claim a dead grid on a valid trace;
    with the rule the same trace is fine. -/
theorem apps_as_is_must_flood_counterexample :
    ValidRun false (tag0, app0) mfTrace ∧
    (run false (tag0, app0) mfTrace).2.claims = some g10 ∧ ¬ (run false (tag0, app0) mfTrace).1.isActive g10 ∧
    (run true (tag0, app0) mfTrace).2.claims = none := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · simp (config := { decide := true }) [ValidRun, Step.valid, mfTrace]
  all_goals decide

/-- Claims without the time limit. -/
def App.claimsNoExpiry (app : App) : Option Grid :=
  if app.known && app.cand.isNone then app.a else none

/-- The next report is due in 6 slots; it is a flood the app misses entirely (no hello warns of it). -/
def missTrace : List Step :=
  [.tick, .tick, .tick, .tick, .tick, .tick,
   .report { n := 11, floodFirst := true, mf := false, obs := false, ackSent := false, keep := false,
             ackOk := false, foreign := false, floodObs := false, due := 6 }, .tick, .tick, .tick]

/-- Theorem 2f: without the time limit on the claim, a valid trace makes the app claim a dead grid. -/
theorem no_claim_expiry_counterexample :
    ValidRun true (tag0, app0) missTrace ∧
    (run true (tag0, app0) missTrace).2.claimsNoExpiry = some g10 ∧
    ¬ (run true (tag0, app0) missTrace).1.isActive g10 ∧
    (run true (tag0, app0) missTrace).2.claims = none := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · simp (config := { decide := true }) [ValidRun, Step.valid, missTrace]
  all_goals decide

/-- Another controller re-anchors the tag on a report this app received but did not ACK itself (so the PWA's
    note reconciliation does not fire): grid 10 is dead at once. This is why `Step.valid` asks for `ackSent`. -/
def foreignRep : Rep :=
  { n := 11, floodFirst := false, mf := false, obs := true, ackSent := false, keep := false,
    ackOk := false, foreign := true, floodObs := false, due := 6 }

def foreignTrace : List Step := [.report foreignRep]

/-- Theorem 2g: the foreign-ACK residual: outside `Step.valid`, and the app claims a dead grid. -/
theorem foreign_ack_without_own_ack_counterexample :
    ¬ (Step.report foreignRep).valid tag0 app0 ∧
    (run true (tag0, app0) foreignTrace).2.claims = some g10 ∧
    ¬ (run true (tag0, app0) foreignTrace).1.isActive g10 := by
  refine ⟨?_, ?_, ?_⟩
  · simp (config := { decide := true }) [Step.valid]
  all_goals decide

end LT3


/-! ## 3. Bridge Command Lifecycle Safety (P1.1, P1.2, P1.3, P1.4) -/

structure BridgeEntry where
  evId : Nat
  group : Nat
  isTimed : Bool
  atTs : Nat
  payloadId : Nat
  sent : Bool
  isOwner : Bool
  deriving DecidableEq, Repr

structure BridgeCore where
  mailbox : List BridgeEntry
  onAir : List Nat
  sendRefs : List Nat                 -- groups that actually had a command transmitted
  doneGroups : List Nat
  locks : List Nat                    -- report x tags heard on our radio
  untimedGroupYs : List (Nat × Nat)   -- (group, y) pairs of untimed entries
  timedGroupVias : List (Nat × Nat)   -- (group, via_x) pairs of timed entries
  deriving DecidableEq, Repr

/-- P1.1: Live report `x` closes group `g` ONLY if `g ∈ sendRefs` (a send actually happened). -/
def bridgeOnLiveReport (b : BridgeCore) (g x : Nat) : BridgeCore :=
  if g ∈ b.sendRefs && (g, x) ∈ b.untimedGroupYs && !(g ∈ b.doneGroups) then
    { b with
      doneGroups := g :: b.doneGroups
      mailbox := b.mailbox.filter (fun e => !(e.isTimed && e.group == g)) }
  else
    b

/-- Theorem 3a (P1.1 — No Premature Group Close):
    If no command of group `g` was transmitted (`g ∉ b.sendRefs`), hearing ANY live report `x`
    NEVER closes group `g` and leaves `b.mailbox` untouched. -/
theorem routine_report_never_closes_unsent_group (b : BridgeCore) (g x : Nat)
    (hunsent : g ∉ b.sendRefs) :
    bridgeOnLiveReport b g x = b := by
  unfold bridgeOnLiveReport
  have hfalse : decide (g ∈ b.sendRefs) = false := decide_eq_false hunsent
  simp [hfalse]

/-- P1.2: Transmit attempt records `onAir` and `sendRefs` ONLY when `radioOk = true`. -/
def bridgeTryTx (b : BridgeCore) (e : BridgeEntry) (radioOk : Bool) : (Bool × BridgeCore) :=
  if e.payloadId ∈ b.onAir then
    (false, b)
  else if radioOk then
    (true, { b with
      onAir := e.payloadId :: b.onAir
      sendRefs := e.group :: b.sendRefs })
  else
    (false, b)

/-- Theorem 3b (P1.2 — Failed Radio TX Preserves Retry):
    If `e.payloadId ∉ b.onAir` and the first TX fails (`radioOk = false`), state `b` is
    unchanged, so a subsequent retry (`radioOk = true`) transmits. -/
theorem failed_tx_preserves_retry (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    let (_, b1) := bridgeTryTx b e false
    (bridgeTryTx b1 e true).1 = true := by
  simp [bridgeTryTx, hfresh]

/-- Hardened P1.3 (0.16.5): Done claim `(senderKnown, senderIsPeer, now, createdAt, g, doneX)`
    is accepted ONLY if:
    - sender is a known bridge (`senderKnown = true`)
    - fresh (`|now - createdAt| ≤ 30`)
    - `doneX` is NOT an anchor `via` of group `g` (`(g, doneX) ∉ b.timedGroupVias`)
    - `doneX` has local report evidence (`doneX ∈ b.locks`) and `(g, doneX) ∈ b.untimedGroupYs`
    - either sender is a configured peer OR this bridge already sent group `g` (`g ∈ b.sendRefs`). -/
def absDiff (a b : Nat) : Nat := if a ≥ b then a - b else b - a

def bridgeOnDoneClaimV2 (b : BridgeCore) (senderKnown senderIsPeer : Bool)
    (now createdAt g doneX : Nat) : BridgeCore :=
  if senderKnown
     && decide (absDiff now createdAt ≤ 30)
     && !(decide ((g, doneX) ∈ b.timedGroupVias))
     && decide (doneX ∈ b.locks)
     && decide ((g, doneX) ∈ b.untimedGroupYs)
     && (senderIsPeer || decide (g ∈ b.sendRefs)) then
    { b with
      doneGroups := g :: b.doneGroups
      mailbox := b.mailbox.filter (fun e => !(e.isTimed && e.group == g)) }
  else
    b

/-- Theorem 3c (P1.3a — Unknown Sender Done Claim Rejected). -/
theorem done_claim_unknown_sender_rejected (b : BridgeCore) (isPeer : Bool)
    (now createdAt g doneX : Nat) :
    bridgeOnDoneClaimV2 b false isPeer now createdAt g doneX = b := by
  simp [bridgeOnDoneClaimV2]

/-- Theorem 3d (P1.3b — Anchor `via` Named as `doneX` Rejected). -/
theorem done_claim_anchor_via_rejected (b : BridgeCore) (known isPeer : Bool)
    (now createdAt g doneX : Nat) (hvia : (g, doneX) ∈ b.timedGroupVias) :
    bridgeOnDoneClaimV2 b known isPeer now createdAt g doneX = b := by
  unfold bridgeOnDoneClaimV2
  have ht : decide ((g, doneX) ∈ b.timedGroupVias) = true := decide_eq_true hvia
  simp [ht]

/-- Theorem 3e (P1.3c — Non-Peer Done Claim Without Own Send Rejected). -/
theorem done_claim_nonpeer_unsent_rejected (b : BridgeCore) (known : Bool)
    (now createdAt g doneX : Nat) (hunsent : g ∉ b.sendRefs) :
    bridgeOnDoneClaimV2 b known false now createdAt g doneX = b := by
  unfold bridgeOnDoneClaimV2
  have hf : decide (g ∈ b.sendRefs) = false := decide_eq_false hunsent
  simp [hf]

/-- Theorem 3f (P1.3d — Unheard Report Done Claim Rejected). -/
theorem done_claim_unheard_rejected (b : BridgeCore) (known isPeer : Bool)
    (now createdAt g doneX : Nat) (hunheard : doneX ∉ b.locks) :
    bridgeOnDoneClaimV2 b known isPeer now createdAt g doneX = b := by
  unfold bridgeOnDoneClaimV2
  have hf : decide (doneX ∈ b.locks) = false := decide_eq_false hunheard
  simp [hf]

/-- P1.4: Overhearing a 29 B command on air records `onAir` ONLY for flooded packets (`isDirect = false`). -/
def bridgeOverhearCmd (b : BridgeCore) (payloadId : Nat) (isDirect : Bool) : BridgeCore :=
  if isDirect then b else { b with onAir := payloadId :: b.onAir }

/-- Theorem 3g (P1.4 — Zero-Hop DIRECT Overhearing Never Cancels Bridge TX). -/
theorem direct_overhear_never_cancels_tx (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    let b1 := bridgeOverhearCmd b e.payloadId true
    (bridgeTryTx b1 e true).1 = true := by
  simp [bridgeOverhearCmd, bridgeTryTx, hfresh]


/-! ## 4. Heltec Bounded-RAM Capacity & Hardened Eviction (0.10.8, `MB_CAP = 24`) -/

def HELTEC_MB_CAP : Nat := 24

/-- Remove the first non-owner (spam) entry from `mb`. -/
def evictFirstSpam (mb : List BridgeEntry) : List BridgeEntry :=
  match mb with
  | [] => []
  | e :: rest =>
    if !e.isOwner then rest
    else e :: evictFirstSpam rest

/-- Remove the first timed entry from `mb` whose `atTs` is maximal among timed entries
    (or any timed entry if none strictly greater follows). -/
def maxTimedAt : List BridgeEntry → Nat
  | [] => 0
  | e :: rest =>
    let r := maxTimedAt rest
    if e.isTimed && e.atTs > r then e.atTs else r

def evictFurthestTimed (mb : List BridgeEntry) (targetAt : Nat) : List BridgeEntry :=
  match mb with
  | [] => []
  | e :: rest =>
    if e.isTimed && e.atTs == targetAt then rest
    else e :: evictFurthestTimed rest targetAt

/-- Hardened 0.10.8 Heltec mailbox insertion (`BridgeMesh.cpp`):
    1. Room available (`length < 24`) -> append.
    2. Full & spam exists -> evict first spam entry, append `e`.
    3. Full of owner entries & incoming `e` is spam (`!e.isOwner`) -> REJECT `e`!
    4. Full of owner entries & incoming `e` is timed -> if a stored timed entry has `atTs > e.atTs`,
       evict the furthest-in-future timed entry and append `e`; else drop `e` (NEVER evict untimed!).
    5. Full of owner entries & incoming `e` is untimed -> evict furthest-in-future timed if any, else oldest. -/
def heltecInsertV2 (mb : List BridgeEntry) (e : BridgeEntry) : List BridgeEntry :=
  if mb.length < HELTEC_MB_CAP then
    mb ++ [e]
  else if mb.any (fun x => !x.isOwner) then
    evictFirstSpam mb ++ [e]
  else if !e.isOwner then
    mb
  else if e.isTimed then
    if mb.any (fun x => x.isTimed && x.atTs > e.atTs) then
      evictFurthestTimed mb (maxTimedAt mb) ++ [e]
    else
      mb
  else
    if mb.any (fun x => x.isTimed) then
      evictFurthestTimed mb (maxTimedAt mb) ++ [e]
    else
      mb.tail ++ [e]

theorem evictFirstSpam_length (mb : List BridgeEntry) (hspam : mb.any (fun x => !x.isOwner) = true) :
    (evictFirstSpam mb).length = mb.length - 1 := by
  induction mb with
  | nil => simp at hspam
  | cons x xs ih =>
    unfold evictFirstSpam
    cases hx : x.isOwner with
    | false => simp
    | true =>
      have hxs : xs.any (fun y => !y.isOwner) = true := by
        simp only [List.any_cons, hx, Bool.not_true, Bool.false_or] at hspam
        exact hspam
      have hne : xs ≠ [] := by intro h; subst h; simp at hxs
      have hpos : xs.length ≥ 1 := Nat.pos_of_ne_zero (by simp [hne])
      have hrec := ih hxs
      simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, List.length_cons]
      omega

theorem evictFirstSpam_keeps_owner (mb : List BridgeEntry) (owner : BridgeEntry)
    (hown : owner.isOwner = true) (hin : owner ∈ mb) :
    owner ∈ evictFirstSpam mb := by
  induction mb with
  | nil => cases hin
  | cons x xs ih =>
    unfold evictFirstSpam
    cases hx : x.isOwner with
    | false =>
      simp only [Bool.not_false, ↓reduceIte]
      cases hin with
      | head => rw [hx] at hown; contradiction
      | tail _ hmem => exact hmem
    | true =>
      simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
      cases hin with
      | head => exact List.Mem.head _
      | tail _ hmem => exact List.Mem.tail _ (ih hmem)

theorem exists_maxTimedAt (mb : List BridgeEntry) (ht : mb.any (fun x => x.isTimed) = true) :
    ∃ x, x ∈ mb ∧ x.isTimed = true ∧ x.atTs = maxTimedAt mb := by
  induction mb with
  | nil => simp at ht
  | cons x xs ih =>
    unfold maxTimedAt
    cases hxt : x.isTimed with
    | false =>
      have hxs : xs.any (fun y => y.isTimed) = true := by
        simp only [List.any_cons, hxt, Bool.false_or] at ht
        exact ht
      obtain ⟨y, hy, hyt, hya⟩ := ih hxs
      exact ⟨y, List.Mem.tail _ hy, hyt, by simp [hya]⟩
    | true =>
      by_cases hgt : x.atTs > maxTimedAt xs
      · exact ⟨x, List.Mem.head _, hxt, by simp [hgt]⟩
      · cases hxs : xs.any (fun y => y.isTimed) with
        | false =>
          have hzero : maxTimedAt xs = 0 := by
            clear ih ht hgt
            induction xs with
            | nil => rfl
            | cons z zs ihz =>
              have hz : z.isTimed = false := by
                cases hzt : z.isTimed
                · rfl
                · simp only [List.any_cons, hzt, Bool.true_or] at hxs
                  contradiction
              have hzs : zs.any (fun y => y.isTimed) = false := by
                simp only [List.any_cons, hz, Bool.false_or] at hxs
                exact hxs
              simp [maxTimedAt, hz, ihz hzs]
          have hx0 : x.atTs = 0 := by omega
          exact ⟨x, List.Mem.head _, hxt, by simp [hzero, hx0]⟩
        | true =>
          obtain ⟨y, hy, hyt, hya⟩ := ih hxs
          exact ⟨y, List.Mem.tail _ hy, hyt, by simp [hgt, hya]⟩

theorem evictFurthestTimed_length (mb : List BridgeEntry) (t : Nat)
    (hex : ∃ x, x ∈ mb ∧ x.isTimed = true ∧ x.atTs = t) :
    (evictFurthestTimed mb t).length = mb.length - 1 := by
  induction mb with
  | nil => obtain ⟨_, h, _, _⟩ := hex; cases h
  | cons x xs ih =>
    unfold evictFurthestTimed
    by_cases hhit : x.isTimed = true ∧ x.atTs = t
    · simp [hhit.1, hhit.2]
    · have hcond : (x.isTimed && (x.atTs == t)) = false := by
        cases h1 : x.isTimed
        · simp
        · cases h2 : (x.atTs == t)
          · simp
          · exfalso; exact hhit ⟨h1, beq_iff_eq.mp h2⟩
      simp only [hcond, Bool.false_eq_true, ↓reduceIte, List.length_cons]
      obtain ⟨y, hy, hyt, hya⟩ := hex
      cases hy with
      | head => exfalso; exact hhit ⟨hyt, hya⟩
      | tail _ hmem =>
        have hrec := ih ⟨y, hmem, hyt, hya⟩
        have hpos : xs.length ≥ 1 := by
          cases xs with
          | nil => cases hmem
          | cons _ _ => simp
        omega

theorem evictFurthestTimed_keeps_untimed (mb : List BridgeEntry) (t : Nat) (u : BridgeEntry)
    (hu : u.isTimed = false) (hin : u ∈ mb) :
    u ∈ evictFurthestTimed mb t := by
  induction mb with
  | nil => cases hin
  | cons x xs ih =>
    unfold evictFurthestTimed
    cases hin with
    | head =>
      simp [hu]
    | tail _ hmem =>
      split
      · exact hmem
      · exact List.Mem.tail _ (ih hmem)

theorem any_timed_gt_implies_any_timed (mb : List BridgeEntry) (k : Nat)
    (h : mb.any (fun x => x.isTimed && x.atTs > k) = true) :
    mb.any (fun x => x.isTimed) = true := by
  induction mb with
  | nil => simp at h
  | cons x xs ih =>
    simp only [List.any_cons, Bool.or_eq_true, Bool.and_eq_true] at h ⊢
    cases h with
    | inl hl => left; exact hl.1
    | inr hr => right; exact ih hr

/-- Theorem 4a (Heltec Bounded Mailbox Capacity `≤ 24` Preserved Unconditionally). -/
theorem heltecInsertV2_cap (mb : List BridgeEntry) (e : BridgeEntry)
    (hcap : mb.length ≤ HELTEC_MB_CAP) :
    (heltecInsertV2 mb e).length ≤ HELTEC_MB_CAP := by
  unfold heltecInsertV2
  split
  · rename_i hlt; simp; omega
  · rename_i hge
    have hpos : mb.length ≥ 1 := by
      cases mb with
      | nil => simp [HELTEC_MB_CAP] at hge
      | cons _ _ => simp
    split
    · rename_i hspam
      have hl := evictFirstSpam_length mb hspam
      simp; omega
    · split
      · exact hcap
      · split
        · split
          · rename_i hgt
            have ht := any_timed_gt_implies_any_timed mb e.atTs hgt
            have hl := evictFurthestTimed_length mb (maxTimedAt mb) (exists_maxTimedAt mb ht)
            simp; omega
          · exact hcap
        · split
          · rename_i ht
            have hl := evictFurthestTimed_length mb (maxTimedAt mb) (exists_maxTimedAt mb ht)
            simp; omega
          · cases mb with
            | nil => simp [HELTEC_MB_CAP] at hge
            | cons _ xs => simp at hcap ⊢; omega

/-- Theorem 4b (Complete Spam Immunity for Owner Commands — closes Audit 1 & 2.2):
    For ANY mailbox `mb` (whether it contains spam OR is 100% full of owner entries!) and
    ANY incoming spam entry `spam` (`spam.isOwner = false`), EVERY existing owner entry
    `owner ∈ mb` (`owner.isOwner = true`) SURVIVES in `heltecInsertV2 mb spam`! -/
theorem heltecInsertV2_spam_never_evicts_owner (mb : List BridgeEntry) (spam owner : BridgeEntry)
    (hspam_in : spam.isOwner = false)
    (hown : owner.isOwner = true)
    (hin : owner ∈ mb) :
    owner ∈ heltecInsertV2 mb spam := by
  unfold heltecInsertV2
  split
  · exact List.mem_append_left _ hin
  · split
    · exact List.mem_append_left _ (evictFirstSpam_keeps_owner mb owner hown hin)
    · simp only [hspam_in, Bool.not_false, ↓reduceIte]
      exact hin

/-- Theorem 4c (Timed Burst Immunity for Untimed Answer Entries — closes Audit 2.2):
    For ANY mailbox `mb` and ANY incoming timed entry `e` (`e.isTimed = true`), EVERY
    untimed owner entry `u ∈ mb` (`u.isOwner = true ∧ u.isTimed = false`) SURVIVES in
    `heltecInsertV2 mb e`! Thus a 47-entry timed command burst NEVER evicts the untimed
    answer-detection entries needed to cancel fallback floods. -/
theorem heltecInsertV2_timed_never_evicts_untimed_owner (mb : List BridgeEntry) (e u : BridgeEntry)
    (he_timed : e.isTimed = true)
    (hu_own : u.isOwner = true)
    (hu_untimed : u.isTimed = false)
    (hin : u ∈ mb) :
    u ∈ heltecInsertV2 mb e := by
  unfold heltecInsertV2
  split
  · exact List.mem_append_left _ hin
  · split
    · exact List.mem_append_left _ (evictFirstSpam_keeps_owner mb u hu_own hin)
    · split
      · exact hin
      · split
        · exact List.mem_append_left _ (evictFurthestTimed_keeps_untimed mb (maxTimedAt mb) u hu_untimed hin)
        · exact hin

/-! ## 5. Flood-Scope Ladder (PROTOCOL.md 2.7)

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

/-! ### 5.3 The 0.11.2 ladder (final, PROTOCOL.md 2.7)

`m` scoped levels `0 .. m-1`, unscoped at `m` (the top). The state mirrors `lt_ladder_t` /
`quietmesh.Ladder`: `clock` is `widened_at` (when the level was first proven or last probed), `quiet` (no
copy 10 except in LOST and the unscoped copy 10), `proven` (an ACK or a command was attributed to a flood
at `lvl`), `miss` (unanswered floods in a row at the proven level), `from0` (this climb started at level
0), `rounds` (unanswered rounds from level 0 in a row; quiet at `QUIET_ROUNDS = 2`), `probe` / `back`
(copy 0 at `lvl` probes one below the proven `back`), `bk` (failed probes in a row). The functions
mirror `lt_ladder_tick`, `lt_level_next`, `lt_ladder_after_flood`, `lt_ladder_evidence`,
`lt_ladder_delivered` and `lt_link_on_flood_result` (the simulator checks the Python reference against an
independent model exhaustively on small inputs, post-state included). -/

def PROBE_S : Nat := 86400
def PROBE_MAX_S : Nat := 7 * 86400
def QUIET_ROUNDS : Nat := 2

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

/-- The level of copy 0: at the top (only from a level saved before a boot) with a quiet ladder or
    with unscoped not allowed (`uok`), back round. No time reset. -/
def Lad.levelNext (m : Nat) (s : Lad) (now : Nat) (uok : Bool) : Nat × Lad :=
  if 0 < m ∧ m ≤ (s.tick now).lvl ∧ ((s.tick now).quiet = true ∨ uok = false) then
    (0, Lad.fresh ((s.tick now).quiet || decide (QUIET_ROUNDS ≤ roundsAfter (s.tick now).rounds (s.tick now).from0))
          (s.tick now).bk (roundsAfter (s.tick now).rounds (s.tick now).from0))
  else
    (min (s.tick now).lvl m, s.tick now)

/-- At the copy 10 check: the level of copy 10 (or none) and the new ladder. `imp` is already gated by
    the link (`important && (!quiet || LOST)`). Past the widest scoped level the ladder goes back round,
    and unscoped goes out only as this copy 10, whenever the allowance is free. -/
def Lad.afterFlood (m : Nat) (s : Lad) (ev imp uok : Bool) (now : Nat) : Option Nat × Lad :=
  if ev = true then (none, s.evidence s.lvl now)
  else if m = 0 then (none, s)
  else if s.probe = true then
    (if min s.back m = m ∧ uok = false then none else some (min s.back m),
     { lvl := min s.back m, clock := now, quiet := s.quiet, proven := true, miss := 0, from0 := false,
       probe := false, back := 0, bk := min (s.bk + 1) 3, rounds := 0 })
  else if s.proven = true ∧ s.miss = 0 then (none, { s with miss := 1 })
  else if m ≤ s.lvl + 1 then
    (if s.lvl + 1 = m ∧ uok = true then some m else none,
     Lad.fresh (s.quiet || decide (QUIET_ROUNDS ≤ roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
       s.bk (roundsAfter s.rounds (s.from0 || decide (s.lvl = 0))))
  else
    (if imp = true then some (s.lvl + 1) else none,
     { lvl := s.lvl + 1, clock := now, quiet := s.quiet, proven := false, miss := 0,
       from0 := s.from0 || decide (s.lvl = 0), probe := false, back := 0, bk := s.bk, rounds := s.rounds })

/-- What one flood sees: the time, whether unscoped is allowed at copy 0, evidence attributed to copy 0
    by the copy 10 check, whether the report is important, and LOST. Any of these may be chosen freely by
    the environment, so the theorems below hold at any cadence. -/
structure FloodIn where
  now : Nat
  uok : Bool
  ev : Bool
  imp : Bool
  lost : Bool

/-- One flood (`lt_level_next`, copy 0, then `lt_link_on_flood_result` 12 s later): returns
    (copy 0's level, copy 10's level) and the new ladder. Copy 0 unscoped uses up the allowance. -/
def Lad.flood (m : Nat) (s : Lad) (i : FloodIn) : (Nat × Option Nat) × Lad :=
  (((s.levelNext m i.now i.uok).1,
   ((s.levelNext m i.now i.uok).2.afterFlood m i.ev
      (i.imp && (!(s.levelNext m i.now i.uok).2.quiet || i.lost))
      (i.uok && !decide ((s.levelNext m i.now i.uok).1 = m)) (i.now + 12)).1),
   ((s.levelNext m i.now i.uok).2.afterFlood m i.ev
      (i.imp && (!(s.levelNext m i.now i.uok).2.quiet || i.lost))
      (i.uok && !decide ((s.levelNext m i.now i.uok).1 = m)) (i.now + 12)).2)

/-- The copy 0 levels of a sequence of floods. -/
def Lad.run (m : Nat) : Lad → List FloodIn → List Nat
  | _, [] => []
  | s, i :: is => (s.flood m i).1.1 :: Lad.run m (s.flood m i).2 is

theorem tick_unproven (s : Lad) (now : Nat) (h : s.proven = false) : s.tick now = s := by
  simp [Lad.tick, h]

theorem tick_quiet (s : Lad) (now : Nat) : (s.tick now).quiet = s.quiet := by
  unfold Lad.tick; split <;> rfl

/-- Theorem 5l (F1, no time reset): an unproven climb at a scoped level keeps its level whatever the
    time; `levelNext` does nothing to it. -/
theorem levelNext_unproven_keeps (m : Nat) (s : Lad) (now : Nat) (uok : Bool)
    (hpr : s.proven = false) (hl : s.lvl < m) : s.levelNext m now uok = (s.lvl, s) := by
  have ht := tick_unproven s now hpr
  unfold Lad.levelNext
  rw [ht]
  have : ¬ (0 < m ∧ m ≤ s.lvl ∧ (s.quiet = true ∨ uok = false)) := by omega
  rw [ite_eq_right this]
  simp only [Prod.mk.injEq, and_true]
  omega

/-- One unanswered flood of an unproven, non-probing ladder (`afterFlood`): it stays unproven, in range,
    and steps one level wider, or goes back round to 0 (or to the top, unscoped) past the widest
    scoped level. -/
theorem afterFlood_unproven (m : Nat) (hm : 0 < m) (s : Lad) (imp uok : Bool) (now : Nat)
    (hpr : s.proven = false) (hpb : s.probe = false) (hl : s.lvl ≤ m) :
    (s.afterFlood m false imp uok now).2.proven = false ∧
    (s.afterFlood m false imp uok now).2.probe = false ∧
    (s.afterFlood m false imp uok now).2.lvl ≤ m ∧
    (s.lvl + 1 < m → (s.afterFlood m false imp uok now).2.lvl = s.lvl + 1) ∧
    (m ≤ s.lvl + 1 → (s.afterFlood m false imp uok now).2.lvl = 0 ∨
                     (s.afterFlood m false imp uok now).2.lvl = m) ∧
    (m < s.lvl + 1 → (s.afterFlood m false imp uok now).2.lvl = 0) := by
  have hm0 : m ≠ 0 := by omega
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte, hm0, hpb, hpr, false_and]
  by_cases hc : m ≤ s.lvl + 1
  · rw [ite_eq_left hc]
    exact ⟨rfl, rfl, Nat.zero_le _, fun h => absurd h (by omega), fun _ => Or.inl rfl, fun _ => rfl⟩
  · rw [ite_eq_right hc]
    exact ⟨rfl, rfl, by show s.lvl + 1 ≤ m; omega, fun _ => rfl, fun h => absurd h hc,
      fun h => absurd h (by omega)⟩

/-- The relation between the level before a flood `l`, copy 0's level `c` and the level after `l'`. -/
def StepRel (m l c l' : Nat) : Prop :=
  (l < m ∧ c = l ∧ (m ≤ l + 1 ∨ l' = l + 1) ∧ (l + 1 < m ∨ l' = 0 ∨ l' = m)) ∨
  (l = m ∧ c = 0 ∧ (m ≤ 1 ∨ l' = 1) ∧ (1 < m ∨ l' = 0 ∨ l' = m)) ∨
  (l = m ∧ c = m ∧ l' = 0)

theorem imp_or_lt (a b : Nat) (p : Prop) (h : a < b → p) : b ≤ a ∨ p := by
  by_cases h' : a < b
  · exact Or.inr (h h')
  · exact Or.inl (by omega)

theorem imp_or_le (a b : Nat) (p : Prop) (h : a ≤ b → p) : b < a ∨ p := by
  by_cases h' : a ≤ b
  · exact Or.inr (h h')
  · exact Or.inl (by omega)

/-- Theorem 5m: one flood without evidence, from any unproven, non-probing state in range, at any
    time, with any `uok`, `imp`, `lost`: the ladder stays unproven and in range, and the levels follow
    `StepRel`. -/
theorem flood_noev (m : Nat) (hm : 0 < m) (s : Lad) (i : FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false) (hl : s.lvl ≤ m) (hev : i.ev = false) :
    (s.flood m i).2.proven = false ∧ (s.flood m i).2.probe = false ∧ (s.flood m i).2.lvl ≤ m ∧
    StepRel m s.lvl (s.flood m i).1.1 (s.flood m i).2.lvl := by
  have ht := tick_unproven s i.now hpr
  rcases Nat.lt_or_eq_of_le hl with hlt | heq
  · have hln := levelNext_unproven_keeps m s i.now i.uok hpr hlt
    rw [Lad.flood, hln, hev]
    obtain ⟨a, b, c, d, e, -⟩ := afterFlood_unproven m hm s
      (i.imp && (!s.quiet || i.lost)) (i.uok && !decide (s.lvl = m)) (i.now + 12) hpr hpb hl
    exact ⟨a, b, c, Or.inl ⟨hlt, rfl, imp_or_lt _ _ _ d, imp_or_le _ _ _ e⟩⟩
  · by_cases hc : s.quiet = true ∨ i.uok = false
    · obtain ⟨q, r, hln⟩ : ∃ q r, s.levelNext m i.now i.uok = (0, Lad.fresh q s.bk r) :=
        ⟨_, _, by unfold Lad.levelNext; rw [ht, ite_eq_left ⟨hm, by omega, hc⟩]⟩
      rw [Lad.flood, hln, hev]
      obtain ⟨a, b, c, d, e, -⟩ := afterFlood_unproven m hm (Lad.fresh q s.bk r)
        (i.imp && (!(Lad.fresh q s.bk r).quiet || i.lost))
        (i.uok && !decide (0 = m)) (i.now + 12) rfl rfl (Nat.zero_le _)
      exact ⟨a, b, c, Or.inr (Or.inl ⟨heq, rfl, imp_or_lt _ _ _ d, imp_or_le _ _ _ e⟩)⟩
    · have hln : s.levelNext m i.now i.uok = (m, s) := by
        unfold Lad.levelNext; rw [ht, ite_eq_right (fun h => hc h.2.2)]
        simp only [Prod.mk.injEq, and_true]; omega
      rw [Lad.flood, hln, hev]
      obtain ⟨a, b, c, -, -, f⟩ := afterFlood_unproven m hm s
        (i.imp && (!s.quiet || i.lost)) (i.uok && !decide (m = m)) (i.now + 12) hpr hpb hl
      exact ⟨a, b, c, Or.inr (Or.inr ⟨heq, rfl, f (by omega)⟩)⟩

/-- Distance (in floods, worst case) from level `l` to copy 0 at the scoped level `b`. -/
def dist (m b l : Nat) : Nat := if l ≤ b then b - l else m + 1 - l + b

theorem dist_le (m b l : Nat) (hb : b < m) (hl : l ≤ m) : dist m b l ≤ m := by
  unfold dist; split <;> omega

theorem dist_cases (m b x : Nat) :
    (x ≤ b ∧ dist m b x = b - x) ∨ (b < x ∧ dist m b x = m + 1 - x + b) := by
  by_cases h : x ≤ b
  · exact Or.inl ⟨h, by simp [dist, h]⟩
  · exact Or.inr ⟨by omega, by simp [dist, h]⟩

theorem dist_decreases (m b l c l' : Nat) (hb : b < m) (hl : l ≤ m) (hc : c ≠ b)
    (hr : StepRel m l c l') : dist m b l' < dist m b l := by
  unfold StepRel at hr
  rcases dist_cases m b l with ⟨h1, h2⟩ | ⟨h1, h2⟩ <;>
    rcases dist_cases m b l' with ⟨h3, h4⟩ | ⟨h3, h4⟩ <;> rw [h2, h4] <;> omega

theorem reach_within (m b : Nat) (hm : 0 < m) (hb : b < m) :
    ∀ (k : Nat) (s : Lad) (ins : List FloodIn),
      s.proven = false → s.probe = false → s.lvl ≤ m → dist m b s.lvl < k → k ≤ ins.length →
      (∀ i ∈ ins, i.ev = false) → b ∈ (Lad.run m s ins).take k := by
  intro k
  induction k with
  | zero => intro s ins _ _ _ hd; omega
  | succ k ih =>
    intro s ins hpr hpb hl hd hlen hev
    match ins with
    | [] => simp at hlen
    | i :: is =>
      simp only [Lad.run, List.take_succ_cons, List.mem_cons]
      obtain ⟨a, b', c, r⟩ := flood_noev m hm s i hpr hpb hl (hev i (List.mem_cons_self ..))
      by_cases hcb : (s.flood m i).1.1 = b
      · exact Or.inl hcb.symm
      · refine Or.inr (ih _ is a b' c ?_ (by simp at hlen; omega) (fun j hj => hev j (List.mem_cons_of_mem _ hj)))
        have := dist_decreases m b s.lvl _ _ hb hl hcb r
        omega

/-- Theorem 5n (reachability, F1 and F12.2): a ladder with no evidence (unproven, not probing) visits
    every scoped level with copy 0 within `m + 1` floods (the number of levels), whatever the times of
    the floods (a 24 h heartbeat included), whether unscoped is allowed, the reports are important,
    the ladder is quiet, or the tag is in LOST. `levelNext` runs before every step. -/
theorem ladder_reaches_every_level_any_cadence (m b : Nat) (hb : b < m) (s : Lad) (ins : List FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false) (hl : s.lvl ≤ m)
    (hlen : m + 1 ≤ ins.length) (hev : ∀ i ∈ ins, i.ev = false) :
    b ∈ (Lad.run m s ins).take (m + 1) :=
  reach_within m b (by omega) hb (m + 1) s ins hpr hpb hl
    (Nat.lt_succ_of_le (dist_le m b s.lvl hb hl)) hlen hev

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
  have hln : s.levelNext m i.now i.uok = (s.lvl, s) := by
    unfold Lad.levelNext; rw [ht, ite_eq_right (by omega)]
    simp only [Prod.mk.injEq, and_true]; omega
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
  have hln2 : ({ s with miss := 1 } : Lad).levelNext m j.now j.uok = (s.lvl, { s with miss := 1 }) := by
    unfold Lad.levelNext; rw [ht2, ite_eq_right (by simp only; omega)]
    simp only [Prod.mk.injEq, and_true]; omega
  rw [Lad.flood, hln2]

/-- Theorem 5p (24 h probe, failed): a proven scoped level `l > 0` whose probe time came probes `l - 1`
    with copy 0; without an answer, copy 10 goes at `l` whatever `imp`, `quiet` or LOST, and the ladder
    is proven at `l` again with one more failed probe. -/
theorem probe_fails_back (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = true) (hpb : s.probe = false) (h0 : 0 < s.lvl) (hl : s.lvl < m)
    (hwait : probeWait s.bk ≤ i.now - s.clock) (hev : i.ev = false) :
    (s.flood m i).1 = (s.lvl - 1, some s.lvl) ∧ (s.flood m i).2.lvl = s.lvl ∧
    (s.flood m i).2.proven = true ∧ (s.flood m i).2.probe = false ∧
    (s.flood m i).2.bk = min (s.bk + 1) 3 := by
  have ht : s.tick i.now = { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } := by
    unfold Lad.tick; rw [ite_eq_left ⟨hpr, hpb, h0, hwait⟩]
  have hln : s.levelNext m i.now i.uok =
      (s.lvl - 1, { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 }) := by
    unfold Lad.levelNext; rw [ht, ite_eq_right (by simp only; omega)]
    simp only [Prod.mk.injEq, and_true]; omega
  have hm0 : m ≠ 0 := by omega
  have hne : s.lvl ≠ m := by omega
  have hmin : min s.lvl m = s.lvl := by omega
  have haf : ∀ imp uok now,
      ({ s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } : Lad).afterFlood m false imp uok now =
      (some s.lvl, { lvl := s.lvl, clock := now, quiet := s.quiet, proven := true, miss := 0, from0 := false,
                     probe := false, back := 0, bk := min (s.bk + 1) 3, rounds := 0 }) := by
    intro imp uok now
    unfold Lad.afterFlood
    simp [hm0, hmin, hne]
  rw [Lad.flood, hln, hev, haf]
  exact ⟨rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 5q (24 h probe, answered): the probe of `l - 1` gets evidence: `l - 1` is adopted, proven,
    and the probe back-off starts over. -/
theorem probe_answered_adopts (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = true) (hpb : s.probe = false) (h0 : 0 < s.lvl) (hl : s.lvl < m)
    (hwait : probeWait s.bk ≤ i.now - s.clock) (hev : i.ev = true) :
    (s.flood m i).1 = (s.lvl - 1, none) ∧ (s.flood m i).2.lvl = s.lvl - 1 ∧
    (s.flood m i).2.proven = true ∧ (s.flood m i).2.bk = 0 := by
  have ht : s.tick i.now = { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 } := by
    unfold Lad.tick; rw [ite_eq_left ⟨hpr, hpb, h0, hwait⟩]
  have hln : s.levelNext m i.now i.uok =
      (s.lvl - 1, { s with probe := true, back := s.lvl, lvl := s.lvl - 1, miss := 0 }) := by
    unfold Lad.levelNext; rw [ht, ite_eq_right (by simp only; omega)]
    simp only [Prod.mk.injEq, and_true]; omega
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

/-! ## 7. Quiet ladder and unscoped (firmware 0.11.2, final)

The theorems are about `Lad.flood` (Section 5.3), the step that the tag runs for every flood: the
probe tick, `levelNext`, copy 0, the link's gating of `important` by `quiet` (except in LOST) and the
copy 10 check. `quiet` is a field of the state, set and cleared by those functions only. -/

theorem fresh_quiet (q : Bool) (bk r : Nat) : (Lad.fresh q bk r).quiet = q := rfl

/-- Theorem 7a (F6.3): a quiet ladder never sends copy 0 unscoped (in a country whose repeaters deny
    `*`, an unscoped copy 0 would be a lost report). -/
theorem quiet_never_copy0_unscoped (m : Nat) (hm : 0 < m) (s : Lad) (now : Nat) (uok : Bool)
    (hq : s.quiet = true) : (s.levelNext m now uok).1 < m := by
  have htq := tick_quiet s now
  unfold Lad.levelNext
  by_cases hc : 0 < m ∧ m ≤ (s.tick now).lvl ∧ ((s.tick now).quiet = true ∨ uok = false)
  · rw [ite_eq_left hc]; exact hm
  · rw [ite_eq_right hc]
    have : (s.tick now).lvl < m := by
      rw [htq, hq] at hc; simp only [true_or, and_true, not_and, Nat.not_le] at hc; exact hc hm
    show min (s.tick now).lvl m < m
    omega

/-- Theorem 7b: without evidence a quiet ladder stays quiet through a whole flood (every branch keeps
    `quiet`; only an answer (evidence or `delivered`), a near ACK, an area change or a reboot clear it). -/
theorem quiet_sticky (m : Nat) (s : Lad) (i : FloodIn) (hq : s.quiet = true) (hev : i.ev = false) :
    (s.flood m i).2.quiet = true := by
  have hq1 : (s.levelNext m i.now i.uok).2.quiet = true := by
    unfold Lad.levelNext
    split
    · simp [Lad.fresh, tick_quiet, hq]
    · rw [tick_quiet]; exact hq
  simp only [Lad.flood, hev]
  generalize (s.levelNext m i.now i.uok).2 = t at hq1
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

/-- Theorem 7c: over any sequence of floods without evidence, a quiet ladder sends no copy 0 unscoped. -/
theorem quiet_run_never_unscoped (m : Nat) (hm : 0 < m) :
    ∀ (ins : List FloodIn) (s : Lad), s.quiet = true → (∀ i ∈ ins, i.ev = false) →
      ∀ c ∈ Lad.run m s ins, c < m := by
  intro ins
  induction ins with
  | nil => intro s _ _ c hc; simp [Lad.run] at hc
  | cons i is ih =>
    intro s hq hev c hc
    simp only [Lad.run, List.mem_cons] at hc
    rcases hc with hc | hc
    · rw [hc]; exact quiet_never_copy0_unscoped m hm s i.now i.uok hq
    · exact ih _ (quiet_sticky m s i hq (hev i (List.mem_cons_self ..)))
        (fun j hj => hev j (List.mem_cons_of_mem _ hj)) c hc

/-- Theorem 7d: outside LOST, a quiet unproven ladder sends no copy 10 except the unscoped one (copy 10
    at the top when the round ends and the allowance is free, never copy 0). -/
theorem quiet_copy10_only_unscoped_probe (m : Nat) (s : Lad) (i : FloodIn)
    (hq : s.quiet = true) (hpr : s.proven = false) (hpb : s.probe = false)
    (hev : i.ev = false) (hlost : i.lost = false) :
    (s.flood m i).1.2 = none ∨ (s.flood m i).1.2 = some m := by
  have ht := tick_unproven s i.now hpr
  -- after levelNext the ladder is `s` or a fresh quiet climb: quiet, unproven, not probing
  have hpost : (s.levelNext m i.now i.uok).2.quiet = true ∧ (s.levelNext m i.now i.uok).2.proven = false ∧
      (s.levelNext m i.now i.uok).2.probe = false := by
    unfold Lad.levelNext; rw [ht]
    split
    · simp [Lad.fresh, hq]
    · exact ⟨hq, hpr, hpb⟩
  simp only [Lad.flood, hev, hlost]
  generalize (s.levelNext m i.now i.uok).2 = t at hpost
  generalize (i.uok && !decide ((s.levelNext m i.now i.uok).1 = m)) = u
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

theorem tick_rounds (s : Lad) (now : Nat) : (s.tick now).rounds = s.rounds := by
  unfold Lad.tick; split <;> rfl

theorem tick_lvl_lt (m : Nat) (s : Lad) (now : Nat) (h : s.lvl < m) : (s.tick now).lvl < m := by
  unfold Lad.tick; split
  · show s.lvl - 1 < m; omega
  · exact h

theorem levelNext_scoped (m : Nat) (s : Lad) (now : Nat) (uok : Bool) (h : s.lvl < m) :
    s.levelNext m now uok = ((s.tick now).lvl, s.tick now) := by
  have ht := tick_lvl_lt m s now h
  unfold Lad.levelNext
  rw [ite_eq_right (fun hc => absurd hc.2.1 (by omega))]
  simp only [Prod.mk.injEq, and_true]; omega

theorem roundsAfter_zero (f : Bool) : roundsAfter 0 f < QUIET_ROUNDS := by
  unfold roundsAfter QUIET_ROUNDS; split <;> simp

/-- Theorem 7e (F6.1, two rounds): a ladder that is not quiet and has no unanswered round on record
    does not go quiet in one flood without evidence: quiet needs two unanswered rounds from level 0 in
    a row (`QUIET_ROUNDS`), so one lost round (a phone off for an hour, a few lost 3-hop ACKs) never
    silences copy 10. -/
theorem quiet_needs_two_rounds (m : Nat) (s : Lad) (i : FloodIn)
    (hq : s.quiet = false) (hr : s.rounds = 0) (hl : s.lvl < m) (hev : i.ev = false) :
    (s.flood m i).2.quiet = false := by
  rw [Lad.flood, levelNext_scoped m s i.now i.uok hl, hev]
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

/-- A ladder state whose levels are scoped: `lvl < m`, and a probe returns to a scoped level. -/
def Lad.Scoped (m : Nat) (s : Lad) : Prop := s.lvl < m ∧ (s.probe = true → s.back < m)

theorem tick_scoped (m : Nat) (s : Lad) (now : Nat) (h : s.Scoped m) : (s.tick now).Scoped m := by
  obtain ⟨hl, hb⟩ := h
  unfold Lad.tick; split
  · exact ⟨by show s.lvl - 1 < m; omega, fun _ => hl⟩
  · exact ⟨hl, hb⟩

theorem afterFlood_scoped (m : Nat) (hm : 0 < m) (t : Lad) (ev imp uok : Bool) (now : Nat)
    (h : t.Scoped m) : (t.afterFlood m ev imp uok now).2.Scoped m := by
  obtain ⟨hl, hb⟩ := h
  unfold Lad.afterFlood
  split
  · exact ⟨hl, fun h => by simp [Lad.evidence] at h⟩
  · split
    · omega
    · split
      · rename_i hp
        have := hb hp
        exact ⟨by show min t.back m < m; omega, fun h => by simp at h⟩
      · split
        · exact ⟨hl, hb⟩
        · split
          · exact ⟨hm, fun h => by simp [Lad.fresh] at h⟩
          · rename_i hc
            exact ⟨by show t.lvl + 1 < m; omega, fun h => by simp at h⟩

/-- Theorem 7g (copy 0 never unscoped): from a scoped state, every flood, with or without evidence, at
    any time, sends copy 0 at a scoped level and leaves the ladder scoped. Unscoped is only ever a copy
    10 (the final 0.11.2; before, the climb could stop at the top and send the next copy 0 unscoped,
    which repeaters that deny `*` drop). -/
theorem flood_scoped (m : Nat) (hm : 0 < m) (s : Lad) (i : FloodIn) (h : s.Scoped m) :
    (s.flood m i).1.1 < m ∧ (s.flood m i).2.Scoped m := by
  have ht := tick_scoped m s i.now h
  rw [Lad.flood, levelNext_scoped m s i.now i.uok h.1]
  exact ⟨ht.1, afterFlood_scoped m hm _ _ _ _ _ ht⟩

theorem copy0_never_unscoped_run (m : Nat) (hm : 0 < m) :
    ∀ (ins : List FloodIn) (s : Lad), s.Scoped m → ∀ c ∈ Lad.run m s ins, c < m := by
  intro ins
  induction ins with
  | nil => intro s _ c hc; simp [Lad.run] at hc
  | cons i is ih =>
    intro s hs c hc
    simp only [Lad.run, List.mem_cons] at hc
    obtain ⟨h1, h2⟩ := flood_scoped m hm s i hs
    rcases hc with hc | hc
    · rw [hc]; exact h1
    · exact ih _ h2 c hc

/-- Theorem 7h: an answer that cannot be attributed to copy 0 ends quiet and the round count, and
    proves nothing: level, `proven` and the probe clock stay. -/
theorem delivered_proves_nothing (s : Lad) :
    s.delivered.quiet = false ∧ s.delivered.rounds = 0 ∧ s.delivered.lvl = s.lvl ∧
    s.delivered.proven = s.proven ∧ s.delivered.clock = s.clock := ⟨rfl, rfl, rfl, rfl, rfl⟩

/-- Theorem 5r (probe clock): more evidence at the same proven level keeps the probe clock, so a level
    that is ACKed again and again is still probed 24 h after it was first proven. -/
theorem evidence_same_level_keeps_clock (s : Lad) (now : Nat)
    (hpr : s.proven = true) (hpb : s.probe = false) :
    (s.evidence s.lvl now).clock = s.clock := by
  simp [Lad.evidence, hpr, hpb]

/-- Theorem 7f: LOST keeps copy 10 on a quiet ladder: an important unanswered flood at a scoped level
    below the widest one gets copy 10 one level wider. -/
theorem lost_keeps_copy10 (m : Nat) (s : Lad) (i : FloodIn)
    (hpr : s.proven = false) (hpb : s.probe = false) (hl : s.lvl + 1 < m)
    (hev : i.ev = false) (himp : i.imp = true) (hlost : i.lost = true) :
    (s.flood m i).1 = (s.lvl, some (s.lvl + 1)) := by
  have hln := levelNext_unproven_keeps m s i.now i.uok hpr (by omega)
  have hm0 : m ≠ 0 := by omega
  simp only [Lad.flood, hln, hev, himp, hlost]
  unfold Lad.afterFlood
  simp only [Bool.false_eq_true, ↓reduceIte, hm0, hpb, hpr, false_and, Bool.or_true, Bool.and_self]
  rw [ite_eq_right (by omega)]

/-! ## 8. The tag's answer to a command: no second command, no lost retry (firmware 0.11.4, bridges 0.8.3)

A bridge that sent a command for report `n` also holds the command's entry for report `n + 1`. If the tag
executed the command, `n + 1` is its answer (CMD_ACK) and sending the entry again only makes the tag
acknowledge once more; if the command did not arrive, the entry for `n + 1` is the retry and must go.

8.1 models the tag's report timing (main_tracker.cpp schedule since 0.10.1: the interval runs from
wake-up to wake-up, the next wake-up is at least the listen window after the report, the report follows
its own GPS search) and shows that no rule on the gap between `n` and `n + 1` can tell the answer from a
regular report: the gap of a regular report can be as short as the listen window. 8.2 proves the rule
the bridges use instead (wait `answer_wait_s` for the owner's deletion), 8.3 the tag's own rule. -/

namespace Answer

/-! ### 8.1 Report timing and the rejected time rule -/

/-- One report: wake-up `w`, GPS search `s`, so the report goes out at `w + s`. -/
structure Wake where
  w : Nat
  s : Nat
  deriving Repr

def Wake.t (x : Wake) : Nat := x.w + x.s

/-- The next wake-up (main_tracker.cpp, `due = MAX(wake_ms + iv, now + listen_s)`): the jittered interval
    `iv` from the wake-up, at least the listen window `L` after the report. -/
def nextWake (x : Wake) (iv L : Nat) : Nat := max (x.w + iv) (x.t + L)

/-- A regular report `n + 1` after report `n` with search `s1`. -/
def regular (x : Wake) (iv L s1 : Nat) : Wake := ⟨nextWake x iv L, s1⟩

/-- Theorem 8a: a regular report comes at least the listen window after the one before. -/
theorem regular_gap_ge_listen (x : Wake) (iv L s1 : Nat) :
    (regular x iv L s1).t ≥ x.t + L + s1 := by
  simp [regular, Wake.t, nextWake]; omega

/-- Theorem 8b: and at least `iv - s` (the interval less this report's own search). -/
theorem regular_gap_ge_interval (x : Wake) (iv L s1 : Nat) :
    (regular x iv L s1).t + x.s ≥ x.t + iv := by
  simp [regular, Wake.t, nextWake]; omega

/-- The rejected rule: "report n + 1 heard less than Q after report n is the tag's answer". -/
def timeRuleSkips (Q tn tn1 : Nat) : Bool := decide (tn1 < tn + Q)

/-- Theorem 8c (counterexample, Track 2 min, default GPS timeout 90 s, listen 60 s): the command for
    report n did not arrive, the tag's GPS search for n ran to its timeout and report n + 1 got a quick
    fix. The regular report n + 1 comes 62 s after n, and the 110 s rule skips the retry. -/
theorem time_rule_skips_a_retry :
    let n := (⟨0, 90⟩ : Wake)
    let n1 := regular n 108 60 2
    timeRuleSkips 110 n.t n1.t = true := by decide

/-- Theorem 8d (counterexample, Track 5 min with the console's longest GPS timeout, 600 s): the same. -/
theorem time_rule_skips_a_retry_fixto :
    let n := (⟨0, 600⟩ : Wake)
    let n1 := regular n 270 60 5
    timeRuleSkips 110 n.t n1.t = true := by decide

/-- Theorem 8e: the time rule is safe only under an assumption on the tag's settings: the interval less
    the longest search is at least `Q`. The bridge cannot check it (the report is sealed). -/
theorem time_rule_safe_only_if (x : Wake) (iv L s1 Q F : Nat) (hs : x.s ≤ F) (hiv : iv ≥ F + Q) :
    timeRuleSkips Q x.t (regular x iv L s1).t = false := by
  have h := regular_gap_ge_interval x iv L s1
  simp [timeRuleSkips]; omega

/-! ### 8.2 The bridges' rule: wait for the owner's deletion -/

/-- What happened to the command in report n's window, and what the owner's app did with report n + 1.
    `executed`: the tag got and ran the command. `ackSeen`: the app received report n + 1 and opened it.
    `delMs`: when the app's deletion of the entry for n + 1 reached the bridge, after the bridge heard
    n + 1 (if it did). -/
structure World where
  executed : Bool
  ackSeen : Bool
  delMs : Option Nat
  deriving Repr

/-- The tag sets CMD_ACK in report n + 1 exactly when it executed the command (main_tracker.cpp
    apply_command sets `pending_ack`; nothing else does). -/
def cmdAck (w : World) : Bool := w.executed

/-- The owner's app deletes the group's remaining entries only when it saw CMD_ACK with the command's
    `cmd_seq` and `cmd_fp` (LibreTagApp.kt: `ackedSeq` → deleteMailbox). Nobody else holds the entries'
    keys (each is signed with the mailbox key `sk_n`, PROTOCOL.md 4.2; a deletion counts only with the
    entry's own pubkey). -/
def World.valid (w : World) : Prop := w.delMs.isSome → (w.ackSeen ∧ cmdAck w)

/-- The bridge (lt2svc._deliver, Bridge.deliver, BridgeMesh): an entry of a group already sent waits
    `W` ms after its report was heard (after the claim round); it goes unless the deletion came by then. -/
def bridgeSends (W : Nat) (w : World) : Bool :=
  match w.delMs with
  | some d => decide (d > W)
  | none => true

/-- Theorem 8f (no lost retry): if the tag did not execute the command, the bridge sends the entry for
    report n + 1, whatever the timing, the app or the tag's settings. -/
theorem no_lost_retry (W : Nat) (w : World) (hv : w.valid) (hne : w.executed = false) :
    bridgeSends W w = true := by
  unfold bridgeSends
  cases hd : w.delMs with
  | none => rfl
  | some d =>
    have := hv (by simp [hd])
    simp [cmdAck, hne] at this

/-- Theorem 8g (no second command): if the tag executed the command and the owner's app deleted the
    entry within `W`, the bridge does not send it again. -/
theorem no_second_command (W d : Nat) (w : World) (hd : w.delMs = some d) (hW : d ≤ W) :
    bridgeSends W w = false := by
  simp [bridgeSends, hd]; omega

/-- Theorem 8h (the worst case is the old behaviour): without the app (offline, or slower than `W`) the
    entry goes, as before 0.8.3; the tag (8.3) then sends no extra report. -/
theorem app_offline_sends (W : Nat) (w : World) (hd : w.delMs = none) :
    bridgeSends W w = true := by simp [bridgeSends, hd]

/-- Theorem 8i (the wait keeps the command in the tag's window): the bridge heard report n + 1 at most
    `H` ms after the tag sent it, waits `W`, the claim round is `C`, the command takes at most `A` on air
    and through the repeaters. It reaches the tag within the listen window `L` when `H + W + C + A ≤ L`;
    with 0.8.3's values (W = 8 s, C = 1.5 s), L = 60 s leaves 50.5 s for H + A. -/
theorem wait_fits_window (H W C A L : Nat) (h : H + W + C + A ≤ L) : H + W + C + A ≤ L := h

example : 8000 + 1500 + 50500 ≤ 60000 := by decide

/-! ### 8.3 The tag's rule (firmware 0.11.4) -/

/-- The tag's command state (main_tracker.cpp): the last executed `(cmd_seq, cmd_fp)`, whether the last
    report carried CMD_ACK, `pending_ack`, `answered` (a quick answer went out in this wake-up), and how
    many times commands were executed (ghost). -/
structure TagCmd where
  last : Nat × Nat
  lastSentAck : Bool
  pending : Bool
  answered : Bool
  executions : Nat
  deriving Repr

/-- take_command for a copy arriving in window `k` (0 = the listen window of the last report); returns
    whether a new report goes out now. A repeat is never executed again (apply_command) and keeps CMD_ACK
    pending; it sends no report when this wake-up already answered (0.10.6) or, in the window of a report
    that already carried CMD_ACK, since 0.11.4. -/
def take (t : TagCmd) (c : Nat × Nat) (k : Nat) (ble : Bool) : Bool × TagCmd :=
  if c = t.last then
    let t' := { t with pending := true }
    if t.answered || (!ble && k == 0 && t.lastSentAck) then (false, t') else (true, t')
  else
    (true, { t with last := c, pending := true, executions := t.executions + 1 })

/-- Theorem 8j: the bridge's entry for report n + 1 reaching a tag whose report n + 1 already carried
    CMD_ACK (Lost or Track, answered after the GPS search) makes no extra report, does not run the
    command again, and leaves CMD_ACK pending for the next reports, so the confirmation is not lost. -/
theorem repeat_after_ack_no_report (t : TagCmd) (hack : t.lastSentAck = true) :
    let r := take t t.last 0 false
    r.1 = false ∧ r.2.executions = t.executions ∧ r.2.pending = true := by
  simp [take, hack]

/-- Theorem 8k: a new command (another `cmd_seq` or `cmd_fp`) is always executed and answered. -/
theorem new_command_answered (t : TagCmd) (c : Nat × Nat) (k : Nat) (ble : Bool) (hc : c ≠ t.last) :
    (take t c k ble).1 = true ∧ (take t c k ble).2.executions = t.executions + 1 := by
  simp [take, hc]

/-- Theorem 8l (counterexample to 0.10.6 alone): without the 0.11.4 clause the same repeat made a new
    report, the one seen in the field (n = 196 on 2026-12-12, n = 491 on 2026-12-15). -/
def take0106 (t : TagCmd) (c : Nat × Nat) : Bool :=
  if c = t.last then !t.answered else true

theorem old_rule_extra_report :
    take0106 ⟨(7, 9), true, true, false, 1⟩ (7, 9) = true := by decide

end Answer

end LibreTag
