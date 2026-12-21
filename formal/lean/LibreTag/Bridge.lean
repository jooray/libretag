/-
  LibreTag formal model: bridge command lifecycle, done claims and the command claim round
  (PROTOCOL.md 4, 4.1, 4.3; Python bridge 0.9.0, Android bridge 0.8.0, ZephCore patches up to 0092)
  SPDX-License-Identifier: MIT

  These are statements about single decision functions. Which bridge transmits when several of them run
  against each other over lossy relays is checked by TLC (formal/tla/CommandDelivery.tla).
-/

namespace LibreTag

/-! ## 3. Bridge command lifecycle (P1.1, P1.2, P1.3, P1.4) -/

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
  sendRefs : List Nat                 -- groups whose command this bridge transmitted
  doneGroups : List Nat
  untimedGroupYs : List (Nat × Nat)   -- (group, y) pairs of untimed entries
  timedGroupVias : List (Nat × Nat)   -- (group, via_x) pairs of timed entries
  deriving DecidableEq, Repr

/-- Closing a group: it is done and its timed entries go. -/
def BridgeCore.close (b : BridgeCore) (g : Nat) : BridgeCore :=
  { b with
    doneGroups := g :: b.doneGroups
    mailbox := b.mailbox.filter (fun e => !(e.isTimed && e.group == g)) }

/-- P1.1: a live report `x` closes group `g` only if this bridge sent `g` (`_answer_seen`: `send_refs`). -/
def bridgeOnLiveReport (b : BridgeCore) (g x : Nat) : BridgeCore :=
  if g ∈ b.sendRefs && (g, x) ∈ b.untimedGroupYs && !(g ∈ b.doneGroups) then b.close g else b

/-- Theorem 3a (P1.1, no premature close): when no command of group `g` was transmitted from here,
    hearing any live report never closes `g` and leaves the mailbox untouched. -/
theorem routine_report_never_closes_unsent_group (b : BridgeCore) (g x : Nat)
    (hunsent : g ∉ b.sendRefs) :
    bridgeOnLiveReport b g x = b := by
  unfold bridgeOnLiveReport
  have hfalse : decide (g ∈ b.sendRefs) = false := decide_eq_false hunsent
  simp [hfalse]

/-- P1.2 and F9: a transmit attempt records `onAir` and `sendRefs` only when the radio took the frame. -/
def bridgeTryTx (b : BridgeCore) (e : BridgeEntry) (radioOk : Bool) : (Bool × BridgeCore) :=
  if e.payloadId ∈ b.onAir then
    (false, b)
  else if radioOk then
    (true, { b with
      onAir := e.payloadId :: b.onAir
      sendRefs := e.group :: b.sendRefs })
  else
    (false, b)

/-- Theorem 3b (P1.2, F9: a refused send leaves no trace): when the radio refuses the frame the state is
    unchanged, so nothing counts as sent or answered, and the retry transmits. -/
theorem failed_tx_preserves_retry (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    (bridgeTryTx b e false).2 = b ∧ (bridgeTryTx (bridgeTryTx b e false).2 e true).1 = true := by
  simp [bridgeTryTx, hfresh]

def absDiff (a b : Nat) : Nat := if a ≥ b then a - b else b - a

/-- P1.3 with F11 (`_on_done_claim`, `onDoneClaim`): another bridge says the tag answered group `g` with
    report `doneX`. Accepted only from a known bridge, at most 30 s old, when `doneX` is not an anchor
    `via` of the group but a `y` of one of its untimed entries, and this bridge has its own evidence of
    `doneX` (`seenAt`: heard on its radio or seen on a relay) that is not older than the group's command
    (`minCreated`, 15 s of slack). The bridge need not have sent `g` itself (F11): the claimant did. -/
def bridgeOnDoneClaim (b : BridgeCore) (senderKnown : Bool) (now createdAt g doneX : Nat)
    (seenAt : Option Nat) (minCreated : Nat) : BridgeCore :=
  if senderKnown
     && decide (absDiff now createdAt ≤ 30)
     && !(decide (g ∈ b.doneGroups))
     && !(decide ((g, doneX) ∈ b.timedGroupVias))
     && decide ((g, doneX) ∈ b.untimedGroupYs)
     && (match seenAt with
         | some s => decide (s ≤ now + 5) && decide (minCreated ≤ s + 15)
         | none => false) then
    b.close g
  else
    b

/-- Theorem 3c (P1.3a): a claim from an unknown sender is rejected. -/
theorem done_claim_unknown_sender_rejected (b : BridgeCore) (now createdAt g doneX : Nat)
    (seenAt : Option Nat) (mc : Nat) :
    bridgeOnDoneClaim b false now createdAt g doneX seenAt mc = b := by
  simp [bridgeOnDoneClaim]

/-- Theorem 3d (P1.3b): a claim that names an anchor `via` as the answer is rejected. -/
theorem done_claim_anchor_via_rejected (b : BridgeCore) (known : Bool)
    (now createdAt g doneX : Nat) (seenAt : Option Nat) (mc : Nat) (hvia : (g, doneX) ∈ b.timedGroupVias) :
    bridgeOnDoneClaim b known now createdAt g doneX seenAt mc = b := by
  unfold bridgeOnDoneClaim
  have ht : decide ((g, doneX) ∈ b.timedGroupVias) = true := decide_eq_true hvia
  simp [ht]

/-- Theorem 3e (P1.3c, the rule that stops a forged claim): without own evidence of the report the claim
    is rejected, whoever sent it. -/
theorem done_claim_without_evidence_rejected (b : BridgeCore) (known : Bool)
    (now createdAt g doneX mc : Nat) :
    bridgeOnDoneClaim b known now createdAt g doneX none mc = b := by
  simp [bridgeOnDoneClaim]

/-- Theorem 3f (P1.3d): a report that is not a `y` of an untimed entry of the group closes nothing. -/
theorem done_claim_foreign_report_rejected (b : BridgeCore) (known : Bool)
    (now createdAt g doneX : Nat) (seenAt : Option Nat) (mc : Nat) (hny : (g, doneX) ∉ b.untimedGroupYs) :
    bridgeOnDoneClaim b known now createdAt g doneX seenAt mc = b := by
  unfold bridgeOnDoneClaim
  have hf : decide ((g, doneX) ∈ b.untimedGroupYs) = false := decide_eq_false hny
  simp [hf]

/-- Theorem 3g (P1.3e): a claim older than 30 s is rejected. -/
theorem done_claim_stale_rejected (b : BridgeCore) (known : Bool)
    (now createdAt g doneX : Nat) (seenAt : Option Nat) (mc : Nat) (hold : 30 < absDiff now createdAt) :
    bridgeOnDoneClaim b known now createdAt g doneX seenAt mc = b := by
  unfold bridgeOnDoneClaim
  have hf : decide (absDiff now createdAt ≤ 30) = false := decide_eq_false (by omega)
  simp [hf]

/-- Theorem 3h (F11): a bridge that never sent the group closes it on a good claim. Whether `g` is in
    `sendRefs` plays no part. Before the fix such a bridge kept its timed entries and sent them at their
    slots although the tag had answered (review B23). -/
theorem done_claim_needs_no_own_send (b : BridgeCore) (now createdAt g doneX s mc : Nat)
    (hfresh : absDiff now createdAt ≤ 30) (hopen : g ∉ b.doneGroups)
    (hvia : (g, doneX) ∉ b.timedGroupVias) (hy : (g, doneX) ∈ b.untimedGroupYs)
    (hs : s ≤ now + 5) (hmc : mc ≤ s + 15) :
    bridgeOnDoneClaim b true now createdAt g doneX (some s) mc = b.close g ∧
    g ∈ (bridgeOnDoneClaim b true now createdAt g doneX (some s) mc).doneGroups ∧
    ∀ e ∈ (bridgeOnDoneClaim b true now createdAt g doneX (some s) mc).mailbox,
      ¬ (e.isTimed = true ∧ e.group = g) := by
  have h : bridgeOnDoneClaim b true now createdAt g doneX (some s) mc = b.close g := by
    unfold bridgeOnDoneClaim
    simp [hfresh, hopen, hvia, hy, hs, hmc]
  rw [h]
  refine ⟨rfl, by simp [BridgeCore.close], ?_⟩
  intro e he
  simp only [BridgeCore.close, List.mem_filter, Bool.not_eq_true', Bool.and_eq_false_iff] at he
  rintro ⟨ht, hg⟩
  rcases he.2 with h1 | h1
  · rw [ht] at h1; cases h1
  · simp [hg] at h1

/-- P1.4: overhearing a command on air records `onAir` only for flooded packets. -/
def bridgeOverhearCmd (b : BridgeCore) (payloadId : Nat) (isDirect : Bool) : BridgeCore :=
  if isDirect then b else { b with onAir := payloadId :: b.onAir }

/-- Theorem 3i (P1.4): a zero-hop DIRECT packet overheard never cancels this bridge's transmission. -/
theorem direct_overhear_never_cancels_tx (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    (bridgeTryTx (bridgeOverhearCmd b e.payloadId true) e true).1 = true := by
  simp [bridgeOverhearCmd, bridgeTryTx, hfresh]

/-! ## 3.1 The command claim round with takeover (PROTOCOL.md 4.1, review F8, F12)

`cmdRoundStep` mirrors `lt_bridge_cmd_round_step` (lt_bridge_core.c) and `market.cmd_round_step`: one
decision per stage. All three bridges call it. Ages count from the hearing of the report, in ms. -/

namespace Round

def CLAIM_WAIT_MS : Nat := 1500
def TAKEOVER_MS : Nat := 4000
def LATE_MAX_MS : Nat := 40000
def ANSWER_WAIT_MS : Nat := 8000
/-- The tag's listen window after a report (`listen`, 60 s). -/
def LISTEN_MS : Nat := 60000

inductive Stage where
  | round
  | takeover
  deriving DecidableEq, Repr

inductive Step where
  | send      -- send now
  | takeover  -- the runner-up: wait for the winner's "command sent" note
  | lost      -- third place or below: never sends for this copy
  | noted     -- the winner's note came: the report counts as answered
  | gone      -- the entry was deleted or expired meanwhile
  | late      -- the report is too old
  | wait      -- the winner may be in its answer wait: ask again later
  deriving DecidableEq, Repr

/-- `place`: this bridge's place among the counted claims (0 won). `noted`: a counting "command sent"
    note names the entry. `pending`: the entry is still there (not deleted, not expired).
    `answerWaitMs`: `ANSWER_WAIT_MS` when a send of the entry's group for another report is known here. -/
def cmdRoundStep (stage : Stage) (place : Nat) (noted pending : Bool) (ageMs answerWaitMs : Nat) : Step :=
  match stage with
  | .round => if place = 0 then .send else if place = 1 then .takeover else .lost
  | .takeover =>
    if noted then .noted
    else if !pending then .gone
    else if 0 < answerWaitMs ∧ ageMs < answerWaitMs + TAKEOVER_MS then .wait
    else if ageMs ≤ LATE_MAX_MS then .send
    else .late

/-- Theorem 3j: after the claim wait only the winner sends; the runner-up waits; nobody else ever sends
    for this copy of the report. -/
theorem round_only_winner_sends (place : Nat) (noted pending : Bool) (age aw : Nat) :
    (cmdRoundStep .round place noted pending age aw = .send ↔ place = 0) ∧
    (cmdRoundStep .round place noted pending age aw = .takeover ↔ place = 1) ∧
    (2 ≤ place → cmdRoundStep .round place noted pending age aw = .lost) := by
  unfold cmdRoundStep
  refine ⟨?_, ?_, ?_⟩
  · by_cases h0 : place = 0
    · simp [h0]
    · by_cases h1 : place = 1 <;> simp [h0, h1]
  · by_cases h0 : place = 0
    · simp [h0]
    · by_cases h1 : place = 1 <;> simp [h0, h1]
  · intro h
    have h0 : place ≠ 0 := by omega
    have h1 : place ≠ 1 := by omega
    simp [h0, h1]

/-- Theorem 3k (takeover): the runner-up sends only when no note came, the entry is still there, the
    report is at most 40 s old, and, when the winner may be in its answer wait, that wait and the 4 s for
    the winner's note are over. -/
theorem takeover_send_needs (place : Nat) (noted pending : Bool) (age aw : Nat)
    (h : cmdRoundStep .takeover place noted pending age aw = .send) :
    noted = false ∧ pending = true ∧ age ≤ LATE_MAX_MS ∧ (0 < aw → aw + TAKEOVER_MS ≤ age) := by
  unfold cmdRoundStep at h
  simp only at h
  cases noted
  · cases pending
    · simp at h
    · simp only [Bool.false_eq_true, ↓reduceIte, Bool.not_true] at h
      by_cases hw : 0 < aw ∧ age < aw + TAKEOVER_MS
      · rw [ite_eq_left hw] at h; cases h
      · rw [ite_eq_right hw] at h
        by_cases hl : age ≤ LATE_MAX_MS
        · exact ⟨rfl, rfl, hl, fun h0 => by omega⟩
        · rw [ite_eq_right hl] at h; cases h
  · simp at h

/-- Theorem 3l: a deleted or expired entry is never sent by a takeover, and neither is a noted one. -/
theorem takeover_never_sends_deleted_or_noted (place : Nat) (noted pending : Bool) (age aw : Nat)
    (h : noted = true ∨ pending = false) :
    cmdRoundStep .takeover place noted pending age aw ≠ .send := by
  intro hs
  obtain ⟨h1, h2, _, _⟩ := takeover_send_needs place noted pending age aw hs
  rcases h with h | h
  · rw [h1] at h; cases h
  · rw [h2] at h; cases h

/-- When the winner sends, counted from its own hearing of the report: after its round, and not before
    its answer wait is over (`_deliver`: sleep until `heard_at + answer_wait_s`). -/
def winnerSendAge (roundEnd aw : Nat) : Nat := max roundEnd aw

/-- The runner-up (`_cmd_takeover`): it asks `TAKEOVER_MS` after its round, at age `age1`. On `wait` it
    asks once more at `aw + TAKEOVER_MS`, now without the answer wait. Returns the decision and the age
    at which it was made; `noted2`, `pending2` are what it sees at the second ask. -/
def takeoverDecide (noted1 pending1 noted2 pending2 : Bool) (age1 aw : Nat) : Step × Nat :=
  if cmdRoundStep .takeover 1 noted1 pending1 age1 aw = .wait then
    (cmdRoundStep .takeover 1 noted2 pending2 (aw + TAKEOVER_MS) 0, aw + TAKEOVER_MS)
  else
    (cmdRoundStep .takeover 1 noted1 pending1 age1 aw, age1)

/-- Theorem 3m (when a takeover sends): never later than 40 s after the report, never before the first
    ask, and never inside the winner's answer wait plus the 4 s for its note. -/
theorem takeover_send_age (n1 p1 n2 p2 : Bool) (age1 aw a : Nat)
    (h : takeoverDecide n1 p1 n2 p2 age1 aw = (.send, a)) :
    a ≤ LATE_MAX_MS ∧ age1 ≤ a ∧ (0 < aw → aw + TAKEOVER_MS ≤ a) := by
  unfold takeoverDecide at h
  by_cases hw : cmdRoundStep .takeover 1 n1 p1 age1 aw = .wait
  · rw [ite_eq_left hw] at h
    simp only [Prod.mk.injEq] at h
    obtain ⟨hs, ha⟩ := h
    obtain ⟨_, _, hl, _⟩ := takeover_send_needs 1 n2 p2 _ 0 hs
    -- the first ask said `wait`: the answer wait is known and the first ask was inside it
    have hwait : 0 < aw ∧ age1 < aw + TAKEOVER_MS := by
      unfold cmdRoundStep at hw
      simp only at hw
      cases n1
      · cases p1
        · simp at hw
        · simp only [Bool.false_eq_true, ↓reduceIte, Bool.not_true] at hw
          by_cases hc : 0 < aw ∧ age1 < aw + TAKEOVER_MS
          · exact hc
          · rw [ite_eq_right hc] at hw; split at hw <;> cases hw
      · simp at hw
    exact ⟨by omega, by omega, fun _ => by omega⟩
  · rw [ite_eq_right hw] at h
    simp only [Prod.mk.injEq] at h
    obtain ⟨hs, ha⟩ := h
    obtain ⟨_, _, hl, hq⟩ := takeover_send_needs 1 n1 p1 age1 aw hs
    exact ⟨by omega, by omega, fun h0 => by have := hq h0; omega⟩

/-- Theorem 3n (the winner gets its 4 s): when the winner's round ended at least `TAKEOVER_MS` before the
    runner-up's first ask (their rounds end together, the runner-up then waits `TAKEOVER_MS`) and both
    know the same answer wait, a takeover comes at least `TAKEOVER_MS` after the moment the winner sends.
    So the winner's "command sent" note has that long to arrive, with or without the answer wait. -/
theorem takeover_after_winner (n1 p1 n2 p2 : Bool) (age1 aw a roundEnd : Nat)
    (hr : roundEnd + TAKEOVER_MS ≤ age1)
    (h : takeoverDecide n1 p1 n2 p2 age1 aw = (.send, a)) :
    winnerSendAge roundEnd aw + TAKEOVER_MS ≤ a := by
  obtain ⟨_, h1, h2⟩ := takeover_send_age n1 p1 n2 p2 age1 aw a h
  unfold winnerSendAge
  by_cases h0 : 0 < aw
  · have := h2 h0; omega
  · omega

/-- Theorem 3o (the sends fit the tag's listen window; replaces the old `wait_fits_window`, which only
    restated its hypothesis). The tag listens `LISTEN_MS` after its report. Let the bridge hear the report
    `H` ms after the tag sent it and the command need `A` ms to the tag. With the answer wait at most
    `ANSWER_WAIT_MS` and the winner's round over within `LATE_MAX_MS`, every send the round can make, the
    winner's and a takeover's, reaches the tag inside the window when `H + A ≤ 20 s`. The takeover half
    needs no assumption on the round: `cmdRoundStep` itself refuses a report older than 40 s. -/
theorem wait_fits_window (H A roundEnd aw : Nat) (haw : aw ≤ ANSWER_WAIT_MS) (hr : roundEnd ≤ LATE_MAX_MS)
    (hHA : H + A ≤ LISTEN_MS - LATE_MAX_MS) :
    H + winnerSendAge roundEnd aw + A ≤ LISTEN_MS ∧
    ∀ (n1 p1 n2 p2 : Bool) (age1 a : Nat),
      takeoverDecide n1 p1 n2 p2 age1 aw = (.send, a) → H + a + A ≤ LISTEN_MS := by
  unfold winnerSendAge ANSWER_WAIT_MS LATE_MAX_MS LISTEN_MS at *
  refine ⟨by omega, ?_⟩
  intro n1 p1 n2 p2 age1 a h
  have := (takeover_send_age n1 p1 n2 p2 age1 aw a h).1
  unfold LATE_MAX_MS at this
  omega

/-- The cost and the edge, in numbers. A winner whose round ended after 1.5 s sends at 8 s when it knows a
    send of the group. Its runner-up asks at 5.5 s, is told to wait, and takes over at 12 s. A report that
    is 40.001 s old gets no takeover. -/
theorem round_examples :
    winnerSendAge 1500 8000 = 8000 ∧
    takeoverDecide false true false true 5500 8000 = (.send, 12000) ∧
    takeoverDecide false true true true 5500 8000 = (.noted, 12000) ∧
    takeoverDecide false true false false 5500 8000 = (.gone, 12000) ∧
    takeoverDecide false true false true 5500 0 = (.send, 5500) ∧
    takeoverDecide false true false true 40001 0 = (.late, 40001) := by decide

end Round

end LibreTag
