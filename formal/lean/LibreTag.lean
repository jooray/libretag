/-
  LibreTag LT2 / Quiet Mesh — Formal Protocol Specification & Safety Proofs (Lean 4)
  SPDX-License-Identifier: MIT

  Machine-checked proofs of core protocol invariants:
    1. Flood Minimality & Hard 24 h IDLE Budget (<= 8 floods in any rolling 86400 s window)
    2. Epistemic Schedule Soundness (negative counterexample on v0.16.3 + positive soundness of
       honest candidate UI and explicit ACK ANCHOR bit)
    3. Bridge Command Lifecycle Safety (P1.1 group-close, P1.2 retry dedupe, P1.3 done-claim proof,
       P1.4 direct command overhearing)
    4. Heltec Bounded-RAM Capacity & Priority-Eviction Preservation
-/

namespace LibreTag

/-! ## 1. Flood Minimality & Rolling 24 h IDLE Budget -/

def DAY_S : Nat := 86400
def IDLE_FLOOD_BUDGET : Nat := 8

/-- Prune timestamps older than 24 h relative to `now`. -/
def pruneWindow (now : Nat) (ts : List Nat) : List Nat :=
  ts.filter (fun t => now - t < DAY_S)

/-- Record an IDLE fallback flood only when the rolling 24 h window has room (< 8). -/
def tryIdleFlood (now : Nat) (ts : List Nat) : (Bool × List Nat) :=
  let active := pruneWindow now ts
  if active.length < IDLE_FLOOD_BUDGET then
    (true, now :: active)
  else
    (false, active)

/-- Theorem 1a (Hard IDLE Flood Budget):
    Every step of `tryIdleFlood` preserves the invariant `length <= 8` unconditionally,
    for ALL timestamps `now` and ALL prior histories `ts`. -/
theorem tryIdleFlood_respects_budget (now : Nat) (ts : List Nat)
    (h : ts.length ≤ IDLE_FLOOD_BUDGET) :
    (tryIdleFlood now ts).2.length ≤ IDLE_FLOOD_BUDGET := by
  simp only [tryIdleFlood]
  split
  · rename_i hlt
    simp only [List.length_cons]
    omega
  · rename_i hge
    simp only []
    have hfilt : (pruneWindow now ts).length ≤ ts.length := List.length_filter_le _ _
    omega

/-- Multi-step flood budget: across ANY arbitrary sequence of wake-up timestamps,
    the rolling 24 h IDLE flood list never exceeds 8 entries. -/
def runIdleFloodAttempts (nows : List Nat) (ts : List Nat) : List Nat :=
  nows.foldl (fun acc now => (tryIdleFlood now acc).2) ts

theorem runIdleFloodAttempts_budget (nows : List Nat) (ts : List Nat)
    (h : ts.length ≤ IDLE_FLOOD_BUDGET) :
    (runIdleFloodAttempts nows ts).length ≤ IDLE_FLOOD_BUDGET := by
  induction nows generalizing ts with
  | nil => exact h
  | cons now rest ih =>
    simp only [runIdleFloodAttempts, List.foldl_cons]
    exact ih (tryIdleFlood now ts).2 (tryIdleFlood_respects_budget now ts h)

/-- Steady-state NEAR wakeup decision: when link is NEAR, stationary (`moved = false`),
    within hold (`holdOut = false`), and no emergency event (`isEvent = false`),
    the tag emits copy 9 (zero-hop hello) and 0 floods. -/
inductive LinkMode where | FAR | NEAR | ROUTED deriving DecidableEq, Repr

structure SteadyTag where
  link : LinkMode
  floods : Nat
  deriving DecidableEq, Repr

def steadyNearWakeup (s : SteadyTag) (moved holdOut isEvent ackArrived : Bool) : SteadyTag :=
  let mustFlood := isEvent || holdOut || (s.link == LinkMode.FAR && moved)
  if s.link == LinkMode.NEAR && !mustFlood then
    -- Copy 9 hello only; if ACK arrives, stays NEAR with 0 floods
    { s with link := if ackArrived then LinkMode.NEAR else s.link }
  else
    { s with floods := s.floods + 1 }

/-- Theorem 1b (Steady-State NEAR Zero Floods):
    Over ANY number `k` of steady-state NEAR wake-ups (stationary, within hold, no emergency event),
    total MeshCore floods remain strictly 0. -/
def runSteadyNear (k : Nat) (s : SteadyTag) : SteadyTag :=
  match k with
  | 0 => s
  | k' + 1 => runSteadyNear k' (steadyNearWakeup s false false false true)

theorem steady_near_zero_floods (k : Nat) :
    (runSteadyNear k { link := LinkMode.NEAR, floods := 0 }).floods = 0 := by
  induction k with
  | zero => rfl
  | succ k' ih =>
    simp only [runSteadyNear, steadyNearWakeup]
    exact ih


/-! ## 2. Epistemic Schedule Soundness (v0.16.3 Counterexample vs Improved Protocol) -/

structure TagAnchorState where
  anchor : Nat
  prev : Option Nat
  prevSlotsLeft : Nat
  deriving DecidableEq, Repr

def TagAnchorState.isActive (t : TagAnchorState) (g : Nat) : Prop :=
  t.anchor = g ∨ (t.prev = some g ∧ t.prevSlotsLeft > 0)

structure AppAnchorState where
  a : Option Nat
  cands : List Nat
  known : Bool
  deriving DecidableEq, Repr

/-- v0.16.3 UI schedule display: shows `a` whenever `known = true` (ignoring non-empty `cands`!). -/
def AppAnchorState.showsV0163 (app : AppAnchorState) : Option Nat :=
  if app.known then app.a else none

/-- Improved UI schedule display (`honest_candidates_ui`): only claims exact single-grid
    knowledge when `known = true` AND there are no unconfirmed candidate grids (`cands = []`). -/
def AppAnchorState.showsHonest (app : AppAnchorState) : Option Nat :=
  if app.known && app.cands.isEmpty then app.a else none

/-- Live ACK step with `reanchor` flag:
    - In v0.16.3, `reanchor` is always `true`.
    - In `improved-v2-anchor-bit` (PROTOCOL.md 3.3, firmware 0.10.7+), wire bit 6 (`KEEP_ANCHOR = 0x40`)
      uses inverted polarity for backward compatibility (`1 = keep existing anchor / reanchor = false`,
      `0 = legacy re-anchor / reanchor = true`), set to `KEEP_ANCHOR = 1` on routine hellos. -/
def stepLiveAck (t : TagAnchorState) (app : AppAnchorState) (n : Nat)
    (reanchor ackDelivered : Bool) : (TagAnchorState × AppAnchorState) :=
  let t' :=
    if reanchor && ackDelivered then
      { anchor := n, prev := none, prevSlotsLeft := 0 }
    else
      t
  let app' :=
    if reanchor then
      if app.cands.length ≥ 2 then
        { app with known := false }
      else
        { app with cands := app.cands ++ [n] }
    else
      app
  (t', app')

/-- Theorem 2a (Machine-Checked Counterexample on Current v0.16.3):
    Starting from a 100% synchronized state (tag & app both on grid 10), a single NORMAL happy-path
    live ACK for hello `n = 11` (`reanchor = true, ackDelivered = true`) produces a state where
    v0.16.3 claims exact schedule on grid 10 (`showsV0163 = some 10`), yet grid 10 is DEAD on the tag! -/
theorem v0163_happy_path_epistemic_violation :
    let t0 : TagAnchorState := { anchor := 10, prev := none, prevSlotsLeft := 0 }
    let a0 : AppAnchorState := { a := some 10, cands := [], known := true }
    let (t1, a1) := stepLiveAck t0 a0 11 true true
    a1.showsV0163 = some 10 ∧ ¬ t1.isActive 10 := by
  simp [stepLiveAck, AppAnchorState.showsV0163, TagAnchorState.isActive]

/-- Epistemic Schedule Soundness predicate:
    Whenever `showsHonest = some g`, grid `g` MUST be actively listened on by the tag. -/
def EpistemicSound (t : TagAnchorState) (app : AppAnchorState) : Prop :=
  ∀ g, app.showsHonest = some g → t.isActive g

/-- Theorem 2b (Soundness of Honest Candidates + Explicit ACK ANCHOR Bit):
    Starting from ANY epistemically sound state, `stepLiveAck` preserves `EpistemicSound`
    for ALL `n`, ALL `reanchor ∈ {false, true}`, and BOTH `ackDelivered ∈ {false, true}`!
    - When `reanchor = false` (routine hello): Tag anchor is UNCHANGED and App keeps exact known grid!
    - When `reanchor = true` (explicit re-anchor): App adds `n` to `cands`, so `showsHonest = none`
      until `SYNC` settles it (never displays a dead grid!). -/
theorem honest_live_ack_preserves_soundness
    (t : TagAnchorState) (app : AppAnchorState) (n : Nat) (reanchor ackDelivered : Bool)
    (hsound : EpistemicSound t app) :
    let (t', app') := stepLiveAck t app n reanchor ackDelivered
    EpistemicSound t' app' := by
  cases reanchor with
  | false =>
    simp only [stepLiveAck, Bool.false_and, Bool.false_eq_true, ↓reduceIte]
    exact hsound
  | true =>
    simp only [stepLiveAck, Bool.true_and, ↓reduceIte]
    intro g hg
    unfold AppAnchorState.showsHonest at hg
    split at hg
    · simp at hg
    · cases hc : app.cands <;> simp [hc] at hg

/-- Theorem 2c (Routine Hello with `reanchor = false` Keeps Exact Schedule Known!):
    Unlike hiding the schedule on every hello, `reanchor = false` keeps `showsHonest = some g`
    intact AND active on the tag with 0 candidate churn. -/
theorem routine_no_reanchor_keeps_exact_schedule
    (t : TagAnchorState) (app : AppAnchorState) (n g : Nat) (ackDelivered : Bool)
    (hknown : app.showsHonest = some g) (hact : t.isActive g) :
    let (t', app') := stepLiveAck t app n false ackDelivered
    app'.showsHonest = some g ∧ t'.isActive g := by
  simp [stepLiveAck, hknown, hact]


/-! ## 3. Bridge Command Lifecycle Safety (P1.1, P1.2, P1.3, P1.4) -/

structure BridgeEntry where
  evId : Nat
  group : Nat
  isTimed : Bool
  payloadId : Nat
  sent : Bool
  isOwner : Bool
  deriving DecidableEq, Repr

structure BridgeCore where
  mailbox : List BridgeEntry
  onAir : List Nat
  sendRefs : List Nat        -- groups that actually had a command transmitted
  doneGroups : List Nat
  locks : List Nat           -- report x tags heard on our radio
  untimedGroupYs : List (Nat × Nat)  -- (group, y) pairs of untimed entries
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

/-- P1.2: Transmit attempt records `onAir` and `sent = true` ONLY when `radioOk = true`. -/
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
    If `e.payloadId ∉ b.onAir` and the first TX fails (`radioOk = false`), the state `b` is
    completely unchanged, so a subsequent retry (`radioOk = true`) is GUARANTEED to transmit! -/
theorem failed_tx_preserves_retry (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    let (_, b1) := bridgeTryTx b e false
    (bridgeTryTx b1 e true).1 = true := by
  simp [bridgeTryTx, hfresh]

/-- P1.3: Done claim `(g, doneX, createdAt)` accepted ONLY if fresh (<= 30 s),
    `doneX ∈ b.locks` (local report evidence), and `(g, doneX) ∈ b.untimedGroupYs`. -/
def absDiff (a b : Nat) : Nat := if a ≥ b then a - b else b - a

def bridgeOnDoneClaim (b : BridgeCore) (now createdAt g doneX : Nat) : BridgeCore :=
  if absDiff now createdAt ≤ 30 && doneX ∈ b.locks && (g, doneX) ∈ b.untimedGroupYs then
    { b with
      doneGroups := g :: b.doneGroups
      mailbox := b.mailbox.filter (fun e => !(e.isTimed && e.group == g)) }
  else
    b

/-- Theorem 3c (P1.3 — Forged Done Claim Without Local Evidence Rejected):
    If `doneX` was NOT heard locally (`doneX ∉ b.locks`), a `done` claim has ZERO effect. -/
theorem forged_done_claim_rejected (b : BridgeCore) (now createdAt g doneX : Nat)
    (hunheard : doneX ∉ b.locks) :
    bridgeOnDoneClaim b now createdAt g doneX = b := by
  unfold bridgeOnDoneClaim
  have hfalse : decide (doneX ∈ b.locks) = false := decide_eq_false hunheard
  simp [hfalse]

/-- P1.4: Overhearing a 29 B command on air records `onAir` ONLY for flooded packets (`isDirect = false`). -/
def bridgeOverhearCmd (b : BridgeCore) (payloadId : Nat) (isDirect : Bool) : BridgeCore :=
  if isDirect then b else { b with onAir := payloadId :: b.onAir }

/-- Theorem 3d (P1.4 — Zero-Hop DIRECT Overhearing Never Cancels Bridge TX):
    Overhearing a DIRECT command packet leaves `b` unchanged, so `bridgeTryTx` still transmits! -/
theorem direct_overhear_never_cancels_tx (b : BridgeCore) (e : BridgeEntry)
    (hfresh : e.payloadId ∉ b.onAir) :
    let b1 := bridgeOverhearCmd b e.payloadId true
    (bridgeTryTx b1 e true).1 = true := by
  simp [bridgeOverhearCmd, bridgeTryTx, hfresh]


/-! ## 4. Heltec Bounded-RAM Capacity & Priority Eviction Preservation -/

def HELTEC_MB_CAP : Nat := 16

/-- Evict one entry from a full Heltec mailbox:
    priority eviction removes the first non-owner (spam) entry if one exists, else the oldest entry. -/
def evictOnePriority (mb : List BridgeEntry) : List BridgeEntry :=
  match mb with
  | [] => []
  | e :: rest =>
    if !e.isOwner then rest
    else
      if rest.any (fun x => !x.isOwner) then e :: evictOnePriority rest
      else rest

def heltecInsertPriority (mb : List BridgeEntry) (e : BridgeEntry) : List BridgeEntry :=
  if mb.length < HELTEC_MB_CAP then
    mb ++ [e]
  else
    evictOnePriority mb ++ [e]

theorem evictOnePriority_length (mb : List BridgeEntry) (hne : mb ≠ []) :
    (evictOnePriority mb).length = mb.length - 1 := by
  induction mb with
  | nil => contradiction
  | cons x xs ih =>
    unfold evictOnePriority
    cases hown : x.isOwner with
    | false => simp
    | true =>
      simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte]
      cases hany : xs.any (fun y => !y.isOwner) with
      | false => simp
      | true =>
        simp only [↓reduceIte, List.length_cons]
        have hxs : xs ≠ [] := by
          intro heq
          subst heq
          simp at hany
        have hlen := ih hxs
        have hpos : xs.length ≥ 1 := Nat.pos_of_ne_zero (by simp [hxs])
        omega

/-- Theorem 4a (Heltec Bounded Mailbox Cap):
    `heltecInsertPriority` ALWAYS preserves `mb.length ≤ HELTEC_MB_CAP` (16 entries). -/
theorem heltec_mb_cap_preserved (mb : List BridgeEntry) (e : BridgeEntry)
    (hcap : mb.length ≤ HELTEC_MB_CAP) :
    (heltecInsertPriority mb e).length ≤ HELTEC_MB_CAP := by
  unfold heltecInsertPriority
  split
  · rename_i hlt
    simp only [List.length_append, List.length_singleton]
    omega
  · rename_i hge
    have hne : mb ≠ [] := by
      intro heq
      subst heq
      simp [HELTEC_MB_CAP] at hge
    have hev := evictOnePriority_length mb hne
    have hpos : mb.length ≥ 1 := Nat.pos_of_ne_zero (by simp [hne])
    simp only [List.length_append, List.length_singleton, hev]
    omega

/-- Theorem 4b (Heltec Priority Eviction Protects Owner Commands Against Spam):
    If `mb` contains at least one non-owner (spam) entry, `evictOnePriority` NEVER evicts any
    owner entry (`x.isOwner = true`). -/
theorem evictOnePriority_keeps_owner (mb : List BridgeEntry) (owner : BridgeEntry)
    (hown : owner.isOwner = true)
    (hin : owner ∈ mb)
    (hspam : mb.any (fun y => !y.isOwner) = true) :
    owner ∈ evictOnePriority mb := by
  induction mb with
  | nil => simp at hin
  | cons x xs ih =>
    unfold evictOnePriority
    cases hx : x.isOwner with
    | false =>
      simp only [Bool.not_false, ↓reduceIte]
      cases hin with
      | head => rw [hx] at hown; contradiction
      | tail _ hmem => exact hmem
    | true =>
      have hxs_spam : xs.any (fun y => !y.isOwner) = true := by
        simp only [List.any_cons, hx, Bool.not_true, Bool.false_or] at hspam
        exact hspam
      simp only [Bool.not_true, Bool.false_eq_true, ↓reduceIte, hxs_spam]
      cases hin with
      | head => exact List.Mem.head _
      | tail _ hmem => exact List.Mem.tail _ (ih hmem hxs_spam)

end LibreTag
