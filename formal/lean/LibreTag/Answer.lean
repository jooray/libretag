/-
  LibreTag formal model: the tag's answer to a command (PROTOCOL.md 3, 3.5, 4.3)
  Tag firmware 0.12.0, Python bridge 0.9.0, Android bridge 0.8.0, apps 0.18.0 / 0.7.0.
  SPDX-License-Identifier: MIT
-/
import LibreTag.CmdOrder

namespace LibreTag

/-! ## 8. The tag's answer to a command: no second command, no lost retry

A bridge that sent a command for report `n` also holds the command's entry for report `n + 1`. If the tag
executed the command, `n + 1` is its answer and sending the entry again only makes the tag acknowledge
once more; if the command did not arrive, the entry for `n + 1` is the retry and must go.

8.1 models the tag's report timing and shows that no rule on the gap between `n` and `n + 1` can tell the
answer from a regular report. 8.2 proves the rule the bridges use instead (wait `answer_wait_s` for the
owner's deletion, after any known send of the group). 8.3 is the tag's own side: the order rule of
LibreTag/CmdOrder.lean inside `take_command`, and how long CMD_ACK stays in the reports. -/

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

/-- Why the owner's app deleted the entry for report n + 1. `confirmed`: a report showed the command's
    pair. `ended`: the owner replaced or cancelled the command, it expired, another device's newer command
    superseded it, or the report it was for has passed (apps 0.18.0 / 0.7.0 delete in all these cases;
    before, the model assumed a deletion only after CMD_ACK, which the code never guaranteed). -/
inductive Why where
  | confirmed
  | ended
  deriving DecidableEq, Repr

/-- What happened to the command in report n's window, and the owner's deletion of the entry for n + 1:
    when it reached the bridge, in ms after the bridge heard n + 1, and why it was made. -/
structure World where
  executed : Bool
  del : Option (Nat × Why)
  deriving Repr

/-- The one assumption: an app confirms a command only when the tag executed it. The app confirms on a
    report above `queuedAtN` that shows the command's pair (`CmdOrder.confirmed_shows_pair`), and the tag
    sets its pair only by executing a command (`CmdOrder.Tag.take`). What stays assumed is that two
    commands of one tag do not share the number and the 24-bit fingerprint. Nobody else can delete: each
    entry is signed with its mailbox key (PROTOCOL.md 4.2). -/
def World.valid (w : World) : Prop := ∀ d, w.del = some (d, .confirmed) → w.executed = true

/-- The answer wait (`_answer_wait`, `answerWait`, `groupSentBefore`; review F10). `refs`: the reports for
    which this bridge knows a transmission of the group's command, by anyone and in any form: its own
    untimed, timed or fallback send, or another bridge's "command sent" note. `x`: the report just heard.
    `old`: the entry was made before this bridge started. The entry waits `W` when a send for another
    report is known, and also when nothing is known but the entry predates the start (sends before a
    restart are forgotten). -/
def answerWait (W : Nat) (refs : List Nat) (x : Nat) (old : Bool) : Nat :=
  if refs.isEmpty then (if old then W else 0)
  else if refs.any (fun r => r != x) then W else 0

/-- The rule before F10: only this bridge's own untimed sends counted. -/
def answerWaitOld (W : Nat) (untimedRefs : List Nat) (x : Nat) : Nat :=
  if untimedRefs.any (fun r => r != x) then W else 0

/-- The bridge sends the entry after `wait` unless the deletion came by then. -/
def bridgeSends (wait : Nat) (w : World) : Bool :=
  match w.del with
  | some (d, _) => decide (wait < d)
  | none => true

/-- Theorem 8f (no lost retry): if the tag did not execute the command, the bridge withholds the entry
    for report n + 1 only when the owner ended the command (replace, cancel, expiry, superseded) and that
    deletion came within the wait. No timing, no setting of the tag and no other party can drop it. -/
theorem no_lost_retry (wait : Nat) (w : World) (hv : w.valid) (hne : w.executed = false)
    (hns : bridgeSends wait w = false) : ∃ d, w.del = some (d, .ended) ∧ d ≤ wait := by
  unfold bridgeSends at hns
  cases hd : w.del with
  | none => rw [hd] at hns; cases hns
  | some p =>
    obtain ⟨d, y⟩ := p
    rw [hd] at hns
    simp only [decide_eq_false_iff_not, Nat.not_lt] at hns
    cases y with
    | confirmed => have := hv d hd; rw [hne] at this; cases this
    | ended => exact ⟨d, rfl, hns⟩

/-- Theorem 8f' : so a command the owner still wants, and the tag did not run, always goes again. -/
theorem wanted_retry_is_sent (wait : Nat) (w : World) (hv : w.valid) (hne : w.executed = false)
    (hwant : ∀ d, w.del ≠ some (d, .ended)) : bridgeSends wait w = true := by
  cases h : bridgeSends wait w with
  | true => rfl
  | false =>
    obtain ⟨d, hd, _⟩ := no_lost_retry wait w hv hne h
    exact absurd hd (hwant d)

/-- Theorem 8g (no second command): when the deletion reached the bridge within the wait, the entry is
    not sent, whatever the reason for the deletion. -/
theorem no_second_command (wait d : Nat) (y : Why) (w : World) (hd : w.del = some (d, y)) (hW : d ≤ wait) :
    bridgeSends wait w = false := by
  simp [bridgeSends, hd]; omega

/-- Theorem 8h (the worst case is the old behaviour): without the app (offline, or slower than the wait)
    the entry goes; the tag (8.3) then sends no extra report. -/
theorem app_offline_sends (wait : Nat) (w : World) (hd : w.del = none) :
    bridgeSends wait w = true := by simp [bridgeSends, hd]

/-- Theorem 8m (F10, every send counts): a known transmission of the group for another report makes the
    entry wait, whether it was this bridge's untimed, timed or fallback send or another bridge's note. -/
theorem any_known_send_waits (W : Nat) (refs : List Nat) (x r : Nat) (old : Bool)
    (hr : r ∈ refs) (hne : r ≠ x) : answerWait W refs x old = W := by
  unfold answerWait
  have h1 : refs.isEmpty = false := by cases refs with
    | nil => cases hr
    | cons _ _ => rfl
  have h2 : refs.any (fun r => r != x) = true := List.any_eq_true.mpr ⟨r, hr, by simpa using hne⟩
  simp [h1, h2]

/-- Theorem 8n (F10 after a restart): a bridge that knows no send of the group, with an entry made before
    it started, waits too. -/
theorem restart_waits (W x : Nat) : answerWait W [] x true = W := rfl

/-- Theorem 8o: the report the command went for (a second copy of it, a retry) is not waited for. -/
theorem same_report_no_wait (W x : Nat) (old : Bool) : answerWait W [x] x old = 0 := by
  simp [answerWait]

/-- Theorem 8p (F10 closes the gap): after a timed send for report `r`, the app's deletion within `W`
    stops the entry for the next report `x`. Under the old rule the timed send did not count, the entry
    went out at once and the tag got the command a second time. -/
theorem timed_send_then_no_second_command (W d r x : Nat) (y : Why) (w : World) (hne : r ≠ x)
    (hd : w.del = some (d, y)) (h0 : 0 < d) (hW : d ≤ W) :
    bridgeSends (answerWait W [r] x false) w = false ∧ bridgeSends (answerWaitOld W [] x) w = true := by
  rw [any_known_send_waits W [r] x r false (List.mem_cons_self ..) hne]
  refine ⟨no_second_command W d y w hd hW, ?_⟩
  simp [bridgeSends, hd, answerWaitOld]; omega

/-- Theorem 8q (what is left, review M9): a bridge that knows of no send of the group (it missed the
    note, and the entry is newer than its start) does not wait. The second copy then reaches the tag,
    where 8.3 applies: a repeat, no second execution, and no extra report after an answer. -/
theorem unknown_send_no_wait (W x : Nat) : answerWait W [] x false = 0 := rfl

/-! ### 8.3 The tag's rule (firmware 0.12.0) -/

open CmdOrder in
/-- The tag's command state (main_tracker.cpp): the persisted pair (`core`), `pending_ack`,
    `cmd_ack_left`, whether the last report carried CMD_ACK, `answered` (a quick answer went out in this
    wake-up), `last_cmd_refused`, and two ghost counters: opcodes run by commands and by the console. -/
structure TagCmd where
  core : Tag
  pending : Bool
  left : Nat
  lastSentAck : Bool
  answered : Bool
  refused : Bool
  ran : Nat
  localRuns : Nat
  deriving Repr

/-- A command copy arriving at the tag: in window `k` (0 = the listen window of the last report), over
    Bluetooth or the mesh, with an opcode this build knows or not. -/
structure Arrival where
  c : CmdOrder.Cmd
  k : Nat
  ble : Bool
  known : Bool
  deriving Repr

open CmdOrder in
/-- `take_command` and `apply_command`; returns whether an answer report is started now. A stale command
    does nothing at all. A repeat is not run; it sets CMD_ACK again for three reports and sends no report
    when this wake-up already answered (0.10.6) or the last report already carried CMD_ACK (0.11.4). A new
    command is taken, its pair recorded, and answered; an unknown opcode is taken the same way with the
    refused bit and without running anything (0.12.0). -/
def take (t : TagCmd) (a : Arrival) : Bool × TagCmd :=
  match cmdOrder t.core.last t.core.fp a.c.seq a.c.fp with
  | .stale => (false, t)
  | .rep =>
    (!(t.answered || (!a.ble && a.k == 0 && t.lastSentAck)), { t with pending := true, left := 3 })
  | .new =>
    (true, { t with core := t.core.take a.c, pending := true, left := 3, refused := !a.known,
                    ran := t.ran + (if a.known then 1 else 0) })

/-- A report goes out. It carries CMD_ACK while `pending_ack`; the flag rides at most `cmd_ack_left`
    reports (R4). -/
def report (t : TagCmd) : Bool × TagCmd :=
  if t.pending then
    (true, { t with left := t.left - 1, pending := decide (0 < t.left - 1), lastSentAck := true })
  else
    (false, { t with lastSentAck := false })

/-- An ACK of the last report arrives (`take_ack`): a report with CMD_ACK was ACKed, the flag ends. -/
def ack (t : TagCmd) : TagCmd :=
  if t.lastSentAck then { t with pending := false, left := 0 } else t

/-- A local action (the console's `track`): the opcode runs, the pair and CMD_ACK are not touched. -/
def console (t : TagCmd) : TagCmd := { t with localRuns := t.localRuns + 1 }

/-- Theorem 8r (the bridge between the two models): the pair of `take` moves exactly as
    `CmdOrder.Tag.take` says, and no other step touches it. So every theorem of CmdOrder.lean
    (`execs_increasing`, `no_command_twice`, `never_older_after_newer`, `behind_never_runs`) is about this
    tag. -/
theorem take_core (t : TagCmd) (a : Arrival) : (take t a).2.core = t.core.take a.c := by
  unfold take
  cases h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp with
  | new => rfl
  | rep => exact (CmdOrder.take_not_new (by rw [h]; decide)).symm
  | stale => exact (CmdOrder.take_not_new (by rw [h]; decide)).symm

theorem other_steps_keep_pair (t : TagCmd) :
    (report t).2.core = t.core ∧ (ack t).core = t.core ∧ (console t).core = t.core := by
  refine ⟨?_, ?_, rfl⟩
  · unfold report; split <;> rfl
  · unfold ack; split <;> rfl

/-- Theorem 8s (a command runs iff it is new): the count of executed opcodes grows by one exactly for a
    new command with a known opcode, and never otherwise. -/
theorem runs_iff_new (t : TagCmd) (a : Arrival) :
    (take t a).2.ran = t.ran + 1 ↔
      (CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp = .new ∧ a.known = true) := by
  unfold take
  cases h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp with
  | new => cases a.known <;> simp
  | rep => simp
  | stale => simp

/-- Theorem 8t (stale: nothing at all): no execution, no CMD_ACK, no report, the pair unchanged. This
    replaces the old `new_command_answered`, which said that any other pair is executed and so proved the
    re-execution of a late copy (A, B, late A). -/
theorem stale_does_nothing (t : TagCmd) (a : Arrival)
    (h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp = .stale) : take t a = (false, t) := by
  unfold take; rw [h]

/-- Theorem 8k: a new command is taken once, answered, and CMD_ACK is set for three reports. -/
theorem new_command_answered (t : TagCmd) (a : Arrival)
    (h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp = .new) :
    (take t a).1 = true ∧ (take t a).2.core.last = a.c.seq ∧ (take t a).2.core.fp = a.c.fp ∧
    (take t a).2.pending = true ∧ (take t a).2.left = 3 ∧
    (take t a).2.ran = t.ran + (if a.known then 1 else 0) := by
  have h1 : (t.core.take a.c).last = a.c.seq := by unfold CmdOrder.Tag.take; rw [ite_eq_left h]
  have h2 : (t.core.take a.c).fp = a.c.fp := by unfold CmdOrder.Tag.take; rw [ite_eq_left h]
  unfold take; rw [h]
  exact ⟨rfl, h1, h2, rfl, rfl, rfl⟩

/-- Theorem 8u (0.12.0, an unknown opcode): the command is taken and acknowledged with the refused bit,
    nothing runs, and every further copy is a repeat. Before, it was never answered and went out at every
    report until its entries expired. -/
theorem unknown_opcode_taken (t : TagCmd) (a : Arrival)
    (h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp = .new) (hk : a.known = false) :
    (take t a).1 = true ∧ (take t a).2.refused = true ∧ (take t a).2.ran = t.ran ∧
    CmdOrder.cmdOrder (take t a).2.core.last (take t a).2.core.fp a.c.seq a.c.fp = .rep := by
  have hrep := CmdOrder.executed_then_repeat t.core a.c h
  rw [← take_core] at hrep
  refine ⟨?_, ?_, ?_, hrep⟩
  · unfold take; rw [h]
  · unfold take; rw [h]; simp [hk]
  · unfold take; rw [h]; simp [hk]

/-- Theorem 8j: the bridge's entry for report n + 1 reaching a tag whose report n + 1 already carried
    CMD_ACK (Lost or Track, answered after the GPS search) makes no extra report, does not run the
    command again, and keeps CMD_ACK pending for the next reports, so the confirmation is not lost. -/
theorem repeat_after_ack_no_report (t : TagCmd) (a : Arrival)
    (h : CmdOrder.cmdOrder t.core.last t.core.fp a.c.seq a.c.fp = .rep)
    (hack : t.lastSentAck = true) (hk : a.k = 0) (hb : a.ble = false) :
    (take t a).1 = false ∧ (take t a).2.ran = t.ran ∧ (take t a).2.core = t.core ∧
    (take t a).2.pending = true := by
  unfold take; rw [h]
  simp [hack, hk, hb]

/-- Theorem 8v (R4, CMD_ACK rides at most three reports): after a command, the next three reports carry
    CMD_ACK and the fourth does not, when no ACK and no further copy comes. -/
theorem cmd_ack_three_reports (t : TagCmd) (hp : t.pending = true) (hl : t.left = 3) :
    (report t).1 = true ∧ (report (report t).2).1 = true ∧ (report (report (report t).2).2).1 = true ∧
    (report (report (report (report t).2).2).2).1 = false := by
  simp [report, hp, hl]

/-- Theorem 8w (an ACK ends it): once a report with CMD_ACK was ACKed, the next report carries no
    CMD_ACK. -/
theorem ack_clears_cmd_ack (t : TagCmd) (hp : t.pending = true) :
    (report (ack (report t).2)).1 = false := by
  simp [report, ack, hp]

/-- Theorem 8x (the console leaves the pair alone, 0.12.0): after a local `track`, the last mesh command
    is still a repeat and CMD_ACK is as it was. Firmware up to 0.11.x cleared the pair to number 0 there,
    and with number 0 every old entry is new again (`CmdOrder.first_command_new`). -/
theorem console_keeps_pair (t : TagCmd) (c : CmdOrder.Cmd)
    (h : CmdOrder.cmdOrder t.core.last t.core.fp c.seq c.fp = .rep) :
    CmdOrder.cmdOrder (console t).core.last (console t).core.fp c.seq c.fp = .rep ∧
    (console t).pending = t.pending ∧ (console t).left = t.left ∧
    CmdOrder.cmdOrder 0 t.core.fp c.seq c.fp = .new :=
  ⟨h, rfl, rfl, CmdOrder.first_command_new _ _ _ (CmdOrder.order_rep_elim h).1⟩

/-- Theorem 8l (counterexample to 0.10.6 alone): without the 0.11.4 clause the same repeat made a new
    report, the one seen in the field (n = 196 on 2026-12-12, n = 491 on 2026-12-15). -/
def take0106 (lastPair : Nat × Nat) (answered : Bool) (c : Nat × Nat) : Bool :=
  if c = lastPair then !answered else true

theorem old_rule_extra_report : take0106 (7, 9) false (7, 9) = true := by decide

end Answer

end LibreTag
