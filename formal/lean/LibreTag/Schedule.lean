/-
  LibreTag formal model: LT3 schedule anchor soundness and the previous grid (PROTOCOL.md 2.6)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 2. LT3 schedule soundness: an oracle-free app over arbitrary traces with drops

  State of the code this mirrors: tag firmware 0.12.0 (`lt_sched_on_flood_sent`, `lt_sched_on_window_ack`,
  `lt_sched_on_prev_slot` in lt_core.c; the KEEP_ANCHOR branch of `take_ack` in main_tracker.cpp) and the apps
  (`AppAnchor` in quietmesh.py, `QuietPlan.kt`, `quietmesh.js`). C and Python agree here.

  The app's anchor state is computed only from what it observes: the reports it receives
  (`anchor_delta`, `SCHED_MISMATCH`, `MUST_FLOOD`, `sched_cfg`, copy kind), its own ACKs, the bridges' "ack
  sent" notes and the confirmation of its own commands. It never reads the tag's state. The theorem says that
  whenever the app claims an exact schedule, the tag listens on that grid.

  Abstraction: a grid is `(n, cfg)`, the anchor report and the schedule configuration (`interval_min`,
  `report_every`) it runs. Its `t0` is the first transmission time of report `n`, which tag and app agree on up
  to the early window `e` and the guard of PROTOCOL.md 2.6 (checked with real times by the executable model).
  Time is counted in slots (`tick`). The app's `due` is the slot of the next report announced by `next_in` in
  the last report it received; `since` counts slots since then. The app's own clock gives both.

  A report the app got late (`approx`: a node's or a bridge's offline queue; only a range for its time) is the
  step `late`. It is never a base for a grid, so the app keeps its anchor state and its claim clock, or stops
  claiming.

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

/-- `AppAnchor.on_command_confirmed`: a report shows the pending command, which was sent at a slot of grid
    `g`. That grid is `A`, the candidate goes, the schedule is known. -/
def App.onConfirmed (app : App) (g : Nat) : App :=
  if hasN app.a g then { app with cand := none, known := true }
  else if hasN app.cand g then { app with a := app.cand, cand := none, known := true }
  else app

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
  foreign : Bool      -- another controller's re-anchoring ACK reached the tag first
  floodObs : Bool     -- the app received a flood copy of the report (when the tag flooded)
  idle : Bool         -- the tag is in IDLE (the report shows the mode; KEEP_ANCHOR counts only in IDLE)
  note : Bool         -- the bridge's "ack sent" note of that other ACK reached the app
  due : Nat           -- next_in of this report, in slots
  confirm : Option Nat := none  -- the report confirms the app's command, sent at a slot of this grid
  deriving DecidableEq, Repr

/-- The tag floods report `r.n`: its first copy is a flood, or MUST_FLOOD and no ACK in the window. -/
def tagFloods (r : Rep) : Bool :=
  r.floodFirst || (r.mf && !r.foreign && !r.ackOk)

/-- The anchor moves to report `n` (firmware 0.12.0, PROTOCOL.md 2.6 "The previous grid"). The body of
    `lt_sched_on_flood_sent` and of `lt_sched_on_window_ack` is the same up to the grid's time base, which
    this model does not carry: when the anchor is `n` already nothing changes (copy 10 or copy 1 of the same
    report, or an ACK of the report a flood already moved to); otherwise the old anchor becomes the one
    previous grid, for 3 slots. -/
def Tag.move (t : Tag) (n : Nat) : Tag :=
  match t.anchor with
  | some a => if a.n = n then t else { t with anchor := some ⟨n, t.cfg⟩, prev := some a, prevLeft := PREV_GRID_SLOTS }
  | none => { t with anchor := some ⟨n, t.cfg⟩ }

/-- Firmware up to 0.11.x: an ACK that re-anchors dropped the previous grid at once. Only for the
    counterexample `ack_0_11_drops_grid_at_once`. -/
def Tag.reanchorOld (t : Tag) (n : Nat) : Tag :=
  { t with anchor := some ⟨n, t.cfg⟩, prev := none, prevLeft := 0 }

/-- `lt_sched_on_prev_slot`: a slot of the previous grid passed; after the last one the grid is gone. -/
def Tag.slot (t : Tag) : Tag :=
  if t.prevLeft ≤ 1 then { t with prev := none, prevLeft := 0 } else { t with prevLeft := t.prevLeft - 1 }

/-- The tag honours KEEP_ANCHOR only with a valid anchor whose grid matches cfg, and only in IDLE
    (main_tracker.cpp `take_ack`: `!a.keep_anchor || grid_changed || mode != LT_MODE_IDLE` re-anchors). -/
def Tag.keeps (t : Tag) (r : Rep) : Bool :=
  r.keep && t.anchor.isSome && !t.mismatch && r.idle

/-- The tag's side of a report (main_tracker.cpp): a flood copy, an ACK with or without KEEP_ANCHOR, another
    controller's re-anchoring ACK, or nothing. Every move goes through `Tag.move`. -/
def Tag.report (t : Tag) (r : Rep) : Tag :=
  let t0 := { t with lastN := r.n }
  if r.floodFirst then
    let t1 := t0.move r.n
    if r.foreign || (r.ackOk && !t.keeps r) then t1.move r.n else t1
  else if r.foreign then t0.move r.n
  else if r.ackOk then (if t.keeps r then t0 else t0.move r.n)
  else if r.mf then t0.move r.n
  else t0

/-- The app's side of a report: the PWA/Android call sequence (on_report, then on_report again with
    live_ack for a candidate, then the flood copy if it comes). `mfRule`: MUST_FLOOD makes `n` a candidate.
    The note of another controller's ACK makes `n` a candidate, whatever the app ACKed itself
    (`QuietPlan.onForeignAck`, `anchorOnForeignAck`); for a report the app does not have it stops the claim. -/
def App.reportCore (mfRule : Bool) (t : Tag) (app : App) (r : Rep) : App :=
  let d := t.delta r.n
  let mm := t.mismatch
  let c := t.cfg
  if r.obs then
    let a1 := app.onReport r.n r.floodFirst d mm c false r.due
    let live := !r.floodFirst && ((r.ackSent && !r.keep) || (mfRule && r.mf) || (r.foreign && r.note))
    let a2 := if live then a1.onReport r.n false d mm c true r.due else a1
    if tagFloods r && !r.floodFirst && r.floodObs then a2.onReport r.n true d mm c false r.due else a2
  else if tagFloods r && r.floodObs then app.onReport r.n true d mm c false r.due
  else if r.foreign && r.note then { app with known := false }   -- AppAnchor.on_foreign_ack_ahead
  else app

/-- A copy of the report reached the app with its exact time. -/
def Rep.seen (r : Rep) : Bool := r.obs || (tagFloods r && r.floodObs)

/-- The app's step for a report: a confirmed command first settles the grids, then the report's own rules run
    (`LibreTagApp.handleReport`, `App._addReport`). -/
def App.report (mfRule : Bool) (t : Tag) (app : App) (r : Rep) : App :=
  App.reportCore mfRule t (match r.confirm with
    | some g => if r.seen then app.onConfirmed g else app
    | none => app) r

/-- A report that came late, with only a range for its time. `hide`: the app takes it as a sign that the anchor
    moved and stops claiming; otherwise the anchor state stays. Either way the claim clock (`since`, `due`)
    still counts from the last report with an exact time. The soundness theorem allows both. -/
def App.onLate (app : App) (hide : Bool) : App :=
  if hide then { app with known := false } else app

/-- The anchor moves at this report and the app has no copy of it: a flood, or another controller's ACK. -/
def unseenMove (r : Rep) : Bool :=
  !r.obs && !(tagFloods r && r.floodObs) && (tagFloods r || r.foreign)

/-- The ghost `lag`: reset by any report the app received; one more for an anchor move it has no copy of. -/
def nextLag (t : Tag) (r : Rep) : Nat :=
  if r.obs || (tagFloods r && r.floodObs) then 0
  else if tagFloods r || r.foreign then t.lag + 1 else t.lag

inductive Step where
  | report (r : Rep)
  /-- A slot passes: the previous grid loses a slot; the app's clock moves on. -/
  | tick
  /-- A report of the past reaches the app late, without an exact time. The tag does nothing. -/
  | late (hide : Bool)
  /-- The tag's schedule configuration changes: SET_IDLE, or an unannounced USB console edit. -/
  | cfgChange (c : Nat)
  deriving DecidableEq, Repr

def step (mfRule : Bool) (s : Tag × App) : Step → Tag × App
  | .report r => ({ s.1.report r with lag := nextLag s.1 r }, App.report mfRule s.1 s.2 r)
  | .tick => (s.1.slot, { s.2 with since := s.2.since + 1 })
  | .late hide => (s.1, s.2.onLate hide)
  | .cfgChange c => ({ s.1 with cfg := c }, s.2)

/-- What the environment may do. Report counters grow. The app ACKs only what it received, and sets
    KEEP_ANCHOR only on a report that shows IDLE (`QuietPlan.shouldKeepAnchor`; the tag's mode does not change
    between the report and its ACK). Another controller's re-anchoring ACK of a hello or routed copy this app
    received (without MUST_FLOOD) is covered when the app sent its own ACK without KEEP_ANCHOR or got the
    bridge's note: this is an assumption about the radio and the relays, not something the protocol ensures.
    An anchor move the app has no copy of (a flood, or since 0.12.0 another controller's ACK) is covered by the
    note for it, or else it comes no earlier than the next report the app was told of, and such moves are at
    least one slot apart. -/
def Step.valid (t : Tag) (app : App) : Step → Prop
  | .report r =>
      t.lastN < r.n ∧ (r.ackSent = true → r.obs = true) ∧ (r.ackOk = true → r.ackSent = true) ∧
      (r.foreign = true → r.obs = true → r.floodFirst = false → r.mf = false →
        (r.ackSent = true ∧ r.keep = false) ∨ r.note = true) ∧
      (r.ackSent = true → r.keep = true → r.idle = true) ∧
      (unseenMove r = true → (r.foreign && r.note) = false → t.lag + app.due ≤ app.since)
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
  anchorN : ∀ a, t.anchor = some a → a.n ≤ t.lastN
  lagDue : app.known = true → 1 ≤ t.lag → app.due + t.lag ≤ app.since + 1
  exact : ∀ g, app.known = true → app.cand = none → app.a = some g → t.lag = 0 → t.anchor = some g
  prevOk : ∀ g, app.known = true → app.cand = none → app.a = some g → t.lag = 1 →
    app.due + PREV_GRID_SLOTS ≤ t.prevLeft + app.since ∧ (0 < t.prevLeft → t.prev = some g)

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

@[simp] theorem move_lastN (t : Tag) (n : Nat) : (t.move n).lastN = t.lastN := by
  unfold Tag.move; cases t.anchor with
  | none => rfl
  | some a => simp only; split <;> rfl

@[simp] theorem move_cfg (t : Tag) (n : Nat) : (t.move n).cfg = t.cfg := by
  unfold Tag.move; cases t.anchor with
  | none => rfl
  | some a => simp only; split <;> rfl

/-- A move to another report: the anchor is `n`. -/
theorem move_anchor (t : Tag) (n : Nat) (h : ∀ a, t.anchor = some a → a.n ≠ n) :
    (t.move n).anchor = some ⟨n, t.cfg⟩ := by
  unfold Tag.move; cases ha : t.anchor with
  | none => rfl
  | some a => simp only; rw [ite_eq_right (h a ha)]

/-- After a move the anchor's report is `n`, whatever it was. -/
theorem move_anchor_n (t : Tag) (n : Nat) : ∃ a, (t.move n).anchor = some a ∧ a.n = n := by
  unfold Tag.move; cases ha : t.anchor with
  | none => exact ⟨_, rfl, rfl⟩
  | some a =>
    simp only
    by_cases h : a.n = n
    · rw [ite_eq_left h]; exact ⟨a, ha, h⟩
    · rw [ite_eq_right h]; exact ⟨_, rfl, rfl⟩

/-- Theorem 2p (every move keeps the old grid): when the anchor moves from grid `a` to another report,
    `a` is the previous grid with 3 slots. Floods and ACKs alike (firmware 0.12.0). -/
theorem move_keeps_old_grid (t : Tag) (n : Nat) (a : Grid) (h : t.anchor = some a) (hne : a.n ≠ n) :
    (t.move n).anchor = some ⟨n, t.cfg⟩ ∧ (t.move n).prev = some a ∧
    (t.move n).prevLeft = PREV_GRID_SLOTS := by
  unfold Tag.move; rw [h]; simp only; rw [ite_eq_right hne]; exact ⟨rfl, rfl, rfl⟩

/-- Theorem 2q: an ACK of the report a flood already moved the anchor to changes nothing (and copy 10 or
    copy 1 of the same report does not move it again): the previous grid keeps its slots. -/
theorem move_idempotent (t : Tag) (n : Nat) : (t.move n).move n = t.move n := by
  obtain ⟨a, ha, hn⟩ := move_anchor_n t n
  generalize t.move n = u at ha
  unfold Tag.move; rw [ha]; simp only; rw [ite_eq_left hn]

theorem tag_report_lastN (t : Tag) (r : Rep) : (t.report r).lastN = r.n := by
  unfold Tag.report
  simp only
  repeat' split
  all_goals simp

/-- A report leaves the anchor where it was or moves it to this report, with the current cfg. -/
theorem report_anchor_cases (t : Tag) (r : Rep) :
    (t.report r).anchor = t.anchor ∨ ∃ a, (t.report r).anchor = some a ∧ a.n = r.n := by
  unfold Tag.report
  simp only
  repeat' split
  all_goals first
    | exact Or.inl rfl
    | (rw [move_idempotent]; exact Or.inr (move_anchor_n _ _))
    | exact Or.inr (move_anchor_n _ _)

/-- In every case where the tag moves its anchor at report `r`, its state is `move`. -/
theorem report_eq_move (t : Tag) (r : Rep) (h : (r.floodFirst || r.foreign || (r.mf && !r.ackOk)) = true)
    (hk : r.ackOk = false) : t.report r = ({ t with lastN := r.n } : Tag).move r.n := by
  unfold Tag.report
  simp only [hk, Bool.false_and, Bool.or_false, Bool.not_false, Bool.and_true] at h ⊢
  cases hff : r.floodFirst <;> cases hf : r.foreign <;> cases hm : r.mf <;>
    simp [hff, hf, hm, move_idempotent] at h ⊢

/-! ### Preservation -/

theorem tick_preserves (t : Tag) (app : App) (h : Inv t app) :
    Inv t.slot { app with since := app.since + 1 } := by
  have hrest : t.slot.lastN = t.lastN ∧ t.slot.anchor = t.anchor ∧ t.slot.lag = t.lag := by
    unfold Tag.slot; split <;> exact ⟨rfl, rfl, rfl⟩
  obtain ⟨h1, h2, h3⟩ := hrest
  refine ⟨by rw [h1]; exact h.lastN, by rw [h1, h2]; exact h.anchorN, ?_, ?_, ?_⟩
  · intro hk hl; rw [h3] at hl ⊢; have := h.lagDue hk hl; simp only at this ⊢; omega
  · intro g hk hc ha hl; rw [h3] at hl; rw [h2]; exact h.exact g hk hc ha hl
  · intro g hk hc ha hl
    rw [h3] at hl
    obtain ⟨hs, hp⟩ := h.prevOk g hk hc ha hl
    unfold Tag.slot
    simp only [PREV_GRID_SLOTS] at hs ⊢
    split
    · exact ⟨by simp only; omega, fun h0 => absurd h0 (by simp)⟩
    · exact ⟨by simp only; omega, fun _ => hp (by omega)⟩

theorem cfg_preserves (t : Tag) (app : App) (c : Nat) (h : Inv t app) :
    Inv { t with cfg := c } app :=
  ⟨h.lastN, h.anchorN, h.lagDue, h.exact, h.prevOk⟩

theorem late_preserves (t : Tag) (app : App) (hide : Bool) (h : Inv t app) : Inv t (app.onLate hide) := by
  cases hide with
  | false => exact h
  | true =>
    exact ⟨h.lastN, h.anchorN, fun hk => by simp [App.onLate] at hk, fun g hk => by simp [App.onLate] at hk,
      fun g hk => by simp [App.onLate] at hk⟩

@[simp] theorem onConfirmed_lastN (app : App) (g : Nat) : (app.onConfirmed g).lastN = app.lastN := by
  unfold App.onConfirmed; split <;> (try split) <;> rfl

/-- The app's state after the confirm step and before the report's own rules. -/
def App.confirmStep (app : App) (r : Rep) : App :=
  match r.confirm with
  | some g => if r.seen then app.onConfirmed g else app
  | none => app

theorem report_eq_core (mfRule : Bool) (t : Tag) (app : App) (r : Rep) :
    App.report mfRule t app r = App.reportCore mfRule t (app.confirmStep r) r := rfl

@[simp] theorem confirmStep_lastN (app : App) (r : Rep) : (app.confirmStep r).lastN = app.lastN := by
  unfold App.confirmStep; split
  · split <;> simp
  · rfl

theorem confirmStep_unseen (app : App) (r : Rep) (h : r.seen = false) : app.confirmStep r = app := by
  unfold App.confirmStep; split <;> simp [h]

/-- The app's handling of a report it received, written out: first sighting, the candidate, the flood copy. -/
theorem report_obs_eq (mfRule : Bool) (t : Tag) (app : App) (r : Rep) (hobs : r.obs = true)
    (hlt : app.lastN < r.n) :
    App.reportCore mfRule t app r =
      (let a1 := app.first r.n r.floodFirst (t.delta r.n) t.mismatch t.cfg false r.due
       let a2 := if (!r.floodFirst && ((r.ackSent && !r.keep) || (mfRule && r.mf) || (r.foreign && r.note)))
         then a1.again r.n false t.cfg true else a1
       if tagFloods r && !r.floodFirst && r.floodObs then a2.again r.n true t.cfg false else a2) := by
  unfold App.reportCore
  simp only [hobs, ↓reduceIte]
  rw [onReport_first _ _ _ _ _ _ _ _ hlt]
  split <;> split <;> simp only [onReport_again, first_lastN, again_lastN]

theorem report_obs_lastN (mfRule : Bool) (t : Tag) (app : App) (r : Rep) (hobs : r.obs = true)
    (hlt : app.lastN < r.n) : (App.reportCore mfRule t app r).lastN = r.n := by
  rw [report_obs_eq mfRule t app r hobs hlt]
  simp only
  split <;> split <;> simp

/-- A report the app received: afterwards the app's claim, if any, is exactly the tag's anchor. The app's
    grids before the report (`app`) may be anything: only its `lastN` counts. -/
theorem report_obs_exact (t : Tag) (app app0 : App) (r : Rep) (hv : (Step.report r).valid t app0)
    (hlast : app.lastN ≤ t.lastN) (hanc : ∀ a, t.anchor = some a → a.n ≤ t.lastN) (hobs : r.obs = true)
    (g : Grid) (hc : (App.reportCore true t app r).cand = none)
    (ha : (App.reportCore true t app r).a = some g) :
    (t.report r).anchor = some g := by
  obtain ⟨hn, hsent, hok, hfor, hidle, _⟩ := hv
  have hlt : app.lastN < r.n := by omega
  have hpos : 0 < r.n := by omega
  have hmv : (({ t with lastN := r.n } : Tag).move r.n).anchor = some ⟨r.n, t.cfg⟩ :=
    move_anchor _ _ (fun a ha' => by have := hanc a ha'; omega)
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
    split
    · rw [move_idempotent]; exact hmv
    · exact hmv
  | false =>
    have hno := first_cheap_noN app r.n (t.delta r.n) t.mismatch t.cfg false r.due hpos
    have hc1 := first_cheap_cand app r.n (t.delta r.n) t.mismatch t.cfg r.due
    simp only [hff, Bool.not_false, Bool.true_and, Bool.and_true, Bool.true_and] at hc ha
    by_cases hlive : ((r.ackSent && !r.keep) || r.mf || (r.foreign && r.note)) = true
    · -- a candidate was added: only a flood copy of n clears it, and then A = n = the tag's anchor
      simp only [hlive, ↓reduceIte, again_live _ _ _ hno hc1] at hc ha
      by_cases hfl : (tagFloods r && r.floodObs) = true
      · simp only [hfl, ↓reduceIte] at ha
        simp only [App.again, hno, Bool.false_eq_true, ↓reduceIte, Option.some.injEq] at ha
        subst ha
        simp only [Bool.and_eq_true, tagFloods, hff, Bool.false_or] at hfl
        obtain ⟨⟨⟨hmf, hnf⟩, hna⟩, _⟩ := hfl
        simp only [Bool.not_eq_true'] at hnf hna
        rw [report_eq_move t r (by simp [hmf, hna]) hna]
        exact hmv
      · simp only [hfl, Bool.false_eq_true, ↓reduceIte] at hc
        simp at hc
    · simp only [hlive, Bool.false_eq_true, ↓reduceIte] at hc ha
      simp only [Bool.or_eq_true, Bool.and_eq_true, Bool.not_eq_true', not_or, not_and] at hlive
      obtain ⟨⟨hnotre, hnmf⟩, hnfn⟩ := hlive
      have hmf : r.mf = false := by simpa using hnmf
      have hfl : tagFloods r = false := by simp [tagFloods, hff, hmf]
      simp only [hfl, Bool.false_and, Bool.false_eq_true, ↓reduceIte] at ha
      have hex := first_cheap_exact app t r.n false r.due g ha
      have hnfor : r.foreign = false := by
        cases hf : r.foreign
        · rfl
        · rcases hfor hf hobs hff hmf with ⟨hs, hkp⟩ | hnt
          · exact absurd (hnotre hs) (by simp [hkp])
          · exact absurd (hnfn hf) (by simp [hnt])
      unfold Tag.report
      simp only [hff, hnfor, hmf, Bool.false_eq_true, ↓reduceIte]
      cases hak : r.ackOk
      · simp [hex.1]
      · have hs := hok hak
        have hkp : r.keep = true := by
          cases hk' : r.keep
          · exact absurd (hnotre hs) (by simp [hk'])
          · rfl
        have hid := hidle hs hkp
        simp [Tag.keeps, hkp, hid, hex.1, hex.2]

/-- Theorem 2a (single step): every valid step preserves `Inv` (with the MUST_FLOOD candidate rule). -/
theorem step_preserves_inv (t : Tag) (app : App) (act : Step)
    (h : Inv t app) (hv : act.valid t app) :
    Inv (step true (t, app) act).1 (step true (t, app) act).2 := by
  cases act with
  | tick => exact tick_preserves t app h
  | cfgChange c => exact cfg_preserves t app c h
  | late hide => exact late_preserves t app hide h
  | report r =>
    simp only [step, report_eq_core]
    have hv' := hv
    obtain ⟨hn, hsent, hok, hfor, hidle, hmiss⟩ := hv
    have hlt : app.lastN < r.n := by have := h.lastN; omega
    have hlt' : (app.confirmStep r).lastN < r.n := by simpa using hlt
    have hancN : ∀ a, (t.report r).anchor = some a → a.n ≤ r.n := by
      intro a ha
      rcases report_anchor_cases t r with heq | ⟨b, hb, hbn⟩
      · rw [heq] at ha; have := h.anchorN a ha; omega
      · rw [hb] at ha; cases ha; omega
    cases hobs : r.obs with
    | true =>
      have hlag : nextLag t r = 0 := by simp [nextLag, hobs]
      refine ⟨?_, ?_, ?_, ?_, ?_⟩
      · simp only [tag_report_lastN, report_obs_lastN true t _ r hobs hlt']; exact Nat.le_refl _
      · simp only [tag_report_lastN]; exact hancN
      · intro _ hl; simp only [hlag] at hl; omega
      · intro g _ hc ha _
        exact report_obs_exact t _ app r hv' (by simpa using h.lastN) h.anchorN hobs g hc ha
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
      cases hmove : (tagFloods r || r.foreign) with
      | false =>
        -- nothing moved: only the tag's counter grows
        have hfl : tagFloods r = false ∧ r.foreign = false := by simpa using hmove
        have hmf : r.mf = false ∧ r.floodFirst = false := by
          have := hfl.1
          simp [tagFloods, hfl.2, hnok] at this; exact ⟨this.2, this.1⟩
        have htag : t.report r = { t with lastN := r.n } := by
          simp [Tag.report, hmf.1, hmf.2, hfl.2, hnok]
        have happ : App.reportCore true t (app.confirmStep r) r = app := by
          rw [confirmStep_unseen app r (by simp [Rep.seen, hobs, hfl.1])]
          simp [App.reportCore, hobs, hfl.1, hfl.2]
        have hlag : nextLag t r = t.lag := by simp [nextLag, hobs, hfl.1, hfl.2]
        rw [htag, happ, hlag]
        exact ⟨by have := h.lastN; simp only; omega,
          fun a ha => by have := h.anchorN a ha; simp only; omega, h.lagDue, h.exact, h.prevOk⟩
      | true =>
        have hm : (r.floodFirst || r.foreign || (r.mf && !r.ackOk)) = true := by
          simp only [tagFloods, hnok] at hmove ⊢
          revert hmove
          cases r.floodFirst <;> cases r.foreign <;> cases r.mf <;> simp
        have htag : t.report r = ({ t with lastN := r.n } : Tag).move r.n := report_eq_move t r hm hnok
        have hnew : ∀ a, t.anchor = some a → a.n ≠ r.n := fun a ha => by have := h.anchorN a ha; omega
        have hanc' : ∀ a, (({ t with lastN := r.n } : Tag).move r.n).anchor = some a → a.n ≤ r.n := by
          intro a ha; rw [← htag] at ha; exact hancN a ha
        cases hfo : (tagFloods r && r.floodObs) with
        | true =>
          -- the app got a flood copy: A = n = the tag's anchor
          have hlag : nextLag t r = 0 := by simp [nextLag, hobs, hfo]
          have happ : App.reportCore true t (app.confirmStep r) r =
              (app.confirmStep r).first r.n true (t.delta r.n) t.mismatch t.cfg false r.due := by
            simp only [App.reportCore, hobs, hfo, ↓reduceIte, Bool.false_eq_true]
            exact onReport_first _ _ _ _ _ _ _ _ hlt'
          rw [htag, happ, hlag]
          refine ⟨?_, ?_, ?_, ?_, ?_⟩
          · simp
          · simp only [move_lastN]; exact hanc'
          · intro _ hl; simp at hl
          · intro g _ _ ha _
            simp only [first_flood_a, Option.some.injEq] at ha
            subst ha
            exact move_anchor _ _ hnew
          · intro g _ _ _ hl; simp at hl
        | false =>
          have hlag : nextLag t r = t.lag + 1 := by simp [nextLag, hobs, hfo, hmove]
          have hcs := confirmStep_unseen app r (by simp [Rep.seen, hobs, hfo])
          cases hnote : (r.foreign && r.note) with
          | true =>
            -- another controller's ACK of a report this app does not have, and its note came: no claim
            have happ : App.reportCore true t (app.confirmStep r) r = { app with known := false } := by
              rw [hcs]; simp [App.reportCore, hobs, hfo, hnote]
            rw [htag, happ, hlag]
            refine ⟨?_, ?_, ?_, ?_, ?_⟩
            · have := h.lastN; simp only [move_lastN]; omega
            · simp only [move_lastN]; exact hanc'
            · intro hk; simp at hk
            · intro g hk; simp at hk
            · intro g hk; simp at hk
          | false =>
            -- an anchor move the app has no sign of: the app is unchanged, the old anchor becomes prev
            have happ : App.reportCore true t (app.confirmStep r) r = app := by
              rw [hcs]; simp [App.reportCore, hobs, hfo, hnote]
            have hun : unseenMove r = true := by simp [unseenMove, hobs, hfo, hmove]
            have hdue := hmiss hun hnote
            rw [htag, happ, hlag]
            refine ⟨?_, ?_, ?_, ?_, ?_⟩
            · have := h.lastN; simp only [move_lastN]; omega
            · simp only [move_lastN]; exact hanc'
            · intro _ _; simp only; omega
            · intro g _ _ _ hl; simp at hl
            · intro g hk hc ha hl
              have hl0 : t.lag = 0 := by simp only at hl; omega
              have hanc := h.exact g hk hc ha hl0
              obtain ⟨_, hp, hpl⟩ := move_keeps_old_grid { t with lastN := r.n } r.n g hanc (hnew g hanc)
              simp only [hp, hpl, PREV_GRID_SLOTS]
              exact ⟨by omega, fun _ => trivial⟩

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
      · obtain ⟨hpl, hp⟩ := h.prevOk g hk hc hcl h1
        simp only [PREV_GRID_SLOTS] at hpl
        exact Or.inr ⟨hp (by omega), by omega⟩
      · have := h.lagDue hk (by omega)
        omega
  · simp at hcl

/-- Theorem 2c (trace level): from any state satisfying `Inv`, after ANY valid trace of reports (with any
    drops of copies, ACKs and notes, any KEEP_ANCHOR policy, another controller's ACKs, confirmed commands),
    late reports, slots and schedule changes, `Inv` still holds. -/
theorem run_preserves_inv (acts : List Step) (s : Tag × App) (h : Inv s.1 s.2)
    (hv : ValidRun true s acts) : Inv (run true s acts).1 (run true s acts).2 := by
  induction acts generalizing s with
  | nil => exact h
  | cons act rest ih =>
    simp only [run, List.foldl_cons]
    exact ih (step true s act) (step_preserves_inv s.1 s.2 act h hv.1) hv.2

/-- Theorem 2d (LT3 schedule soundness): after any valid trace, whenever the app claims an exact schedule,
    the tag actually listens on that grid. Since 0.12.0 the trace may hold another controller's
    re-anchoring ACK of a report this app never received (two controllers of one tag). -/
theorem lt3_schedule_sound (acts : List Step) (s : Tag × App) (h : Inv s.1 s.2)
    (hv : ValidRun true s acts) (g : Grid) (hcl : (run true s acts).2.claims = some g) :
    (run true s acts).1.isActive g :=
  inv_sound _ _ (run_preserves_inv acts s h hv) g hcl

/-- A fresh app (no grid yet) and any tag with no ghost lag satisfy `Inv`. -/
theorem inv_fresh (t : Tag) (app : App) (hl : app.lastN ≤ t.lastN) (hn : ∀ a, t.anchor = some a → a.n ≤ t.lastN)
    (ha : app.a = none) (hlag : t.lag = 0) : Inv t app :=
  ⟨hl, hn, fun _ h => by omega, fun g _ _ h => by simp [ha] at h, fun g _ _ h => by simp [ha] at h⟩

/-- An app that holds exactly the tag's anchor also satisfies `Inv`. -/
theorem inv_synced (t : Tag) (app : App) (hl : app.lastN ≤ t.lastN) (hn : ∀ a, t.anchor = some a → a.n ≤ t.lastN)
    (ha : app.a = t.anchor) (hlag : t.lag = 0) : Inv t app :=
  ⟨hl, hn, fun _ h => by omega, fun g _ _ h _ => by rw [← ha]; exact h, fun g _ _ _ h => by omega⟩

/-! ### The previous grid (PROTOCOL.md 2.6, firmware 0.12.0)

The tag listens on the old grid for 3 slots after any anchor move, and on at most one previous grid. -/

/-- A report does nothing to the schedule or moves the anchor to this report. -/
theorem report_cases (t : Tag) (r : Rep) :
    t.report r = { t with lastN := r.n } ∨ t.report r = ({ t with lastN := r.n } : Tag).move r.n := by
  unfold Tag.report
  simp only
  repeat' split
  all_goals first
    | exact Or.inl rfl
    | exact Or.inr (move_idempotent _ _)
    | exact Or.inr rfl

/-- Theorem 2r (the old grid survives every move). Whatever happens at report `r` (a flood copy, the
    app's ACK with or without KEEP_ANCHOR, another controller's ACK, any mix): if the anchor is no longer
    the grid `a` afterwards, the tag still listens on `a`, as the previous grid with 3 slots left. -/
theorem report_move_keeps_old_grid (t : Tag) (r : Rep) (a : Grid) (hanc : t.anchor = some a)
    (hn : a.n ≠ r.n) (hch : (t.report r).anchor ≠ some a) :
    (t.report r).isActive a ∧ (t.report r).prev = some a ∧ (t.report r).prevLeft = PREV_GRID_SLOTS := by
  rcases report_cases t r with h | h
  · rw [h] at hch; exact absurd hanc hch
  · rw [h]
    obtain ⟨_, hp, hl⟩ := move_keeps_old_grid { t with lastN := r.n } r.n a hanc hn
    exact ⟨Or.inr ⟨hp, by rw [hl]; decide⟩, hp, hl⟩

/-- `k` slots pass with no report in between. -/
def Tag.slots (t : Tag) : Nat → Tag
  | 0 => t
  | k + 1 => (t.slots k).slot

/-- Theorem 2s (exactly 3 slots): a previous grid with 3 slots is listened on now and after one and two
    more slots; after the third it is gone. The anchor is not touched. -/
theorem old_grid_three_slots (t : Tag) (a : Grid) (hp : t.prev = some a) (hl : t.prevLeft = PREV_GRID_SLOTS) :
    (t.slots 0).isActive a ∧ (t.slots 1).isActive a ∧ (t.slots 2).isActive a ∧
    (t.slots 3).prev = none ∧ (t.slots 3).anchor = t.anchor := by
  unfold PREV_GRID_SLOTS at hl
  simp [Tag.slots, Tag.slot, Tag.isActive, hp, hl]

/-- Theorem 2t (at most one previous grid): the tag never listens on more than two grids. -/
theorem at_most_two_grids (t : Tag) (g1 g2 g3 : Grid) (h1 : t.isActive g1) (h2 : t.isActive g2)
    (h3 : t.isActive g3) : g1 = g2 ∨ g1 = g3 ∨ g2 = g3 := by
  rcases h1 with a | ⟨a, _⟩ <;> rcases h2 with b | ⟨b, _⟩ <;> rcases h3 with c | ⟨c, _⟩ <;>
    first
      | exact Or.inl (Option.some.inj (a.symm.trans b))
      | exact Or.inr (Or.inl (Option.some.inj (a.symm.trans c)))
      | exact Or.inr (Or.inr (Option.some.inj (b.symm.trans c)))

/-- Theorem 2u (the stated limit): a second anchor move within the 3 slots replaces the previous grid.
    The grid before it is dropped early; the tag listens on the two newest. -/
theorem second_move_drops_first_grid (t : Tag) (a : Grid) (n1 n2 : Nat) (h : t.anchor = some a)
    (h1 : a.n ≠ n1) (h2 : n1 ≠ n2) (h3 : a.n ≠ n2) :
    ¬ ((t.move n1).move n2).isActive a ∧ ((t.move n1).move n2).isActive ⟨n1, t.cfg⟩ := by
  obtain ⟨ha1, _, _⟩ := move_keeps_old_grid t n1 a h h1
  obtain ⟨ha2, hp2, hl2⟩ := move_keeps_old_grid (t.move n1) n2 ⟨n1, t.cfg⟩ ha1 h2
  refine ⟨?_, Or.inr ⟨hp2, by rw [hl2]; decide⟩⟩
  rintro (hx | ⟨hx, _⟩)
  · rw [ha2] at hx; cases hx; exact h3 rfl
  · rw [hp2] at hx; cases hx; exact h1 rfl

/-! ### Counterexamples: why each rule is needed -/

def g10 : Grid := ⟨10, 7⟩
def tag0 : Tag := { anchor := some g10, prev := none, prevLeft := 0, cfg := 7, lastN := 10, lag := 0 }
def app0 : App := { a := some g10, cand := none, known := true, lastN := 10, seen := [10], since := 0, due := 6 }

/-- A hello or routed copy with MUST_FLOOD that the app receives but does not ACK (the PWA never ACKs copy 11;
    a report that arrives after 40 s gets no live ACK), the flood missed, 3 slots: the tag no longer listens on
    grid 10. -/
def mfTrace : List Step :=
  [.report { n := 11, floodFirst := false, mf := true, obs := true, ackSent := false, keep := false,
             ackOk := false, foreign := false, floodObs := false, idle := true, note := false, due := 6 },
   .tick, .tick, .tick]

/-- Theorem 2e: the apps as they were (MUST_FLOOD not passed to AppAnchor) claim a dead grid on a valid
    trace; with the rule the same trace is fine. -/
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
             ackOk := false, foreign := false, floodObs := false, idle := true, note := false, due := 6 },
   .tick, .tick, .tick]

/-- Theorem 2f: without the time limit on the claim, a valid trace makes the app claim a dead grid. -/
theorem no_claim_expiry_counterexample :
    ValidRun true (tag0, app0) missTrace ∧
    (run true (tag0, app0) missTrace).2.claimsNoExpiry = some g10 ∧
    ¬ (run true (tag0, app0) missTrace).1.isActive g10 ∧
    (run true (tag0, app0) missTrace).2.claims = none := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · simp (config := { decide := true }) [ValidRun, Step.valid, missTrace]
  all_goals decide

/-- Another controller re-anchors the tag on a hello this app received, and the bridge's note of that ACK is
    lost. `own`: this app's own ACK of the report, with KEEP_ANCHOR, was sent too. -/
def foreignRep (own note : Bool) : Rep :=
  { n := 11, floodFirst := false, mf := false, obs := true, ackSent := own, keep := own,
    ackOk := own, foreign := true, floodObs := false, idle := true, note := note, due := 6 }

/-- Theorem 2g: the foreign-ACK residual, with and without an own KEEP_ANCHOR ACK. The step is outside
    `Step.valid`. With firmware 0.12.0 the app's grid stays good for the 3 slots of the previous grid (two
    slots later the tag still listens on it) and is dead after the third, while the app still claims it. -/
theorem foreign_ack_note_lost_counterexample (own : Bool) :
    ¬ (Step.report (foreignRep own false)).valid tag0 app0 ∧
    (run true (tag0, app0) [.report (foreignRep own false), .tick, .tick]).1.isActive g10 ∧
    (run true (tag0, app0) [.report (foreignRep own false), .tick, .tick, .tick]).2.claims = some g10 ∧
    ¬ (run true (tag0, app0) [.report (foreignRep own false), .tick, .tick, .tick]).1.isActive g10 := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · cases own <;> simp (config := { decide := true }) [Step.valid]
  all_goals revert own; decide

/-- The case without an own ACK, under the name the apps' code and tests cite. -/
theorem foreign_ack_without_own_ack_counterexample :
    ¬ (Step.report (foreignRep false false)).valid tag0 app0 ∧
    (run true (tag0, app0) [.report (foreignRep false false), .tick, .tick, .tick]).2.claims = some g10 ∧
    ¬ (run true (tag0, app0) [.report (foreignRep false false), .tick, .tick, .tick]).1.isActive g10 :=
  ⟨(foreign_ack_note_lost_counterexample false).1, (foreign_ack_note_lost_counterexample false).2.2⟩

/-- With the note the same step is valid, own ACK or not, and the app claims nothing until the next report. -/
theorem foreign_ack_note_seen (own : Bool) :
    (Step.report (foreignRep own true)).valid tag0 app0 ∧
    (run true (tag0, app0) [.report (foreignRep own true)]).2.claims = none := by
  refine ⟨?_, ?_⟩
  · cases own <;> simp (config := { decide := true }) [Step.valid]
  · revert own; decide

/-- Theorem 2h (firmware up to 0.11.x): a re-anchoring ACK dropped the previous grid at once, so the
    other controller's grid was dead in the same moment. 0.12.0 keeps it. -/
theorem ack_0_11_drops_grid_at_once :
    ¬ (tag0.reanchorOld 11).isActive g10 ∧ (tag0.move 11).isActive g10 := by decide

/-- Another controller's ACK of a report this app never received (two controllers, review F14). -/
def aheadRep (note : Bool) : Rep :=
  { n := 11, floodFirst := false, mf := false, obs := false, ackSent := false, keep := false,
    ackOk := false, foreign := true, floodObs := false, idle := true, note := note, due := 6 }

/-- Theorem 2i: with the note for it the step is valid at any time and the app claims nothing. Without
    the note the step is valid only once the announced report is due (the overdue rule), which is what
    `lt3_schedule_sound` assumes; before that the app would claim a grid that dies after 3 slots. -/
theorem foreign_ack_ahead_note :
    (Step.report (aheadRep true)).valid tag0 app0 ∧
    (run true (tag0, app0) [.report (aheadRep true), .tick, .tick, .tick]).2.claims = none ∧
    ¬ (Step.report (aheadRep false)).valid tag0 app0 ∧
    (run true (tag0, app0) [.report (aheadRep false), .tick, .tick, .tick]).2.claims = some g10 ∧
    ¬ (run true (tag0, app0) [.report (aheadRep false), .tick, .tick, .tick]).1.isActive g10 := by
  refine ⟨?_, ?_, ?_, ?_, ?_⟩
  · simp (config := { decide := true }) [Step.valid]
  · decide
  · simp (config := { decide := true }) [Step.valid]
  all_goals decide

/-! ### Late reports and confirmed commands

`lt3_schedule_sound` covers both: `Step.late`, and `Rep.confirm` on a report with an exact time. The two
counterexamples show what goes wrong when a late report restarts the claim clock or settles a grid. -/

/-- Not a rule of the protocol: the claim clock restarts on a late report although the anchor state does not
    take it. (Android up to 0.18.5 read the clock from the newest report, late or not.) -/
def App.onLateClock (app : App) (due : Nat) : App := { app with since := 0, due := due }

/-- The flood of report 11 is due in 3 slots and goes out on time. The app gets it from an offline queue two
    slots later. -/
def lateTrace : List Step :=
  [.tick, .tick, .tick, .tick,
   .report { n := 11, floodFirst := true, mf := false, obs := false, ackSent := false, keep := false,
             ackOk := false, foreign := false, floodObs := false, idle := true, note := false, due := 24 },
   .tick, .tick]

/-- Theorem 2v: with the claim clock restarted by the late report (`next_in` of 24 slots) the app claims grid 10
    one slot later, when the tag no longer listens on it. When the late report changes nothing, or hides the
    schedule, the app claims nothing. -/
theorem late_report_clock_counterexample :
    let s := run true (tag0, { app0 with due := 3 }) lateTrace
    ValidRun true (tag0, { app0 with due := 3 }) lateTrace ∧
    (run true (s.1, s.2.onLateClock 24) [.tick]).2.claims = some g10 ∧
    ¬ (run true (s.1, s.2.onLateClock 24) [.tick]).1.isActive g10 ∧
    ∀ hide, (run true s [.late hide, .tick]).2.claims = none := by
  refine ⟨?_, ?_, ?_, ?_⟩
  · simp (config := { decide := true }) [ValidRun, Step.valid, lateTrace]
  all_goals decide

/-- The app does not know the schedule (`known = false`), but still sends on grid 10. The tag takes the command
    there and floods its answer, report 11, which moves the anchor. -/
def appUnsure : App := { app0 with known := false }

def answerRep (exact : Bool) : Rep :=
  { n := 11, floodFirst := true, mf := false, obs := exact, ackSent := false, keep := false, ackOk := false,
    foreign := false, floodObs := false, idle := true, note := false, due := 6, confirm := some 10 }

/-- Theorem 2w: a late answer must not settle the grid. `onConfirmed` on it turns "schedule not known" into a
    claim of grid 10, which dies after 3 slots. On the answer with an exact time the report's own rule runs
    after the confirm step and gives grid 11. -/
theorem late_confirm_counterexample :
    let s := run true (tag0, appUnsure) [.report (answerRep false)]
    (run true (s.1, s.2.onConfirmed 10) [.tick, .tick, .tick]).2.claims = some g10 ∧
    ¬ (run true (s.1, s.2.onConfirmed 10) [.tick, .tick, .tick]).1.isActive g10 ∧
    (∀ hide, (run true s [.late hide]).2.claims = none) ∧
    (run true (tag0, appUnsure) [.report (answerRep true)]).2.claims = some ⟨11, 7⟩ := by decide

end LT3

end LibreTag
