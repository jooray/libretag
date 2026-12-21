/-
  LibreTag formal model: bounded mailbox of the ZephCore bridge node
  SPDX-License-Identifier: MIT
-/

import LibreTag.Bridge

namespace LibreTag

/-! ## 4. Bounded mailbox of the ZephCore bridge node: capacity and eviction (`BridgeMesh`)

The node keeps its mailbox in RAM, `MB_CAP` entries: 32 or 24 depending on the build (BridgeMesh.h). The
theorems hold for every capacity `cap > 0`. -/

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

/-- Mailbox insertion of the ZephCore node (`BridgeMesh.cpp`, since 0.10.8):
    1. Room available (`length < cap`) -> append.
    2. Full & spam exists -> evict first spam entry, append `e`.
    3. Full of owner entries & incoming `e` is spam (`!e.isOwner`) -> REJECT `e`!
    4. Full of owner entries & incoming `e` is timed -> if a stored timed entry has `atTs > e.atTs`,
       evict the furthest-in-future timed entry and append `e`; else drop `e` (NEVER evict untimed!).
    5. Full of owner entries & incoming `e` is untimed -> evict furthest-in-future timed if any, else oldest. -/
def heltecInsertV2 (cap : Nat) (mb : List BridgeEntry) (e : BridgeEntry) : List BridgeEntry :=
  if mb.length < cap then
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

/-- Theorem 4a (the mailbox never grows past its capacity, whatever arrives). -/
theorem heltecInsertV2_cap (cap : Nat) (hpos : 0 < cap) (mb : List BridgeEntry) (e : BridgeEntry)
    (hcap : mb.length ≤ cap) :
    (heltecInsertV2 cap mb e).length ≤ cap := by
  unfold heltecInsertV2
  split
  · rename_i hlt; simp; omega
  · rename_i hge
    have hpos : mb.length ≥ 1 := by
      cases mb with
      | nil => simp at hge; omega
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
            | nil => simp at hge; omega
            | cons _ xs => simp at hcap ⊢; omega

/-- Theorem 4b (spam never evicts an owner entry): for any mailbox, full or not, and any incoming
    entry that is not the owner's, every owner entry already stored is still there afterwards. -/
theorem heltecInsertV2_spam_never_evicts_owner (cap : Nat) (mb : List BridgeEntry) (spam owner : BridgeEntry)
    (hspam_in : spam.isOwner = false)
    (hown : owner.isOwner = true)
    (hin : owner ∈ mb) :
    owner ∈ heltecInsertV2 cap mb spam := by
  unfold heltecInsertV2
  split
  · exact List.mem_append_left _ hin
  · split
    · exact List.mem_append_left _ (evictFirstSpam_keeps_owner mb owner hown hin)
    · simp only [hspam_in, Bool.not_false, ↓reduceIte]
      exact hin

/-- Theorem 4c (a burst of timed entries never evicts an untimed owner entry): for any mailbox and any
    incoming timed entry, every untimed owner entry already stored is still there afterwards. The untimed
    entries are the ones that detect the tag's answer and cancel fallback floods. -/
theorem heltecInsertV2_timed_never_evicts_untimed_owner (cap : Nat) (mb : List BridgeEntry) (e u : BridgeEntry)
    (he_timed : e.isTimed = true)
    (hu_own : u.isOwner = true)
    (hu_untimed : u.isTimed = false)
    (hin : u ∈ mb) :
    u ∈ heltecInsertV2 cap mb e := by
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

end LibreTag
