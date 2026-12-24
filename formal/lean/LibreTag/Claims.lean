/-
  LibreTag formal model: who wins a claim round, which ACK of a window counts (PROTOCOL.md 3.3, 4.1)
  SPDX-License-Identifier: MIT
-/

namespace LibreTag

/-! ## 9. The rank of claims (`lt_bridge_claim_cmp`, `lt_bridge_claim_place`; `market.claim_place`)

Lowest `(index in p, hops, score)` wins, where `score` is the start of `SHA-256(pubkey || x)`, read as a
number. The theorems are about bridges that hold the same claims. When a claim is lost on a relay two bridges
can both think they won; the tag then takes the second copy of the command as a repeat (`CmdOrder`). -/

namespace Claim

structure Claim where
  id : Nat
  index : Nat
  hops : Nat
  score : Nat
  deriving DecidableEq, Repr

/-- `lt_bridge_claim_cmp a b < 0`. -/
def lt (a b : Claim) : Bool :=
  if a.index ≠ b.index then decide (a.index < b.index)
  else if a.hops ≠ b.hops then decide (a.hops < b.hops)
  else decide (a.score < b.score)

/-- `lt_bridge_claim_place` for claims with pairwise different keys (a repeat of the same claim via a second
    relay counts once): how many rivals rank before `mine`. 0 won, 1 is the runner-up. -/
def place (mine : Claim) (cs : List Claim) : Nat := cs.countP (fun c => c.id != mine.id && lt c mine)

theorem lt_iff (a b : Claim) : lt a b = true ↔
    a.index < b.index ∨ (a.index = b.index ∧ (a.hops < b.hops ∨ (a.hops = b.hops ∧ a.score < b.score))) := by
  unfold lt; split
  · simp only [decide_eq_true_eq]; omega
  · split <;> simp only [decide_eq_true_eq] <;> omega

theorem lt_trans {a b c : Claim} (h1 : lt a b = true) (h2 : lt b c = true) : lt a c = true := by
  rw [lt_iff] at *; omega

theorem lt_irrefl (a : Claim) : lt a a = false := by
  cases h : lt a a
  · rfl
  · rw [lt_iff] at h; omega

/-- Two claims with different scores are always in order: there is no draw. -/
theorem lt_total {a b : Claim} (h : a.score ≠ b.score) : lt a b = true ∨ lt b a = true := by
  rw [lt_iff, lt_iff]; omega

theorem countP_lt {α : Type} (p q : α → Bool) (l : List α) (h : ∀ x ∈ l, p x = true → q x = true) (a : α)
    (ha : a ∈ l) (hp : p a = false) (hq : q a = true) : l.countP p < l.countP q := by
  induction l with
  | nil => cases ha
  | cons x xs ih =>
    have hxs : ∀ y ∈ xs, p y = true → q y = true := fun y hy => h y (List.mem_cons_of_mem _ hy)
    have hx := h x (List.mem_cons_self ..)
    simp only [List.countP_cons]
    cases ha with
    | head =>
      have := List.countP_mono_left hxs
      simp only [hp, hq, Bool.false_eq_true, ↓reduceIte]; omega
    | tail _ hm =>
      have := ih hxs hm
      cases hpx : p x
      · simp only [Bool.false_eq_true, ↓reduceIte]; split <;> omega
      · simp only [hx hpx, ↓reduceIte]; omega

/-- A better claim has a smaller place. Keys are unique in `cs`: a claim is known by its `id`. -/
theorem place_strict {cs : List Claim} (hid : ∀ x ∈ cs, ∀ y ∈ cs, x.id = y.id → x = y) {a b : Claim}
    (ha : a ∈ cs) (hb : b ∈ cs) (h : lt a b = true) : place a cs < place b cs := by
  have hne : ∀ x ∈ cs, lt x b = true → (x.id != b.id) = true := by
    intro x hx hl
    simp only [bne_iff_ne, ne_eq]
    intro he
    rw [hid x hx b hb he, lt_irrefl] at hl
    cases hl
  refine countP_lt _ _ cs ?_ a ha (by simp) (by simp only [hne a ha h, h, Bool.and_self])
  intro x hx hp
  simp only [Bool.and_eq_true] at hp ⊢
  have hl := lt_trans hp.2 h
  exact ⟨hne x hx hl, hl⟩

/-- Theorem 9a (no shared place): bridges that hold the same claims have different places, so at most one
    wins and at most one is the runner-up. -/
theorem places_differ {cs : List Claim} (hid : ∀ x ∈ cs, ∀ y ∈ cs, x.id = y.id → x = y)
    (hsc : ∀ x ∈ cs, ∀ y ∈ cs, x.score = y.score → x = y) {a b : Claim} (ha : a ∈ cs) (hb : b ∈ cs)
    (hne : a ≠ b) : place a cs ≠ place b cs := by
  rcases lt_total (fun h => hne (hsc a ha b hb h)) with h | h
  · have := place_strict hid ha hb h; omega
  · have := place_strict hid hb ha h; omega

theorem exists_min (cs : List Claim) (hne : cs ≠ []) : ∃ a ∈ cs, ∀ x ∈ cs, lt x a = false := by
  induction cs with
  | nil => exact absurd rfl hne
  | cons c rest ih =>
    by_cases hr : rest = []
    · subst hr; exact ⟨c, List.mem_cons_self .., by simp [lt_irrefl]⟩
    · obtain ⟨a, ha, hm⟩ := ih hr
      cases hc : lt c a
      · refine ⟨a, List.mem_cons_of_mem _ ha, fun x hx => ?_⟩
        cases hx with
        | head => exact hc
        | tail _ h => exact hm x h
      · refine ⟨c, List.mem_cons_self .., fun x hx => ?_⟩
        cases hx with
        | head => exact lt_irrefl c
        | tail _ h =>
          cases hxc : lt x c
          · rfl
          · have := lt_trans hxc hc; rw [hm x h] at this; cases this

/-- Theorem 9b (exactly one winner): when all bridges hold the same claims, one of them, and only one, has
    place 0. Two bridges never have the same score unless SHA-256 collides in its first 8 bytes. -/
theorem one_winner {cs : List Claim} (hne : cs ≠ []) (hid : ∀ x ∈ cs, ∀ y ∈ cs, x.id = y.id → x = y)
    (hsc : ∀ x ∈ cs, ∀ y ∈ cs, x.score = y.score → x = y) :
    ∃ a ∈ cs, place a cs = 0 ∧ ∀ b ∈ cs, place b cs = 0 → b = a := by
  obtain ⟨a, ha, hm⟩ := exists_min cs hne
  have h0 : place a cs = 0 := by
    unfold place
    rw [List.countP_eq_zero]
    intro x hx; simp [hm x hx]
  refine ⟨a, ha, h0, fun b hb hb0 => ?_⟩
  by_cases h : b = a
  · exact h
  · exact absurd (hb0.trans h0.symm) (places_differ hid hsc hb ha h)

end Claim

/-! ## 10. Several ACKs in one listen window (PROTOCOL.md 3.3; `ack_rank` and `take_ack` in main_tracker.cpp)

An ACK is taken only when it ranks above the best one taken so far: near 3, routed with a path the tag stores
(1 or 2 repeaters) 2, routed over 3 repeaters 1 (evidence only). The model starts after the checks that an
ACK opens, came from the last hop of its path and has a valid path length. -/

namespace AckRank

inductive Ack where
  | near
  | routed (count : Nat)
  deriving DecidableEq, Repr

/-- `LT_PATH_MAX`: a longer path is not stored. -/
def PATH_MAX : Nat := 2

def rank : Ack → Nat
  | .near => 3
  | .routed c => if c ≤ PATH_MAX then 2 else 1

inductive Link where
  | far
  | near
  | routed (count : Nat)
  deriving DecidableEq, Repr

/-- The window: the best rank taken (0 none) and the link. -/
structure Win where
  best : Nat
  link : Link
  deriving DecidableEq, Repr

/-- One ACK: `take_ack` with the link change of `lt_link_on_ack`. -/
def take (w : Win) (a : Ack) : Win :=
  if rank a ≤ w.best then w
  else { best := rank a
         link := match a with
           | .near => .near
           | .routed c => if c ≤ PATH_MAX then .routed c else w.link }

theorem rank_pos (a : Ack) : 1 ≤ rank a ∧ rank a ≤ 3 := by
  cases a with
  | near => simp [rank]
  | routed c => simp only [rank]; split <;> omega

theorem take_best (w : Win) (a : Ack) : (take w a).best = max w.best (rank a) := by
  unfold take; split
  · omega
  · simp only; omega

/-- The best rank is the highest of all ACKs of the window, whatever their order. -/
theorem fold_best (as : List Ack) (w : Win) :
    (∀ a ∈ as, rank a ≤ (as.foldl take w).best) ∧ w.best ≤ (as.foldl take w).best := by
  induction as generalizing w with
  | nil => exact ⟨by simp, Nat.le_refl _⟩
  | cons a rest ih =>
    obtain ⟨h1, h2⟩ := ih (take w a)
    rw [take_best] at h2
    simp only [List.foldl_cons]
    refine ⟨fun x hx => ?_, by omega⟩
    cases hx with
    | head => omega
    | tail _ h => exact h1 x h

/-- Theorem 10a (a near ACK stays): once a near ACK was taken, no later ACK of the window changes anything. -/
theorem near_is_final (l : Link) (as : List Ack) : as.foldl take ⟨3, l⟩ = ⟨3, l⟩ := by
  induction as with
  | nil => rfl
  | cons a rest ih =>
    have : take ⟨3, l⟩ a = ⟨3, l⟩ := by unfold take; exact ite_eq_left (rank_pos a).2
    rw [List.foldl_cons, this, ih]
where
  ite_eq_left {α : Type} {c : Prop} [Decidable c] {x y : α} (h : c) : (if c then x else y) = x := by simp [h]

/-- Theorem 10b (order does not matter for a near ACK): when a near ACK is anywhere among the ACKs of a
    window, the link is NEAR at the end. -/
theorem near_wins (as : List Ack) (l : Link) (h : Ack.near ∈ as) (b : Nat) (hb : b ≤ 2) :
    as.foldl take ⟨b, l⟩ = ⟨3, .near⟩ := by
  induction as generalizing b l with
  | nil => cases h
  | cons a rest ih =>
    rw [List.foldl_cons]
    cases a with
    | near =>
      have : take ⟨b, l⟩ .near = ⟨3, .near⟩ := by
        unfold take rank
        have : ¬ 3 ≤ b := by omega
        simp [this]
      rw [this, near_is_final]
    | routed c =>
      have hm : Ack.near ∈ rest := by simpa using h
      have hr : rank (.routed c) ≤ 2 := by simp only [rank]; split <;> omega
      have he : take ⟨b, l⟩ (.routed c) = ⟨max b (rank (.routed c)), (take ⟨b, l⟩ (.routed c)).link⟩ := by
        have := take_best ⟨b, l⟩ (.routed c)
        simp only at this
        rw [← this]
      rw [he]
      exact ih _ hm _ (Nat.max_le.mpr ⟨hb, hr⟩)

/-- Theorem 10c: an ACK over 3 repeaters or more never changes the link; it only proves that the report
    arrived. -/
theorem evidence_keeps_link (w : Win) (c : Nat) (h : PATH_MAX < c) : (take w (.routed c)).link = w.link := by
  unfold take; split
  · rfl
  · have : ¬ c ≤ PATH_MAX := by omega
    simp [this]

end AckRank

end LibreTag
