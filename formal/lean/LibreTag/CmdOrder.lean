/-
  LibreTag formal model: command order (PROTOCOL.md 3, tag firmware 0.12.0)
  SPDX-License-Identifier: MIT

  `cmd_seq` is a serial number on the values 1..255 (0 = no command yet). The tag runs a command only
  when its number is newer than the last executed one: 1..127 ahead, counted mod 255. The same number
  with the same fingerprint is a repeat (acknowledged again, never run again). Everything else is stale.

  `cmdOrder` mirrors `lt_cmd_order` in firmware/lt_core/lt_core.c, `fpSame` mirrors `lt_cmd_fp_same`,
  `seqNewer`, `nextSeq`, `appDecide` and `supersededAction` mirror pwa/src/lib/cmdorder.js (the same
  rules as QuietPlan.kt and host/src/libretag/lt2.py). LibreTag/CmdOrderVectors.lean checks all of them
  against docs/vectors/command-order-v1.json.

  The theorems hold for every value and for traces of any length, in any order, with any loss or
  duplication (a trace is the list of commands that reach the tag). The TLA+ model
  (formal/tla/CommandDelivery.tla, `ExecIncreasing`) checks the same property with two or three commands.
-/

namespace LibreTag.CmdOrder

inductive Order where
  | new
  | rep
  | stale
  deriving DecidableEq, Repr

/-- `lt_cmd_fp_same`: two 24-bit fingerprints name the same command. When one side has bits 8..23 all
    zero (a pair saved by firmware up to 0.11.x) only the low byte counts. -/
def fpSame (a b : Nat) : Bool :=
  if a / 256 = 0 ∨ b / 256 = 0 then a % 256 == b % 256 else a % 16777216 == b % 16777216

/-- Serial distance: how many steps forward from `a` to `b` on the ring of the values 1..255. -/
def dist (a b : Nat) : Nat := (b + 255 - a) % 255

/-- The longest distance that still counts as newer. -/
def WINDOW : Nat := 127

/-- `lt_cmd_order(last_seq, last_fp, seq, fp)`. -/
def cmdOrder (lastSeq lastFp seq fp : Nat) : Order :=
  if seq = 0 then .stale
  else if lastSeq = 0 then .new
  else if dist lastSeq seq = 0 then (if fpSame fp lastFp then .rep else .stale)
  else if dist lastSeq seq ≤ 127 then .new
  else .stale

/-- `b` is newer than `a`: 1 to 127 steps ahead. -/
def Newer (a b : Nat) : Prop := 1 ≤ dist a b ∧ dist a b ≤ 127

/-! ### The fingerprint relation -/

theorem fpSame_refl (a : Nat) : fpSame a a = true := by
  unfold fpSame; split <;> simp

theorem fpSame_comm (a b : Nat) : fpSame a b = fpSame b a := by
  unfold fpSame
  by_cases h : a / 256 = 0 ∨ b / 256 = 0
  · rw [ite_eq_left h, ite_eq_left (Or.symm h)]; exact Bool.beq_comm
  · rw [ite_eq_right h, ite_eq_right (fun h' => h (Or.symm h'))]; exact Bool.beq_comm

/-- The relation is not transitive: a pair saved by 0.11.x (low byte only) matches two commands that
    differ in bytes 44 and 45. This is the old 1-in-256 limit, and it ends with the first command a
    0.12.0 tag executes (it then stores all 24 bits). -/
theorem fpSame_not_transitive :
    fpSame 3412651 171 = true ∧ fpSame 171 5640875 = true ∧ fpSame 3412651 5640875 = false := by
  decide

/-! ### What `cmdOrder` returns -/

theorem order_new_of {l lf s f : Nat} (hs : s ≠ 0) (h : l = 0 ∨ Newer l s) :
    cmdOrder l lf s f = .new := by
  unfold cmdOrder
  rw [ite_eq_right hs]
  by_cases hl : l = 0
  · rw [ite_eq_left hl]
  · rw [ite_eq_right hl]
    have h' := h.resolve_left hl
    unfold Newer at h'
    rw [ite_eq_right (by omega), ite_eq_left h'.2]

theorem order_new_elim {l lf s f : Nat} (h : cmdOrder l lf s f = .new) :
    s ≠ 0 ∧ (l = 0 ∨ Newer l s) := by
  unfold cmdOrder at h
  by_cases hs : s = 0
  · rw [ite_eq_left hs] at h; cases h
  · rw [ite_eq_right hs] at h
    refine ⟨hs, ?_⟩
    by_cases hl : l = 0
    · exact Or.inl hl
    · rw [ite_eq_right hl] at h
      by_cases h0 : dist l s = 0
      · rw [ite_eq_left h0] at h; split at h <;> cases h
      · rw [ite_eq_right h0] at h
        by_cases h1 : dist l s ≤ 127
        · exact Or.inr ⟨by omega, h1⟩
        · rw [ite_eq_right h1] at h; cases h

theorem order_rep_of {l lf s f : Nat} (hs : s ≠ 0) (hl : l ≠ 0) (hd : dist l s = 0)
    (hf : fpSame f lf = true) : cmdOrder l lf s f = .rep := by
  unfold cmdOrder
  rw [ite_eq_right hs, ite_eq_right hl, ite_eq_left hd, ite_eq_left hf]

theorem order_rep_elim {l lf s f : Nat} (h : cmdOrder l lf s f = .rep) :
    s ≠ 0 ∧ l ≠ 0 ∧ dist l s = 0 ∧ fpSame f lf = true := by
  unfold cmdOrder at h
  by_cases hs : s = 0
  · rw [ite_eq_left hs] at h; cases h
  · rw [ite_eq_right hs] at h
    by_cases hl : l = 0
    · rw [ite_eq_left hl] at h; cases h
    · rw [ite_eq_right hl] at h
      by_cases h0 : dist l s = 0
      · rw [ite_eq_left h0] at h
        by_cases hf : fpSame f lf = true
        · exact ⟨hs, hl, h0, hf⟩
        · rw [ite_eq_right hf] at h; cases h
      · rw [ite_eq_right h0] at h; split at h <;> cases h

theorem order_stale_of_far {l lf s f : Nat} (hl : l ≠ 0) (hd : 128 ≤ dist l s) :
    cmdOrder l lf s f = .stale := by
  unfold cmdOrder
  by_cases hs : s = 0
  · rw [ite_eq_left hs]
  · rw [ite_eq_right hs, ite_eq_right hl, ite_eq_right (by omega), ite_eq_right (by omega)]

theorem order_stale_of_other_fp {l lf s f : Nat} (hl : l ≠ 0) (hd : dist l s = 0)
    (hf : fpSame f lf = false) : cmdOrder l lf s f = .stale := by
  unfold cmdOrder
  by_cases hs : s = 0
  · rw [ite_eq_left hs]
  · rw [ite_eq_right hs, ite_eq_right hl, ite_eq_left hd, ite_eq_right (by simp [hf])]

/-- Number 0 is never a command. -/
theorem seq_zero_stale (l lf f : Nat) : cmdOrder l lf 0 f = .stale := by
  simp [cmdOrder]

/-- A tag that has run no command yet (or was unpaired) takes any number. -/
theorem first_command_new (s f lf : Nat) (hs : s ≠ 0) : cmdOrder 0 lf s f = .new :=
  order_new_of hs (Or.inl rfl)

/-- On valid numbers the two directions add up to a full turn. -/
theorem dist_opposite {a b : Nat} (ha1 : 1 ≤ a) (ha : a ≤ 255) (hb1 : 1 ≤ b) (hb : b ≤ 255) :
    (dist a b = 0 ∧ dist b a = 0 ∧ a = b) ∨ (dist a b + dist b a = 255 ∧ a ≠ b) := by
  unfold dist; omega

/-- Order is antisymmetric: when `b` is new after `a`, `a` is stale after `b`, whatever the
    fingerprints. So of two different numbers at most one direction ever executes. -/
theorem new_antisymm {a fa b fb : Nat} (ha1 : 1 ≤ a) (ha : a ≤ 255) (hb : b ≤ 255)
    (h : cmdOrder a fa b fb = .new) : cmdOrder b fb a fa = .stale := by
  obtain ⟨hb0, hn⟩ := order_new_elim h
  have hn' := hn.resolve_left (by omega)
  unfold Newer at hn'
  have := dist_opposite ha1 ha (by omega) hb
  exact order_stale_of_far hb0 (by omega)

/-- The number after `s`: 255 is followed by 1 (`nextSeq`, `% 255 + 1`). -/
def next (s : Nat) : Nat := s % 255 + 1

theorem next_valid (s : Nat) : 1 ≤ next s ∧ next s ≤ 255 := by
  unfold next; omega

/-- The wrap: after 255 comes 1, and 1 is newer than 255. -/
theorem wrap_255_to_1 (f g : Nat) :
    next 255 = 1 ∧ cmdOrder 255 f 1 g = .new ∧ cmdOrder 1 g 255 f = .stale := by
  refine ⟨rfl, ?_, ?_⟩
  · exact order_new_of (by omega) (Or.inr (by unfold Newer dist; omega))
  · exact order_stale_of_far (by omega) (by unfold dist; omega)

/-- The next number is always new, and the number before is always stale, across the wrap too. -/
theorem next_is_new (s f g : Nat) (h1 : 1 ≤ s) (h : s ≤ 255) :
    cmdOrder s f (next s) g = .new ∧ cmdOrder (next s) g s f = .stale := by
  have hv := next_valid s
  have hn : cmdOrder s f (next s) g = .new :=
    order_new_of (by omega) (Or.inr (by unfold Newer dist next; omega))
  exact ⟨hn, new_antisymm h1 h hv.2 hn⟩

/-- `k` steps after `x`. -/
def fwd (x k : Nat) : Nat := (x - 1 + k) % 255 + 1

/-- The window is exact. A command stays stale while the tag is 1 to 127 steps ahead of it. -/
theorem stale_within_window (x k f g : Nat) (hx1 : 1 ≤ x) (hx : x ≤ 255) (hk1 : 1 ≤ k) (hk : k ≤ 127) :
    cmdOrder (fwd x k) g x f = .stale :=
  order_stale_of_far (by unfold fwd; omega) (by unfold dist fwd; omega)

/-- The stated limit (PROTOCOL.md 3): once the tag is 128 steps ahead, the old number looks new again.
    More than 127 numbers used up within the 48 h an entry can live break the order. -/
theorem old_looks_new_after_128 (x f g : Nat) (hx1 : 1 ≤ x) (hx : x ≤ 255) :
    cmdOrder (fwd x 128) g x f = .new :=
  order_new_of (by omega) (Or.inr (by unfold Newer dist fwd; omega))

/-! ### The tag over a trace of commands -/

structure Cmd where
  seq : Nat
  fp : Nat
  deriving DecidableEq, Repr

/-- The tag's persisted pair (`last_cmd_seq`, `last_cmd_fp` with its two extension bytes) and a ghost
    counter: the serial distance the pair has moved so far. No code reads `adv`. -/
structure Tag where
  last : Nat
  fp : Nat
  adv : Nat
  deriving DecidableEq, Repr

/-- A command reaches the tag (`take_command`, `apply_command`): only a new one executes and replaces
    the pair. A repeat and a stale command leave the pair alone. -/
def Tag.take (t : Tag) (c : Cmd) : Tag :=
  if cmdOrder t.last t.fp c.seq c.fp = .new then
    { last := c.seq, fp := c.fp, adv := t.adv + (if t.last = 0 then 0 else dist t.last c.seq) }
  else t

def run (t : Tag) (cs : List Cmd) : Tag := cs.foldl Tag.take t

/-- The commands the tag executes, in order, when `cs` reach it one after the other. -/
def execs : Tag → List Cmd → List Cmd
  | _, [] => []
  | t, c :: cs =>
    if cmdOrder t.last t.fp c.seq c.fp = .new then c :: execs (t.take c) cs else execs (t.take c) cs

theorem take_not_new {t : Tag} {c : Cmd} (h : cmdOrder t.last t.fp c.seq c.fp ≠ .new) : t.take c = t := by
  unfold Tag.take; rw [ite_eq_right h]

/-- A repeat never executes and changes nothing. -/
theorem repeat_changes_nothing (t : Tag) (c : Cmd) (h : cmdOrder t.last t.fp c.seq c.fp = .rep) :
    t.take c = t ∧ execs t [c] = [] := by
  have hn : cmdOrder t.last t.fp c.seq c.fp ≠ .new := by rw [h]; decide
  exact ⟨take_not_new hn, by simp [execs, hn]⟩

/-- A stale command never executes and changes nothing. -/
theorem stale_changes_nothing (t : Tag) (c : Cmd) (h : cmdOrder t.last t.fp c.seq c.fp = .stale) :
    t.take c = t ∧ execs t [c] = [] := by
  have hn : cmdOrder t.last t.fp c.seq c.fp ≠ .new := by rw [h]; decide
  exact ⟨take_not_new hn, by simp [execs, hn]⟩

/-- Right after a command ran, the same command again is a repeat. -/
theorem executed_then_repeat (t : Tag) (c : Cmd) (h : cmdOrder t.last t.fp c.seq c.fp = .new) :
    cmdOrder (t.take c).last (t.take c).fp c.seq c.fp = .rep := by
  have hs := (order_new_elim h).1
  have h1 : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left h]
  have h2 : (t.take c).fp = c.fp := by unfold Tag.take; rw [ite_eq_left h]
  rw [h1, h2]
  exact order_rep_of hs hs (by unfold dist; omega) (fpSame_refl _)

/-- Repeats are idempotent: delivering a command twice in a row leaves the tag as after the first. -/
theorem take_idempotent (t : Tag) (c : Cmd) : (t.take c).take c = t.take c := by
  by_cases h : cmdOrder t.last t.fp c.seq c.fp = .new
  · have hr := executed_then_repeat t c h
    exact take_not_new (by rw [hr]; decide)
  · rw [take_not_new h]; exact take_not_new h

/-- Any number of copies of the command that just ran execute nothing. -/
theorem copies_execute_nothing (t : Tag) (c : Cmd) (k : Nat) :
    execs (t.take c) (List.replicate k c) = [] := by
  induction k with
  | zero => rfl
  | succ k ih =>
    have hn : cmdOrder (t.take c).last (t.take c).fp c.seq c.fp ≠ .new := by
      by_cases h : cmdOrder t.last t.fp c.seq c.fp = .new
      · rw [executed_then_repeat t c h]; decide
      · rw [take_not_new h]; exact h
    simp only [List.replicate_succ, execs, ite_eq_right hn, take_idempotent]
    exact ih

theorem take_adv_le (t : Tag) (c : Cmd) : t.adv ≤ (t.take c).adv := by
  unfold Tag.take; split
  · show t.adv ≤ t.adv + _; omega
  · exact Nat.le_refl _

theorem run_adv_le : ∀ (cs : List Cmd) (t : Tag), t.adv ≤ (run t cs).adv := by
  intro cs
  induction cs with
  | nil => intro t; exact Nat.le_refl _
  | cons c cs ih =>
    intro t
    exact Nat.le_trans (take_adv_le t c) (ih (t.take c))

theorem run_cons (t : Tag) (c : Cmd) (cs : List Cmd) : run t (c :: cs) = run (t.take c) cs := rfl

/-- Every executed command is one of the delivered ones and has a number other than 0. -/
theorem execs_mem : ∀ (cs : List Cmd) (t : Tag) (b : Cmd), b ∈ execs t cs → b ∈ cs ∧ b.seq ≠ 0 := by
  intro cs
  induction cs with
  | nil => intro t b hb; simp [execs] at hb
  | cons c cs ih =>
    intro t b hb
    by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
    · simp only [execs, ite_eq_left hn, List.mem_cons] at hb
      rcases hb with hb | hb
      · subst hb; exact ⟨List.mem_cons_self .., (order_new_elim hn).1⟩
      · exact ⟨List.mem_cons_of_mem _ (ih _ b hb).1, (ih _ b hb).2⟩
    · simp only [execs, ite_eq_right hn] at hb
      exact ⟨List.mem_cons_of_mem _ (ih _ b hb).1, (ih _ b hb).2⟩

/-- The tag executes a command only when its number is newer than the pair it holds. -/
theorem executes_only_newer (t : Tag) (c : Cmd) (h : c ∈ execs t [c]) :
    c.seq ≠ 0 ∧ (t.last = 0 ∨ Newer t.last c.seq) := by
  by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
  · exact order_new_elim hn
  · simp [execs, hn] at h

/-- Every command executed from a tag whose pair is set lies ahead of that pair by at most the distance
    the pair moved during the trace. -/
theorem execs_dist : ∀ (cs : List Cmd) (t : Tag), 1 ≤ t.last → t.last ≤ 255 → (∀ c ∈ cs, c.seq ≤ 255) →
    (run t cs).adv - t.adv ≤ 127 →
    ∀ b ∈ execs t cs, 1 ≤ dist t.last b.seq ∧ dist t.last b.seq ≤ (run t cs).adv - t.adv := by
  intro cs
  induction cs with
  | nil => intro t _ _ _ _ b hb; simp [execs] at hb
  | cons c cs ih =>
    intro t hl1 hl hcs hadv b hb
    have hc : c.seq ≤ 255 := hcs c (List.mem_cons_self ..)
    have hcs' : ∀ c' ∈ cs, c'.seq ≤ 255 := fun c' h => hcs c' (List.mem_cons_of_mem _ h)
    rw [run_cons] at hadv ⊢
    by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
    · obtain ⟨hs, hd⟩ := order_new_elim hn
      have hd' := hd.resolve_left (by omega)
      unfold Newer at hd'
      have hlast : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left hn]
      have hadv' : (t.take c).adv = t.adv + dist t.last c.seq := by
        unfold Tag.take; rw [ite_eq_left hn]; simp only; rw [ite_eq_right (by omega)]
      have hmono := run_adv_le cs (t.take c)
      simp only [execs, ite_eq_left hn, List.mem_cons] at hb
      rcases hb with hb | hb
      · subst hb; omega
      · have hbs : b.seq ≤ 255 := hcs' b (execs_mem cs _ b hb).1
        have := ih (t.take c) (by rw [hlast]; omega) (by rw [hlast]; exact hc) hcs' (by omega) b hb
        rw [hlast] at this
        unfold dist at this hd' hadv' ⊢
        omega
    · simp only [execs, ite_eq_right hn] at hb
      rw [take_not_new hn] at hb hadv ⊢
      exact ih t hl1 hl hcs' hadv b hb

theorem pairwise_imp_mem {α : Type} {R S : α → α → Prop} : ∀ {l : List α}, l.Pairwise R →
    (∀ a b, a ∈ l → b ∈ l → R a b → S a b) → l.Pairwise S := by
  intro l
  induction l with
  | nil => intro _ _; exact List.Pairwise.nil
  | cons x xs ih =>
    intro h H
    rw [List.pairwise_cons] at h ⊢
    exact ⟨fun b hb => H x b (List.mem_cons_self ..) (List.mem_cons_of_mem _ hb) (h.1 b hb),
      ih h.2 (fun a b ha hb => H a b (List.mem_cons_of_mem _ ha) (List.mem_cons_of_mem _ hb))⟩

/-- Theorem C1 (the executed sequence is strictly increasing). Take any tag, any list of commands
    reaching it in any order, with repeats and old copies. While the pair moves at most 127 steps in
    all, every executed command is newer than every command executed before it: 1 to 127 steps ahead. -/
theorem execs_increasing : ∀ (cs : List Cmd) (t : Tag), t.last ≤ 255 → (∀ c ∈ cs, c.seq ≤ 255) →
    (run t cs).adv - t.adv ≤ 127 → (execs t cs).Pairwise (fun a b => Newer a.seq b.seq) := by
  intro cs
  induction cs with
  | nil => intro t _ _ _; exact List.Pairwise.nil
  | cons c cs ih =>
    intro t hl hcs hadv
    have hc : c.seq ≤ 255 := hcs c (List.mem_cons_self ..)
    have hcs' : ∀ c' ∈ cs, c'.seq ≤ 255 := fun c' h => hcs c' (List.mem_cons_of_mem _ h)
    rw [run_cons] at hadv
    have hstep := take_adv_le t c
    by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
    · have hs := (order_new_elim hn).1
      have hlast : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left hn]
      simp only [execs, ite_eq_left hn]
      rw [List.pairwise_cons]
      refine ⟨fun b hb => ?_, ih (t.take c) (by rw [hlast]; exact hc) hcs' (by omega)⟩
      have := execs_dist cs (t.take c) (by rw [hlast]; omega) (by rw [hlast]; exact hc) hcs' (by omega) b hb
      rw [hlast] at this
      unfold Newer; omega
    · simp only [execs, ite_eq_right hn]
      rw [take_not_new hn] at hadv ⊢
      exact ih t hl hcs' hadv

/-- Theorem C2 (no command executes twice). Inside the window no number is executed twice, so no
    command is, whatever the fingerprints. -/
theorem no_command_twice (cs : List Cmd) (t : Tag) (hl : t.last ≤ 255) (hcs : ∀ c ∈ cs, c.seq ≤ 255)
    (hadv : (run t cs).adv - t.adv ≤ 127) : (execs t cs).Pairwise (fun a b => a.seq ≠ b.seq) :=
  (execs_increasing cs t hl hcs hadv).imp (fun {a b} h heq => by
    unfold Newer dist at h; rw [heq] at h; omega)

/-- Theorem C3 (never an older command after a newer one). For any two executed commands, the earlier
    one would be stale for a tag that holds the later one. -/
theorem never_older_after_newer (cs : List Cmd) (t : Tag) (hl : t.last ≤ 255)
    (hcs : ∀ c ∈ cs, c.seq ≤ 255) (hadv : (run t cs).adv - t.adv ≤ 127) :
    (execs t cs).Pairwise (fun a b => cmdOrder b.seq b.fp a.seq a.fp = .stale) := by
  refine pairwise_imp_mem (execs_increasing cs t hl hcs hadv) ?_
  intro a b ha hb h
  obtain ⟨ha1, ha0⟩ := execs_mem cs t a ha
  obtain ⟨hb1, hb0⟩ := execs_mem cs t b hb
  have := dist_opposite (a := a.seq) (b := b.seq) (by omega) (hcs a ha1) (by omega) (hcs b hb1)
  unfold Newer at h
  exact order_stale_of_far hb0 (by omega)

/-- Theorem C4 (a command the tag is past never runs). Let `x` be a number the tag's pair is at or
    ahead of by `dist x t.last` steps: a command that already ran, or one that was replaced by a newer
    one that ran. While that distance plus the further movement of the pair stays within 127, no command
    with number `x` executes, in any order of delivery and with any fingerprint. -/
theorem behind_never_runs : ∀ (cs : List Cmd) (t : Tag) (x : Nat), 1 ≤ t.last → t.last ≤ 255 →
    1 ≤ x → x ≤ 255 → (∀ c ∈ cs, c.seq ≤ 255) →
    dist x t.last + ((run t cs).adv - t.adv) ≤ 127 → ∀ b ∈ execs t cs, b.seq ≠ x := by
  intro cs
  induction cs with
  | nil => intro t x _ _ _ _ _ _ b hb; simp [execs] at hb
  | cons c cs ih =>
    intro t x hl1 hl hx1 hx hcs hadv b hb
    have hc : c.seq ≤ 255 := hcs c (List.mem_cons_self ..)
    have hcs' : ∀ c' ∈ cs, c'.seq ≤ 255 := fun c' h => hcs c' (List.mem_cons_of_mem _ h)
    rw [run_cons] at hadv
    by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
    · obtain ⟨hs, hd⟩ := order_new_elim hn
      have hd' := hd.resolve_left (by omega)
      unfold Newer at hd'
      have hlast : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left hn]
      have hadv' : (t.take c).adv = t.adv + dist t.last c.seq := by
        unfold Tag.take; rw [ite_eq_left hn]; simp only; rw [ite_eq_right (by omega)]
      have hmono := run_adv_le cs (t.take c)
      simp only [execs, ite_eq_left hn, List.mem_cons] at hb
      rcases hb with hb | hb
      · subst hb
        intro heq
        have := dist_opposite hx1 hx hl1 hl
        rw [heq] at hd'
        omega
      · refine ih (t.take c) x (by rw [hlast]; omega) (by rw [hlast]; exact hc) hx1 hx hcs' ?_ b hb
        rw [hlast]
        unfold dist at hd' hadv' hadv ⊢
        omega
    · simp only [execs, ite_eq_right hn] at hb
      rw [take_not_new hn] at hb hadv
      exact ih t x hl1 hl hx1 hx hcs' hadv b hb

/-- Theorem C5: a command that ran does not run again, however many copies arrive and whatever arrives
    in between, while the pair moves at most 127 steps after it. -/
theorem executed_never_again (t : Tag) (c : Cmd) (cs : List Cmd) (hc : c.seq ≤ 255)
    (hn : cmdOrder t.last t.fp c.seq c.fp = .new) (hcs : ∀ c' ∈ cs, c'.seq ≤ 255)
    (hadv : (run (t.take c) cs).adv - (t.take c).adv ≤ 127) :
    ∀ b ∈ execs (t.take c) cs, b.seq ≠ c.seq := by
  have hs := (order_new_elim hn).1
  have hlast : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left hn]
  refine behind_never_runs cs (t.take c) c.seq (by rw [hlast]; omega) (by rw [hlast]; exact hc)
    (by omega) hc hcs ?_
  rw [hlast]; unfold dist; omega

/-- A local action (the console's `track`, 0.12.0) runs an opcode without touching the pair. -/
def Tag.console (t : Tag) : Tag := t

/-- The limit, as a trace. Command X (number 1) runs; two more commands move the pair 128 steps; the
    old entry of X arrives again and runs a second time. With 127 steps it stays stale. -/
theorem limit_trace :
    execs ⟨0, 0, 0⟩ [⟨1, 10⟩, ⟨128, 20⟩, ⟨129, 30⟩, ⟨1, 10⟩] = [⟨1, 10⟩, ⟨128, 20⟩, ⟨129, 30⟩, ⟨1, 10⟩] ∧
    (run ⟨0, 0, 0⟩ [⟨1, 10⟩, ⟨128, 20⟩, ⟨129, 30⟩]).adv = 128 ∧
    execs ⟨0, 0, 0⟩ [⟨1, 10⟩, ⟨128, 20⟩, ⟨1, 10⟩] = [⟨1, 10⟩, ⟨128, 20⟩] := by decide

/-! ### Firmware up to 0.11.x: one remembered pair, no order -/

/-- The old rule: the same number and low byte is a repeat, any other pair is new. -/
def cmdOrderOld (lastSeq lastFp seq fp : Nat) : Order :=
  if lastSeq ≠ 0 ∧ seq = lastSeq ∧ fp % 256 = lastFp % 256 then .rep else .new

def execsOld : Nat × Nat → List Cmd → List Cmd
  | _, [] => []
  | p, c :: cs =>
    if cmdOrderOld p.1 p.2 c.seq c.fp = .new then c :: execsOld (c.seq, c.fp) cs else execsOld p cs

/-- "A, B, late A" (review F1). Under the old rule the replaced command A runs again after B. Under
    the order rule the late copy is stale. -/
theorem old_rule_runs_stale_command :
    execsOld (0, 0) [⟨5, 50⟩, ⟨6, 60⟩, ⟨5, 50⟩] = [⟨5, 50⟩, ⟨6, 60⟩, ⟨5, 50⟩] ∧
    execs ⟨0, 0, 0⟩ [⟨5, 50⟩, ⟨6, 60⟩, ⟨5, 50⟩] = [⟨5, 50⟩, ⟨6, 60⟩] := by decide

/-- "Replaced before it ran": B (number 23) arrives first, the replaced A (22) later. The old rule
    runs A after its replacement. -/
theorem old_rule_runs_replaced_command :
    execsOld (21, 1) [⟨23, 3⟩, ⟨22, 2⟩] = [⟨23, 3⟩, ⟨22, 2⟩] ∧
    execs ⟨21, 1, 0⟩ [⟨23, 3⟩, ⟨22, 2⟩] = [⟨23, 3⟩] := by decide

/-! ### The app's side: the number of a new command -/

/-- `seqNewer`: the newer of two numbers; 0 is unknown; the first when equal. -/
def seqNewer (a b : Nat) : Nat :=
  if a = 0 then b else if b = 0 then a else if dist b a ≤ 127 then a else b

/-- `nextSeq`: one after the newer of the tag's number (its newest report) and the app's own last. -/
def nextSeq (tagSeq ownSeq : Nat) : Nat := next (seqNewer tagSeq ownSeq)

theorem nextSeq_valid (tagSeq ownSeq : Nat) : 1 ≤ nextSeq tagSeq ownSeq ∧ nextSeq tagSeq ownSeq ≤ 255 :=
  next_valid _

/-- Theorem C6: the picked number is new for a tag that holds `tagSeq`, unless the app's own last
    number is exactly 127 ahead of the tag (127 commands queued that the tag never ran: the limit). -/
theorem nextSeq_new_for_tag (tagSeq ownSeq f g : Nat) (ht : tagSeq ≤ 255) (ho : ownSeq ≤ 255)
    (hlim : ownSeq = 0 ∨ dist tagSeq ownSeq ≠ 127) :
    cmdOrder tagSeq f (nextSeq tagSeq ownSeq) g = .new := by
  have hv := nextSeq_valid tagSeq ownSeq
  refine order_new_of (by omega) ?_
  by_cases ht0 : tagSeq = 0
  · exact Or.inl ht0
  · refine Or.inr ?_
    unfold Newer nextSeq next seqNewer
    rw [ite_eq_right ht0]
    by_cases ho0 : ownSeq = 0
    · rw [ite_eq_left ho0]; unfold dist; omega
    · rw [ite_eq_right ho0]
      have hlim' := hlim.resolve_left ho0
      unfold dist at hlim' ⊢
      split <;> omega

/-- Theorem C7: a replacement gets a number that is new after the app's own last one (the command it
    replaces), unless the tag is exactly 127 ahead of it. -/
theorem nextSeq_new_for_own (tagSeq ownSeq f g : Nat) (ht : tagSeq ≤ 255) (ho1 : 1 ≤ ownSeq)
    (ho : ownSeq ≤ 255) (hlim : tagSeq = 0 ∨ dist ownSeq tagSeq ≠ 127) :
    cmdOrder ownSeq f (nextSeq tagSeq ownSeq) g = .new := by
  have hv := nextSeq_valid tagSeq ownSeq
  refine order_new_of (by omega) (Or.inr ?_)
  unfold Newer nextSeq next seqNewer
  by_cases ht0 : tagSeq = 0
  · rw [ite_eq_left ht0]; unfold dist; omega
  · rw [ite_eq_right ht0, ite_eq_right (by omega)]
    have hlim' := hlim.resolve_left ht0
    unfold dist at hlim' ⊢
    split <;> omega

/-- The limit of the pick rule: with the app's own number 127 ahead of the tag, the next one is 128
    ahead and the tag drops it. -/
theorem nextSeq_limit : nextSeq 1 128 = 129 ∧ cmdOrder 1 0 (nextSeq 1 128) 0 = .stale := by decide

/-! ### The app's side: what a report says about a pending command -/

inductive Verdict where
  | confirmed
  | superseded
  | none
  deriving DecidableEq, Repr

/-- `decide` of cmdorder.js / `QuietPlan.decide`: report `n` shows the pair (`cmdSeq`, `cmdFp`);
    `newest`: it is the newest report the app has. CMD_ACK is not an input. -/
def appDecide (pendSeq pendFp queuedAtN n : Nat) (newest : Bool) (cmdSeq cmdFp : Nat) : Verdict :=
  if ¬ queuedAtN < n then .none
  else if cmdSeq = pendSeq ∧ fpSame cmdFp pendFp = true then .confirmed
  else if newest = true ∧ cmdSeq ≠ 0 ∧ dist pendSeq cmdSeq ≤ 127 then .superseded
  else .none

/-- Confirmed means the report, sent after the command was queued, shows the command's own pair. -/
theorem confirmed_shows_pair {ps pf q n : Nat} {nw : Bool} {cs cf : Nat}
    (h : appDecide ps pf q n nw cs cf = .confirmed) : q < n ∧ cs = ps ∧ fpSame cf pf = true := by
  unfold appDecide at h
  by_cases h1 : ¬ q < n
  · rw [ite_eq_left h1] at h; cases h
  · rw [ite_eq_right h1] at h
    by_cases h2 : cs = ps ∧ fpSame cf pf = true
    · exact ⟨by omega, h2.1, h2.2⟩
    · rw [ite_eq_right h2] at h; split at h <;> cases h

/-- The pair a tag shows after a trace is the pair it started with, or that of a command it executed
    during the trace. Nothing else sets it. -/
theorem pair_is_last_executed : ∀ (cs : List Cmd) (t : Tag),
    ((run t cs).last = t.last ∧ (run t cs).fp = t.fp) ∨
    ∃ c ∈ execs t cs, (run t cs).last = c.seq ∧ (run t cs).fp = c.fp := by
  intro cs
  induction cs with
  | nil => intro t; exact Or.inl ⟨rfl, rfl⟩
  | cons c cs ih =>
    intro t
    rw [run_cons]
    by_cases hn : cmdOrder t.last t.fp c.seq c.fp = .new
    · have h1 : (t.take c).last = c.seq := by unfold Tag.take; rw [ite_eq_left hn]
      have h2 : (t.take c).fp = c.fp := by unfold Tag.take; rw [ite_eq_left hn]
      simp only [execs, ite_eq_left hn]
      rcases ih (t.take c) with ⟨ha, hb⟩ | ⟨c', hc', hp⟩
      · exact Or.inr ⟨c, List.mem_cons_self .., by rw [ha, h1], by rw [hb, h2]⟩
      · exact Or.inr ⟨c', List.mem_cons_of_mem _ hc', hp⟩
    · simp only [execs, ite_eq_right hn]
      rw [take_not_new hn]
      exact ih t

/-- Theorem C11 (confirmed means executed): the app confirms on a report that shows the tag's pair after
    some trace. Then the tag executed, in that trace, a command with the pending command's number and a
    matching fingerprint, unless the tag held such a pair before the trace began (which the app rules out
    by counting only reports after the one the command was queued on). What is left to trust is that two
    commands do not share a number and a 24-bit fingerprint. CMD_ACK plays no part. -/
theorem confirmed_was_executed {ps pf q n : Nat} {nw : Bool} (t : Tag) (cs : List Cmd)
    (h : appDecide ps pf q n nw (run t cs).last (run t cs).fp = .confirmed) :
    (t.last = ps ∧ fpSame t.fp pf = true) ∨ ∃ c ∈ execs t cs, c.seq = ps ∧ fpSame c.fp pf = true := by
  obtain ⟨_, hs, hf⟩ := confirmed_shows_pair h
  rcases pair_is_last_executed cs t with ⟨ha, hb⟩ | ⟨c, hc, ha, hb⟩
  · exact Or.inl ⟨by rw [← ha]; exact hs, by rw [← hb]; exact hf⟩
  · exact Or.inr ⟨c, hc, by rw [← ha]; exact hs, by rw [← hb]; exact hf⟩

/-- Theorem C8: a command the app ends as superseded is stale for the tag whose pair the report shows. -/
theorem superseded_is_stale {ps pf q n : Nat} {nw : Bool} {cs cf : Nat} (hp1 : 1 ≤ ps) (hp : ps ≤ 255)
    (hc : cs ≤ 255) (h : appDecide ps pf q n nw cs cf = .superseded) :
    cmdOrder cs cf ps pf = .stale ∧ dist ps cs ≤ 127 := by
  unfold appDecide at h
  by_cases h1 : ¬ q < n
  · rw [ite_eq_left h1] at h; cases h
  · rw [ite_eq_right h1] at h
    by_cases h2 : cs = ps ∧ fpSame cf pf = true
    · rw [ite_eq_left h2] at h; cases h
    · rw [ite_eq_right h2] at h
      by_cases h3 : nw = true ∧ cs ≠ 0 ∧ dist ps cs ≤ 127
      · obtain ⟨_, hc0, hd⟩ := h3
        refine ⟨?_, hd⟩
        rcases dist_opposite hp1 hp (Nat.pos_of_ne_zero hc0) hc with ⟨_, hz, heq⟩ | ⟨hsum, _⟩
        · refine order_stale_of_other_fp hc0 hz ?_
          have hne : ¬ fpSame cf pf = true := fun hf => h2 ⟨heq.symm, hf⟩
          rw [fpSame_comm]
          simpa using hne
        · by_cases hz : dist cs ps = 0
          · have : dist ps cs = 255 := by omega
            omega
          · exact order_stale_of_far hc0 (by omega)
      · rw [ite_eq_right h3] at h; cases h

/-- Theorem C9 (superseded never runs): after the report that superseded it, the command does not
    execute, in any order of delivery, while the pair moves on inside the window. -/
theorem superseded_never_runs {ps pf q n : Nat} {nw : Bool} (t : Tag) (cs : List Cmd)
    (hp1 : 1 ≤ ps) (hp : ps ≤ 255) (hl1 : 1 ≤ t.last) (hl : t.last ≤ 255)
    (_h : appDecide ps pf q n nw t.last t.fp = .superseded) (hcs : ∀ c ∈ cs, c.seq ≤ 255)
    (hadv : dist ps t.last + ((run t cs).adv - t.adv) ≤ 127) :
    ∀ b ∈ execs t cs, b.seq ≠ ps :=
  behind_never_runs cs t ps hl1 hl hp1 hp hcs hadv

inductive SupAct where
  | requeue
  | unknown
  | told
  deriving DecidableEq, Repr

def SEEN_MAX : Nat := 64

/-- `supersededAction`: what the app does with a command that report `n` superseded. `seen`: the
    report counters above `queuedAtN` it saw while the command was pending. -/
def supersededAction (queuedAtN : Nat) (seen : List Nat) (n : Nat) (requeued : Bool) : SupAct :=
  if SEEN_MAX < n - queuedAtN then .unknown
  else if (List.range (n - queuedAtN - 1)).all (fun i => seen.contains (queuedAtN + 1 + i)) then
    (if requeued then .told else .requeue)
  else .unknown

/-- Theorem C10: the app queues a superseded command again by itself only when it saw every report
    between the one it was queued after and the one that superseded it, and only once. -/
theorem requeue_only_without_gap (q : Nat) (seen : List Nat) (n : Nat) (rq : Bool)
    (h : supersededAction q seen n rq = .requeue) :
    rq = false ∧ n - q ≤ 64 ∧ ∀ k, q < k → k < n → k ∈ seen := by
  unfold supersededAction SEEN_MAX at h
  by_cases h1 : 64 < n - q
  · rw [ite_eq_left h1] at h; cases h
  · rw [ite_eq_right h1] at h
    by_cases h2 : (List.range (n - q - 1)).all (fun i => seen.contains (q + 1 + i)) = true
    · rw [ite_eq_left h2] at h
      refine ⟨?_, by omega, ?_⟩
      · cases rq
        · rfl
        · simp at h
      · intro k hk1 hk2
        rw [List.all_eq_true] at h2
        have := h2 (k - q - 1) (List.mem_range.mpr (by omega))
        have hk : q + 1 + (k - q - 1) = k := by omega
        rw [hk] at this
        simpa using this
    · rw [ite_eq_right h2] at h; cases h

/-! ### Fingerprint bytes and old firmware -/

/-- `report_fp24`: the 24-bit fingerprint from byte 38 and bytes 44 and 45 of a report. -/
def reportFp (b38 b44 b45 : Nat) : Nat := b38 + 256 * (b44 + 256 * b45)

/-- `mayRunOlder` (QuietPlan.kt, cmdorder.js): the tag may still run a command older than its last one, so the
    app must not offer to send again. A report with a command shows it by its fingerprint: 8 bits up to 0.11.x.
    Without one the firmware version from USB decides, `(major, minor)`; unknown counts as old. -/
def mayRunOlder (firmware : Option (Nat × Nat)) (cmdSeq cmdFp : Nat) : Bool :=
  if cmdSeq ≠ 0 then cmdFp / 256 % 65536 == 0
  else match firmware with
    | some (major, minor) => major == 0 && decide (minor < 12)
    | none => true

end LibreTag.CmdOrder
