/-
  LibreTag formal model: bridge command lifecycle, done claims and the command claim round
  (PROTOCOL.md 4, 4.1, 4.3)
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
    (`minCreated`, 15 s of slack). The ZephCore node takes only its own radio as evidence, so it closes fewer
    groups; at worst it sends a timed entry the tag no longer needs. The bridge need not have sent `g` itself (F11): the claimant did. -/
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

/-! ## 3.1 The command claim round with takeover (PROTOCOL.md 4.1, 4.3, review F8, F12)

`cmdRoundStep` mirrors `market.cmd_round_step` and `lt_bridge_cmd_round_step` (lt_bridge_core.c): one decision
per stage. Ages count from the hearing of the report, in ms.

Two kinds of "command sent" note. One from a trusted key (a configured peer, or a key the entry names in
`p`) settles the entry: `noted`. One from a key that is only announced is a hint: anyone can announce a key,
so it delays this bridge's send by `hintWait` and does not end it: 8 s for the winner, 4 s more for the
runner-up, which must see the winner's send. When the note was true, the tag's answer or the owner's deletion
comes in that time and the entry is no longer pending. Only this bridge's own radio confirms the answer: a
report from a relay (kind 4243) does not, because the author of a false note could make one too. -/

namespace Round

def CLAIM_WAIT_MS : Nat := 1500
def TAKEOVER_MS : Nat := 4000
def LATE_MAX_MS : Nat := 40000
def ANSWER_WAIT_MS : Nat := 8000
def HINT_WAIT_MS : Nat := 8000
/-- `lt_hint_wait_ms`: how old a hint must be before the bridge at `place` sends. -/
def hintWait (place : Nat) : Nat := if place = 0 then HINT_WAIT_MS else HINT_WAIT_MS + TAKEOVER_MS
/-- The tag's listen window after a report with the default `listen` of 60 s. -/
def LISTEN_MS : Nat := 60000

inductive Stage where
  | round
  | takeover
  deriving DecidableEq, Repr

inductive Step where
  | send      -- send now
  | takeover  -- the runner-up: wait for the winner's "command sent" note
  | lost      -- never sends for this copy
  | noted     -- a trusted note came: the report counts as answered
  | gone      -- the entry was deleted or expired, or the tag answered
  | late      -- the report is too old
  | wait      -- the winner may be in its answer wait, or a hint is young: ask again later
  deriving DecidableEq, Repr

/-- `place`: this bridge's place among the counted claims (0 won). `noted`: a trusted "command sent" note names
    the entry. `pending`: the entry is still there and, after a hint, this bridge's radio heard no answer of the tag. `answerWaitMs`:
    `ANSWER_WAIT_MS` when a send of the entry's group for another report is known here, else 0. `hintAge`: the
    age of the first note of a key that is only announced, if one came since the report was heard. `lateEntry`:
    the entry came after its report; the tag may stop listening early, so nothing is sent with a delay. -/
def cmdRoundStep (stage : Stage) (place : Nat) (noted pending : Bool) (ageMs answerWaitMs : Nat)
    (hintAge : Option Nat) (lateEntry : Bool) : Step :=
  if noted then .noted
  else match stage with
  | .round =>
    if place = 0 then (if hintAge.isSome && !lateEntry then .wait else .send)
    else if place = 1 then .takeover else .lost
  | .takeover =>
    if !pending then .gone
    else if hintAge.isSome && lateEntry then .lost
    else if 0 < answerWaitMs ∧ ageMs < answerWaitMs + TAKEOVER_MS then .wait
    else if hintAge.any (fun h => decide (h < hintWait place)) then .wait
    else if ageMs ≤ LATE_MAX_MS then .send
    else .late

/-- Theorem 3j: right after the claim wait only the winner sends, and only without a trusted note. The
    runner-up waits; third place and below never send for this copy of the report. -/
theorem round_only_winner_sends (place : Nat) (noted pending : Bool) (age aw : Nat) (hint : Option Nat)
    (late : Bool) :
    (cmdRoundStep .round place noted pending age aw hint late = .send →
      place = 0 ∧ noted = false ∧ (hint = none ∨ late = true)) ∧
    (cmdRoundStep .round place noted pending age aw hint late = .takeover ↔ place = 1 ∧ noted = false) ∧
    (2 ≤ place → noted = false → cmdRoundStep .round place noted pending age aw hint late = .lost) := by
  unfold cmdRoundStep
  cases noted <;> cases late <;> cases hint <;>
    (by_cases h0 : place = 0 <;> by_cases h1 : place = 1 <;> simp [h0, h1]) <;> omega

/-- Theorem 3k (takeover): a delayed send needs: no trusted note, the entry still there, the report at most
    40 s old, the winner's answer wait and the 4 s for its note over, a hint at least `hintWait` old
    and then no late entry. -/
theorem takeover_send_needs (place : Nat) (noted pending : Bool) (age aw : Nat) (hint : Option Nat) (late : Bool)
    (h : cmdRoundStep .takeover place noted pending age aw hint late = .send) :
    noted = false ∧ pending = true ∧ age ≤ LATE_MAX_MS ∧ (0 < aw → aw + TAKEOVER_MS ≤ age) ∧
    (∀ t, hint = some t → hintWait place ≤ t ∧ late = false) := by
  unfold cmdRoundStep at h
  cases noted
  · cases pending
    · simp at h
    · simp only [Bool.false_eq_true, ↓reduceIte, Bool.not_true] at h
      split at h
      · cases h
      · rename_i h1
        split at h
        · cases h
        · rename_i h2
          split at h
          · cases h
          · rename_i h3
            split at h
            · rename_i h4
              refine ⟨rfl, rfl, h4, fun h0 => by omega, fun t ht => ?_⟩
              subst ht
              simp only [Option.any_some, decide_eq_true_eq, Option.isSome_some, Bool.true_and,
                Bool.not_eq_true] at h3 h1
              exact ⟨by omega, h1⟩
            · cases h
  · simp at h

/-- Theorem 3l: a deleted, expired or answered entry is never sent after a wait, and neither is one with a
    trusted note. -/
theorem takeover_never_sends_deleted_or_noted (place : Nat) (noted pending : Bool) (age aw : Nat)
    (hint : Option Nat) (late : Bool) (h : noted = true ∨ pending = false) :
    cmdRoundStep .takeover place noted pending age aw hint late ≠ .send := by
  intro hs
  obtain ⟨h1, h2, _⟩ := takeover_send_needs place noted pending age aw hint late hs
  rcases h with h | h
  · rw [h1] at h; cases h
  · rw [h2] at h; cases h

/-- What a bridge knows at some age of the report. `hintAt`: when the first hint came. -/
structure Sees where
  noted : Bool
  pending : Bool
  hintAt : Option Nat
  deriving DecidableEq, Repr

/-- `cmdRoundStep` in stage `takeover` with what the bridge sees at age `age`. -/
def stepAt (place : Nat) (late : Bool) (see : Nat → Sees) (age aw : Nat) : Step :=
  cmdRoundStep .takeover place (see age).noted (see age).pending age aw ((see age).hintAt.map (age - ·)) late

/-- When to ask again: the answer wait plus the takeover time `T`, and `W` after the hint, are both over. -/
def nextAsk (T W aw age : Nat) (hintAt : Option Nat) : Nat :=
  max (if 0 < aw then aw + T else age) (match hintAt with | some t => t + W | none => age)

theorem nextAsk_ge (T W aw age t : Nat) (hint : Option Nat) :
    (0 < aw → aw + T ≤ nextAsk T W aw age hint) ∧ (hint = some t → t + W ≤ nextAsk T W aw age hint) := by
  unfold nextAsk
  refine ⟨fun h => ?_, fun h => ?_⟩
  · simp only [h, ↓reduceIte]; omega
  · subst h; simp only; omega

theorem nextAsk_le (T W aw age t : Nat) :
    nextAsk T W aw age (if t ≤ age then some t else none) ≤ max age (max (aw + T) (t + W)) := by
  unfold nextAsk
  by_cases h1 : 0 < aw <;> by_cases h2 : t ≤ age <;> simp only [h1, h2, ↓reduceIte] <;> omega

theorem nextAsk_hint (T W age t : Nat) (h2 : t ≤ age) (h3 : age < t + W) :
    nextAsk T W 0 age (if t ≤ age then some t else none) = t + W := by
  unfold nextAsk
  simp only [h2, ↓reduceIte, Nat.lt_irrefl]; omega

/-- The delayed decision (`_cmd_takeover`): ask at age `age`; on `wait` ask again when the answer wait with the
    takeover time, and the wait of the hint, are over. Returns the decision and the age at which it was made.
    `fuel` bounds the number of asks; three are enough (`hint_only_delays`). -/
def decideFrom (place : Nat) (late : Bool) (see : Nat → Sees) : Nat → Nat → Nat → Step × Nat
  | 0, age, _ => (.wait, age)
  | fuel + 1, age, aw =>
    if stepAt place late see age aw = .wait then
      decideFrom place late see fuel (nextAsk TAKEOVER_MS (hintWait place) aw age (see age).hintAt) 0
    else (stepAt place late see age aw, age)

/-- `wait` means that one of the two waits is still running, so the next ask is later. -/
theorem wait_means (place : Nat) (late : Bool) (see : Nat → Sees) (age aw : Nat)
    (h : stepAt place late see age aw = .wait) :
    (0 < aw ∧ age < aw + TAKEOVER_MS) ∨ ∃ t, (see age).hintAt = some t ∧ age < t + hintWait place := by
  unfold stepAt cmdRoundStep at h
  simp only at h
  split at h
  · cases h
  · split at h
    · cases h
    · split at h
      · cases h
      · split at h
        · rename_i h3; exact Or.inl h3
        · split at h
          · rename_i h4
            cases ht : (see age).hintAt with
            | none => simp [ht] at h4
            | some t =>
              simp only [ht, Option.map_some, Option.any_some, decide_eq_true_eq] at h4
              exact Or.inr ⟨t, rfl, by omega⟩
          · split at h <;> cases h

/-- Theorem 3m (when a delayed send happens): never later than 40 s after the report, never before the first
    ask, never inside the winner's answer wait plus the 4 s for its note, and never within `hintWait` of a hint. At
    that moment there is no trusted note and the entry is pending. -/
theorem delayed_send_age (place : Nat) (late : Bool) (see : Nat → Sees) (fuel age aw a : Nat)
    (h : decideFrom place late see fuel age aw = (.send, a)) :
    a ≤ LATE_MAX_MS ∧ age ≤ a ∧ (0 < aw → aw + TAKEOVER_MS ≤ a) ∧
    (∀ t, (see a).hintAt = some t → t ≤ a → t + hintWait place ≤ a) ∧
    (see a).noted = false ∧ (see a).pending = true := by
  induction fuel generalizing age aw with
  | zero => simp [decideFrom] at h
  | succ f ih =>
    unfold decideFrom at h
    split at h
    · rename_i hw
      obtain ⟨h1, h2, _, h4⟩ := ih _ _ h
      refine ⟨h1, ?_, ?_, h4⟩
      · rcases wait_means place late see age aw hw with ⟨h0, hlt⟩ | ⟨t, ht, hlt⟩
        · have := (nextAsk_ge TAKEOVER_MS (hintWait place) aw age 0 (see age).hintAt).1 h0; omega
        · have := (nextAsk_ge TAKEOVER_MS (hintWait place) aw age t (see age).hintAt).2 ht; omega
      · intro h0
        have := (nextAsk_ge TAKEOVER_MS (hintWait place) aw age 0 (see age).hintAt).1 h0; omega
    · simp only [Prod.mk.injEq] at h
      obtain ⟨hs, ha⟩ := h
      subst ha
      obtain ⟨n1, n2, n3, n4, n5⟩ := takeover_send_needs _ _ _ _ _ _ _ hs
      refine ⟨n3, Nat.le_refl _, n4, fun t ht hta => ?_, n1, n2⟩
      have := (n5 (age - t) (by simp [ht])).1
      omega

/-- The runner-up asks for the first time `TAKEOVER_MS` after its round, at `age1`. -/
def takeoverDecide (see : Nat → Sees) (late : Bool) (age1 aw : Nat) : Step × Nat :=
  decideFrom 1 late see 3 age1 aw

/-- The winner: at the end of its round it sends, or waits for a hint like the runner-up; in both cases not
    before its own answer wait is over (`_deliver`). -/
def winnerDecide (see : Nat → Sees) (late : Bool) (roundEnd aw : Nat) : Step × Nat :=
  match cmdRoundStep .round 0 (see roundEnd).noted (see roundEnd).pending roundEnd aw
      ((see roundEnd).hintAt.map (roundEnd - ·)) late with
  | .send => (.send, max roundEnd aw)
  | .wait =>
    if (decideFrom 0 late see 3 roundEnd 0).1 = .send then (.send, max (decideFrom 0 late see 3 roundEnd 0).2 aw)
    else decideFrom 0 late see 3 roundEnd 0
  | s => (s, roundEnd)

/-- A world in which a stranger's note came at `t`, no trusted note, and the entry stays pending. -/
def strangerNote (t : Nat) (age : Nat) : Sees :=
  { noted := false, pending := true, hintAt := if t ≤ age then some t else none }

/-- One step in that world, for an entry that came before its report. -/
theorem stranger_step (place t age aw : Nat) :
    stepAt place false (strangerNote t) age aw =
      if 0 < aw ∧ age < aw + TAKEOVER_MS then .wait
      else if t ≤ age ∧ age < t + hintWait place then .wait
      else if age ≤ LATE_MAX_MS then .send else .late := by
  unfold stepAt cmdRoundStep strangerNote
  generalize hintWait place = W
  by_cases ht : t ≤ age
  · have : (age - t < W) ↔ (t ≤ age ∧ age < t + W) := by omega
    simp [ht]
    by_cases h1 : 0 < aw ∧ age < aw + TAKEOVER_MS
    · simp [h1]
    · by_cases h2 : age - t < W
      · have h3 : age < t + W := by omega
        simp [h1, h2, h3]
      · have h3 : ¬ age < t + W := by omega
        simp [h1, h2, h3]
  · simp [ht]

/-- Without an answer wait, two asks are enough. -/
theorem stranger_two (place t age : Nat) (hage : age ≤ LATE_MAX_MS) (ht : t + hintWait place ≤ LATE_MAX_MS) :
    ∃ a, decideFrom place false (strangerNote t) 2 age 0 = (.send, a) ∧ a ≤ max age (t + hintWait place) := by
  have h0 : ∀ x : Nat, ¬ (0 < 0 ∧ x < 0 + TAKEOVER_MS) := fun _ h => absurd h.1 (by decide)
  by_cases h2 : t ≤ age ∧ age < t + hintWait place
  · have hn : nextAsk TAKEOVER_MS (hintWait place) 0 age (strangerNote t age).hintAt = t + hintWait place :=
      nextAsk_hint _ _ _ _ h2.1 h2.2
    have h3 : ¬ (t ≤ t + hintWait place ∧ t + hintWait place < t + hintWait place) := by omega
    refine ⟨t + hintWait place, ?_, by omega⟩
    unfold decideFrom
    rw [stranger_step, ite_eq_right (h0 _), ite_eq_left h2, ite_eq_left rfl, hn]
    unfold decideFrom
    rw [stranger_step, ite_eq_right (h0 _), ite_eq_right h3, ite_eq_left ht, ite_eq_right (by decide)]
  · refine ⟨age, ?_, by omega⟩
    unfold decideFrom
    rw [stranger_step, ite_eq_right (h0 _), ite_eq_right h2, ite_eq_left hage, ite_eq_right (by decide)]

/-- Theorem 3n (a stranger's note only delays): for an entry that came before its report, when no trusted note
    comes and the entry stays pending, the winner and the runner-up do send: at most `hintWait` after the
    stranger's note or as soon as their own waits are over, if that is within 40 s of the report. Later notes of
    announced keys do not count: only the first one does. -/
theorem hint_only_delays (place t age aw : Nat) (hage : age ≤ LATE_MAX_MS) (haw : aw + TAKEOVER_MS ≤ LATE_MAX_MS)
    (ht : t + hintWait place ≤ LATE_MAX_MS) :
    ∃ a, decideFrom place false (strangerNote t) 3 age aw = (.send, a) ∧
      a ≤ max age (max (aw + TAKEOVER_MS) (t + hintWait place)) := by
  have hle : nextAsk TAKEOVER_MS (hintWait place) aw age (strangerNote t age).hintAt ≤
      max age (max (aw + TAKEOVER_MS) (t + hintWait place)) := nextAsk_le _ _ _ _ _
  by_cases hw : stepAt place false (strangerNote t) age aw = .wait
  · obtain ⟨a, ha, hb⟩ := stranger_two place t (nextAsk TAKEOVER_MS (hintWait place) aw age (strangerNote t age).hintAt)
      (Nat.le_trans hle (by simp only [Nat.max_le]; exact ⟨hage, haw, ht⟩)) ht
    refine ⟨a, ?_, Nat.le_trans hb (Nat.max_le.mpr ⟨hle, by simp only [Nat.le_max_right, Nat.le_trans (Nat.le_max_right (aw + TAKEOVER_MS) _)]⟩)⟩
    rw [← ha]
    conv => lhs; unfold decideFrom
    rw [ite_eq_left hw]
  · refine ⟨age, ?_, Nat.le_max_left _ _⟩
    have hs : stepAt place false (strangerNote t) age aw = .send := by
      rw [stranger_step] at hw ⊢
      by_cases h1 : 0 < aw ∧ age < aw + TAKEOVER_MS
      · rw [ite_eq_left h1] at hw; exact absurd rfl hw
      · rw [ite_eq_right h1] at hw ⊢
        by_cases h2 : t ≤ age ∧ age < t + hintWait place
        · rw [ite_eq_left h2] at hw; exact absurd rfl hw
        · rw [ite_eq_right h2, ite_eq_left hage]
    unfold decideFrom
    rw [ite_eq_right hw, hs]

/-- Theorem 3q (a hint alone never settles an entry): `noted` needs a trusted note, and `gone` needs an entry
    that is no longer pending, whatever the hint. -/
theorem hint_never_settles (stage : Stage) (place : Nat) (noted pending : Bool) (age aw : Nat)
    (hint : Option Nat) (late : Bool) :
    (cmdRoundStep stage place noted pending age aw hint late = .noted → noted = true) ∧
    (cmdRoundStep stage place noted pending age aw hint late = .gone → pending = false) := by
  unfold cmdRoundStep
  cases noted <;> cases pending <;> cases stage <;> simp <;> (repeat' split) <;> simp

/-- When the winner sends, if it sends: at the end of its round, or once a hint it saw then is 8 s old, or at
    the end of its answer wait, whichever is last. `hfirst`: the first hint stays the first one. -/
theorem winner_send_by (see : Nat → Sees) (late : Bool) (roundEnd aw w : Nat)
    (hfirst : ∀ t b, (see roundEnd).hintAt = some t → roundEnd ≤ b → (see b).hintAt = some t)
    (h : winnerDecide see late roundEnd aw = (.send, w)) :
    w ≤ max roundEnd aw ∨ ∃ t, (see roundEnd).hintAt = some t ∧ w ≤ max (t + HINT_WAIT_MS) aw := by
  have h00 : hintWait 0 = HINT_WAIT_MS := rfl
  have key : ∀ a, decideFrom 0 late see 3 roundEnd 0 = (.send, a) →
      a = roundEnd ∨ ∃ t, (see roundEnd).hintAt = some t ∧ a ≤ t + HINT_WAIT_MS := by
    intro a ha
    unfold decideFrom at ha
    by_cases hw : stepAt 0 late see roundEnd 0 = .wait
    · rw [ite_eq_left hw] at ha
      rcases wait_means 0 late see roundEnd 0 hw with ⟨h0, _⟩ | ⟨t, ht, hlt⟩
      · exact absurd h0 (by decide)
      · have hn : nextAsk TAKEOVER_MS (hintWait 0) 0 roundEnd (see roundEnd).hintAt = t + hintWait 0 := by
          rw [ht]; unfold nextAsk; simp only [Nat.lt_irrefl, ↓reduceIte]; omega
        rw [hn] at ha
        unfold decideFrom at ha
        by_cases hw2 : stepAt 0 late see (t + hintWait 0) 0 = .wait
        · rcases wait_means 0 late see _ 0 hw2 with ⟨h0, _⟩ | ⟨t', ht', hlt'⟩
          · exact absurd h0 (by decide)
          · rw [hfirst t _ ht (by omega)] at ht'; cases ht'; omega
        · rw [ite_eq_right hw2] at ha
          simp only [Prod.mk.injEq] at ha
          exact Or.inr ⟨t, ht, by omega⟩
    · rw [ite_eq_right hw] at ha
      simp only [Prod.mk.injEq] at ha
      exact Or.inl ha.2.symm
  unfold winnerDecide at h
  generalize decideFrom 0 late see 3 roundEnd 0 = d at h key
  generalize cmdRoundStep .round 0 _ _ _ _ _ _ = st at h
  obtain ⟨d1, d2⟩ := d
  cases st <;> simp only [Prod.mk.injEq, true_and, false_and, reduceCtorEq] at h
  · exact Or.inl (by omega)
  · split at h
    · rename_i hs
      subst hs
      simp only [Prod.mk.injEq, true_and] at h
      rcases key d2 rfl with h1 | ⟨t, ht, h1⟩
      · exact Or.inl (by omega)
      · exact Or.inr ⟨t, ht, by omega⟩
    · rename_i hs; simp only [Prod.mk.injEq] at h; exact absurd h.1 hs

/-- Theorem 3o (the winner gets its 4 s, with or without a hint). All times are on one clock. Assumed: the
    winner's round ended at least `TAKEOVER_MS` before the runner-up's first ask, both know the same answer
    wait, and a hint the winner waited for reached the runner-up too, at most `s` ms earlier. Then a takeover
    comes at least `TAKEOVER_MS - s` after the winner's send. With `s` below 4 s they never send at the same
    moment, and the winner's note has that long to arrive. -/
theorem takeover_after_winner (see seeW : Nat → Sees) (late lateW : Bool) (age1 aw a w s roundEnd : Nat)
    (hr : roundEnd + TAKEOVER_MS ≤ age1)
    (hfirst : ∀ t b, (seeW roundEnd).hintAt = some t → roundEnd ≤ b → (seeW b).hintAt = some t)
    (hsame : ∀ t, (seeW roundEnd).hintAt = some t → ∃ t', (see a).hintAt = some t' ∧ t' ≤ a ∧ t ≤ t' + s)
    (hw : winnerDecide seeW lateW roundEnd aw = (.send, w))
    (h : takeoverDecide see late age1 aw = (.send, a)) :
    w + TAKEOVER_MS ≤ a + s := by
  obtain ⟨_, h1, h2, h3, _⟩ := delayed_send_age 1 late see 3 age1 aw a h
  have haw : aw + TAKEOVER_MS ≤ a := by
    by_cases h0 : 0 < aw
    · exact h2 h0
    · omega
  rcases winner_send_by seeW lateW roundEnd aw w hfirst hw with hb | ⟨t, ht, hb⟩
  · omega
  · obtain ⟨t', ht', hle, hs⟩ := hsame t ht
    have h4 := h3 t' ht' hle
    have : hintWait 1 = HINT_WAIT_MS + TAKEOVER_MS := rfl
    omega

/-- A stranger's note 1 s after the report: the winner sends at 9 s, the runner-up at 13 s if no trusted note
    came by then. Bridges that know each other only by announcement take each other's true notes as hints too:
    the winner sends at 1.5 s, its note arrives at 1.6 s, and without an answer of the tag the runner-up sends at
    13.6 s. A hint that only the winner got: the runner-up sends first, at 5.5 s. -/
theorem hint_examples :
    winnerDecide (strangerNote 1000) false 1500 0 = (.send, 9000) ∧
    takeoverDecide (strangerNote 1000) false 5500 0 = (.send, 13000) ∧
    takeoverDecide (strangerNote 1600) false 5500 0 = (.send, 13600) ∧
    takeoverDecide (fun _ => ⟨false, true, none⟩) false 5500 0 = (.send, 5500) := by decide

/-- The latest end of a winner's round this model assumes: an entry is accepted up to `LATE_MAX_MS` after the
    report, its deletion check takes at most 3 s (the query's timeout) and the claim wait 1.5 s. -/
def LAST_ROUND_MS : Nat := LATE_MAX_MS + 3000 + CLAIM_WAIT_MS

/-- Theorem 3p (the sends fit a full listen window). The tag listens `LISTEN_MS` after its report. The bridge
    hears the report `H` ms after the tag sent it and the command needs `A` ms to the tag. With the answer wait
    at most `ANSWER_WAIT_MS` and the winner's round over by `LAST_ROUND_MS`, the winner's send and a takeover
    reach the tag inside the window when `H + A` is at most 15.5 s. Not covered: the fallback flood 12 s after a
    send, a shorter `listen`, and a tag that stops listening early after an ACK without MORE. -/
theorem wait_fits_window (H A roundEnd aw : Nat) (see : Nat → Sees) (late : Bool) (haw : aw ≤ ANSWER_WAIT_MS)
    (hr : roundEnd ≤ LAST_ROUND_MS) (hHA : H + A ≤ LISTEN_MS - LAST_ROUND_MS) :
    (∀ a, winnerDecide see late roundEnd aw = (.send, a) → H + a + A ≤ LISTEN_MS) ∧
    ∀ age1 a, takeoverDecide see late age1 aw = (.send, a) → H + a + A ≤ LISTEN_MS := by
  unfold LAST_ROUND_MS ANSWER_WAIT_MS LATE_MAX_MS LISTEN_MS CLAIM_WAIT_MS at *
  constructor
  · intro a h
    unfold winnerDecide at h
    have hd := fun x => delayed_send_age 0 late see 3 roundEnd 0 x
    unfold LATE_MAX_MS at hd
    generalize decideFrom 0 late see 3 roundEnd 0 = d at h hd
    generalize cmdRoundStep .round 0 _ _ _ _ _ _ = st at h
    obtain ⟨d1, d2⟩ := d
    cases st <;> simp only [Prod.mk.injEq, true_and, false_and, reduceCtorEq] at h
    · omega
    · split at h
      · rename_i hs
        subst hs
        have := (hd d2 rfl).1
        simp only [Prod.mk.injEq, true_and] at h
        omega
      · rename_i hs; simp only [Prod.mk.injEq] at h; exact absurd h.1 hs
  · intro age1 a h
    have := (delayed_send_age 1 late see 3 age1 aw a h).1
    unfold LATE_MAX_MS at this
    omega

/-- The cost and the edge, in numbers. `quiet`: nothing comes. A winner whose round ended after 1.5 s sends at
    8 s when it knows a send of the group. Its runner-up asks at 5.5 s, is told to wait, and takes over at 12 s.
    A report that is 40.001 s old gets no takeover. -/
theorem round_examples :
    let quiet : Nat → Sees := fun _ => ⟨false, true, none⟩
    let notedAt9 : Nat → Sees := fun a => ⟨decide (9000 ≤ a), true, none⟩
    let deletedAt9 : Nat → Sees := fun a => ⟨false, decide (a < 9000), none⟩
    winnerDecide quiet false 1500 8000 = (.send, 8000) ∧
    takeoverDecide quiet false 5500 8000 = (.send, 12000) ∧
    takeoverDecide notedAt9 false 5500 8000 = (.noted, 12000) ∧
    takeoverDecide deletedAt9 false 5500 8000 = (.gone, 12000) ∧
    takeoverDecide quiet false 5500 0 = (.send, 5500) ∧
    takeoverDecide quiet false 40001 0 = (.late, 40001) := by decide

end Round

end LibreTag
