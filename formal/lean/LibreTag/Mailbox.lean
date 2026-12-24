/-
  LibreTag formal model: bounded mailbox of the ZephCore bridge node
  SPDX-License-Identifier: MIT
-/

import LibreTag.Bridge

namespace LibreTag

/-! ## 4. Bounded mailbox of the ZephCore bridge node: which slot a new entry takes (`BridgeMesh`)

The node keeps its mailbox in RAM, `MB_CAP` slots: 32 or 24 depending on the build (BridgeMesh.h). The
theorems hold for every number of slots. The model is the choice of the slot, `mbPick`, and the write.
Not modelled: how a slot becomes free or in flight, and what is checked before an entry gets here (format,
signature, the same event twice, deletions). -/

/-- One slot of `_mb[]`. -/
structure MbSlot where
  e : BridgeEntry
  /-- May be reused: never used, sent (or deleted) and not in flight, or expired. -/
  free : Bool
  /-- In flight and not expired: an ACK or a command in its claim round, answer wait or send. -/
  inflight : Bool
  /-- `seq`: the order of arrival, a counter of the node. -/
  seq : Nat
  deriving DecidableEq, Repr

/-- `authorHasLock` of the entry's key: the bridge heard a report that names it. Such an entry is the owner's
    as far as the bridge can tell. -/
def MbSlot.locked (s : MbSlot) : Bool := s.e.isOwner

/-- The best slot (with its index, counted from `i`) among those that satisfy `p`; `better a b`: `a`
    replaces the earlier `b`. -/
def bestFrom (p : MbSlot → Bool) (better : MbSlot → MbSlot → Bool) :
    List MbSlot → Nat → Option (Nat × MbSlot) → Option (Nat × MbSlot)
  | [], _, acc => acc
  | s :: rest, i, acc =>
    bestFrom p better rest (i + 1)
      (if p s then
        (match acc with
         | none => some (i, s)
         | some b => if better s b.2 then some (i, s) else some b)
       else acc)

def best (p : MbSlot → Bool) (better : MbSlot → MbSlot → Bool) (mb : List MbSlot) : Option (Nat × MbSlot) :=
  bestFrom p better mb 0 none

def older (a b : MbSlot) : Bool := decide (a.seq < b.seq)

/-- Later slot time first; at the same time the entry that came later. -/
def later (a b : MbSlot) : Bool :=
  decide (b.e.atTs < a.e.atTs) || (a.e.atTs == b.e.atTs && decide (b.seq < a.seq))

def isFree (s : MbSlot) : Bool := s.free && !s.inflight
def evictable (s : MbSlot) : Bool := !s.free && !s.inflight
def isSpam (s : MbSlot) : Bool := evictable s && !s.locked
def isTimedSlot (s : MbSlot) : Bool := evictable s && s.e.isTimed

/-- The slot a new entry `e` takes, `none` when it is dropped:
    1. the first free slot;
    2. the oldest entry of an unlocked key;
    3. when every other slot is in flight or of a locked key: nothing for an entry of an unlocked key; for a timed one
       the furthest-in-future timed entry, only if its time is after `e`'s; for an untimed one the
       furthest timed entry, else the oldest entry.
    A slot in flight is never a candidate. With nothing left the new entry is dropped. -/
def mbPick (mb : List MbSlot) (e : BridgeEntry) : Option (Nat × MbSlot) :=
  match best isFree (fun _ _ => false) mb with
  | some r => some r
  | none =>
    match best isSpam older mb with
    | some r => some r
    | none =>
      if !e.isOwner then none
      else match best isTimedSlot later mb with
        | some r => if e.isTimed then (if decide (e.atTs < r.2.e.atTs) then some r else none) else some r
        | none => if e.isTimed then none else best evictable older mb

/-- Insertion: write the entry into the chosen slot. -/
def heltecInsertV2 (mb : List MbSlot) (e : BridgeEntry) (seq : Nat) : List MbSlot :=
  match mbPick mb e with
  | some r => mb.set r.1 { e := e, free := false, inflight := false, seq := seq }
  | none => mb

/-! ### What `best` returns -/

theorem bestFrom_spec (p : MbSlot → Bool) (better : MbSlot → MbSlot → Bool) (pre mb : List MbSlot)
    (acc : Option (Nat × MbSlot)) (hacc : ∀ r, acc = some r → (pre ++ mb)[r.1]? = some r.2 ∧ p r.2 = true)
    (r : Nat × MbSlot) (h : bestFrom p better mb pre.length acc = some r) :
    (pre ++ mb)[r.1]? = some r.2 ∧ p r.2 = true := by
  induction mb generalizing pre acc with
  | nil => exact hacc r h
  | cons s rest ih =>
    unfold bestFrom at h
    have hlen : (pre ++ [s]).length = pre.length + 1 := by simp
    have happ : pre ++ s :: rest = (pre ++ [s]) ++ rest := by simp
    rw [← hlen] at h
    rw [happ]
    refine ih (pre ++ [s]) _ ?_ h
    intro q hq
    rw [← happ]
    have hs : (pre ++ s :: rest)[pre.length]? = some s := by simp
    split at hq
    · rename_i hp
      split at hq
      · cases hq; exact ⟨hs, hp⟩
      · split at hq
        · cases hq; exact ⟨hs, hp⟩
        · cases hq; exact hacc _ rfl
    · exact hacc q hq

/-- `best` returns a slot of the mailbox that satisfies `p`. -/
theorem best_spec {p : MbSlot → Bool} {better : MbSlot → MbSlot → Bool} {mb : List MbSlot} {r : Nat × MbSlot}
    (h : best p better mb = some r) : mb[r.1]? = some r.2 ∧ p r.2 = true := by
  have := bestFrom_spec p better [] mb none (by simp) r (by simpa [best] using h)
  simpa using this

theorem bestFrom_some (p : MbSlot → Bool) (better : MbSlot → MbSlot → Bool) (mb : List MbSlot) :
    ∀ (i : Nat) (b : Nat × MbSlot), bestFrom p better mb i (some b) ≠ none := by
  induction mb with
  | nil => intro i b; simp [bestFrom]
  | cons s rest ih =>
    intro i b
    unfold bestFrom
    split
    · simp only; split <;> exact ih _ _
    · exact ih _ _

/-- `best` finds nothing only when no slot satisfies `p`. -/
theorem best_none {p : MbSlot → Bool} {better : MbSlot → MbSlot → Bool} {mb : List MbSlot}
    (h : best p better mb = none) : ∀ s ∈ mb, p s = false := by
  unfold best at h
  generalize 0 = i at h
  induction mb generalizing i with
  | nil => intro s hs; cases hs
  | cons s rest ih =>
    unfold bestFrom at h
    cases hp : p s with
    | true =>
      simp only [hp, ↓reduceIte] at h
      exact absurd h (bestFrom_some p better rest _ _)
    | false =>
      simp only [hp, Bool.false_eq_true, ↓reduceIte] at h
      intro x hx
      cases hx with
      | head => exact hp
      | tail _ hx => exact ih _ h x hx

/-! ### The theorems -/

/-- What the chosen slot is: a slot of the mailbox, not in flight, and free, or of an unlocked key, or, only
    for an entry of a locked key, a timed one or (for an untimed entry) any. -/
theorem mbPick_spec {mb : List MbSlot} {e : BridgeEntry} {r : Nat × MbSlot} (h : mbPick mb e = some r) :
    mb[r.1]? = some r.2 ∧ r.2.inflight = false ∧
    (r.2.free = true ∨ r.2.locked = false ∨
      (e.isOwner = true ∧ (e.isTimed = true → r.2.e.isTimed = true ∧ e.atTs < r.2.e.atTs))) := by
  unfold mbPick at h
  split at h
  · rename_i r0 h1
    cases h
    obtain ⟨hm, hp⟩ := best_spec h1
    simp only [isFree, Bool.and_eq_true, Bool.not_eq_true'] at hp
    exact ⟨hm, hp.2, Or.inl hp.1⟩
  · split at h
    · rename_i r0 h2
      cases h
      obtain ⟨hm, hp⟩ := best_spec h2
      simp only [isSpam, evictable, Bool.and_eq_true, Bool.not_eq_true'] at hp
      exact ⟨hm, hp.1.2, Or.inr (Or.inl hp.2)⟩
    · split at h
      · cases h
      · rename_i ho
        have hown : e.isOwner = true := by simpa using ho
        split at h
        · rename_i r0 h3
          obtain ⟨hm, hp⟩ := best_spec h3
          simp only [isTimedSlot, evictable, Bool.and_eq_true, Bool.not_eq_true'] at hp
          split at h
          · split at h
            · rename_i hlt
              cases h
              exact ⟨hm, hp.1.2, Or.inr (Or.inr ⟨hown, fun _ => ⟨hp.2, by simpa using hlt⟩⟩)⟩
            · cases h
          · rename_i hnt
            cases h
            exact ⟨hm, hp.1.2, Or.inr (Or.inr ⟨hown, fun ht => absurd ht hnt⟩)⟩
        · split at h
          · cases h
          · rename_i hnt
            obtain ⟨hm, hp⟩ := best_spec h
            simp only [evictable, Bool.and_eq_true, Bool.not_eq_true'] at hp
            exact ⟨hm, hp.2, Or.inr (Or.inr ⟨hown, fun ht => absurd ht hnt⟩)⟩

/-- Theorem 4a (the mailbox never grows): the number of slots stays the same, whatever arrives. -/
theorem heltecInsertV2_cap (mb : List MbSlot) (e : BridgeEntry) (seq : Nat) :
    (heltecInsertV2 mb e seq).length = mb.length := by
  unfold heltecInsertV2; split <;> simp

/-- A slot that is not the chosen one keeps its content. -/
theorem insert_keeps {mb : List MbSlot} {e : BridgeEntry} {seq i : Nat} {s : MbSlot} (hi : mb[i]? = some s)
    (hne : ∀ r, mbPick mb e = some r → r.1 = i → False) : (heltecInsertV2 mb e seq)[i]? = some s := by
  unfold heltecInsertV2
  split
  · rename_i r hr
    rw [List.getElem?_set_ne (fun h => hne r hr h)]
    exact hi
  · exact hi

/-- Theorem 4b (spam never evicts an owner entry): an incoming entry of an unlocked key leaves every stored
    entry of a locked key in its slot. -/
theorem heltecInsertV2_spam_never_evicts_owner (mb : List MbSlot) (e : BridgeEntry) (seq i : Nat) (s : MbSlot)
    (hspam : e.isOwner = false) (hown : s.locked = true) (hs : s.free = false) (hi : mb[i]? = some s) :
    (heltecInsertV2 mb e seq)[i]? = some s := by
  refine insert_keeps hi fun r hr hri => ?_
  obtain ⟨hm, _, hc⟩ := mbPick_spec hr
  rw [hri, hi] at hm; cases hm
  rcases hc with h | h | h
  · simp [hs] at h
  · simp [hown] at h
  · simp [hspam] at h

/-- Theorem 4c (a burst of timed entries never evicts an untimed owner entry): the untimed entries are the
    ones that detect the tag's answer and cancel fallback floods. -/
theorem heltecInsertV2_timed_never_evicts_untimed_owner (mb : List MbSlot) (e : BridgeEntry) (seq i : Nat)
    (s : MbSlot) (htimed : e.isTimed = true) (hown : s.locked = true) (hunt : s.e.isTimed = false)
    (hs : s.free = false) (hi : mb[i]? = some s) :
    (heltecInsertV2 mb e seq)[i]? = some s := by
  refine insert_keeps hi fun r hr hri => ?_
  obtain ⟨hm, _, hc⟩ := mbPick_spec hr
  rw [hri, hi] at hm; cases hm
  rcases hc with h | h | h
  · simp [hs] at h
  · simp [hown] at h
  · simp [(h.2 htimed).1] at hunt

/-- Theorem 4d (a slot in flight is never overwritten): whatever arrives, an entry in its claim round, answer
    wait or send keeps its slot. -/
theorem heltecInsertV2_never_evicts_inflight (mb : List MbSlot) (e : BridgeEntry) (seq i : Nat) (s : MbSlot)
    (hf : s.inflight = true) (hi : mb[i]? = some s) :
    (heltecInsertV2 mb e seq)[i]? = some s := by
  refine insert_keeps hi fun r hr hri => ?_
  obtain ⟨hm, hn, _⟩ := mbPick_spec hr
  rw [hri, hi] at hm; cases hm
  simp [hf] at hn

/-- Theorem 4e (when an owner's untimed entry is dropped): only when every slot is in flight. -/
theorem untimed_owner_dropped_only_all_inflight (mb : List MbSlot) (e : BridgeEntry) (hown : e.isOwner = true)
    (hunt : e.isTimed = false) (h : mbPick mb e = none) : ∀ s ∈ mb, s.inflight = true := by
  unfold mbPick at h
  split at h
  · cases h
  · rename_i h1
    split at h
    · cases h
    · simp only [hown, hunt, Bool.not_true, Bool.false_eq_true, ↓reduceIte] at h
      split at h
      · cases h
      · intro s hs
        have a := best_none h1 s hs
        have b := best_none h s hs
        cases hf : s.inflight
        · cases hfr : s.free <;> simp [isFree, evictable, hf, hfr] at a b
        · rfl

/-! ### The rule that is not enough: slot 0 as the default victim

`mbPickSlot0` starts the search for the oldest entry at slot 0 without asking whether slot 0 is in flight. -/

def mbPickSlot0 (mb : List MbSlot) (e : BridgeEntry) : Option (Nat × MbSlot) :=
  match mbPick mb e with
  | some r =>
    if isFree r.2 || isSpam r.2 || r.2.e.isTimed then some r
    else match mb with
      | s0 :: _ => if s0.seq < r.2.seq then some (0, s0) else some r
      | [] => none
  | none =>
    if e.isOwner && !e.isTimed then (match mb with | s0 :: _ => some (0, s0) | [] => none) else none

def ownerSlot (inflight : Bool) (seq : Nat) : MbSlot :=
  { e := { evId := seq, group := seq, isTimed := false, atTs := 0, payloadId := seq, sent := false, isOwner := true },
    free := false, inflight := inflight, seq := seq }

/-- Theorem 4f: two untimed owner entries, the older one in slot 0 and in its claim round. A third arrives.
    With slot 0 as the default victim it overwrites the entry in flight; `mbPick` takes slot 1. With both in
    flight `mbPick` drops the third entry. -/
theorem slot0_default_evicts_inflight :
    (mbPickSlot0 [ownerSlot true 1, ownerSlot false 2] (ownerSlot false 3).e).map (·.1) = some 0 ∧
    (mbPick [ownerSlot true 1, ownerSlot false 2] (ownerSlot false 3).e).map (·.1) = some 1 ∧
    (mbPickSlot0 [ownerSlot true 1, ownerSlot true 2] (ownerSlot false 3).e).map (·.1) = some 0 ∧
    mbPick [ownerSlot true 1, ownerSlot true 2] (ownerSlot false 3).e = none := by decide

end LibreTag
