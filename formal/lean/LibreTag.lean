/-
  LibreTag LT3 / Quiet Mesh: formal protocol model and machine-checked proofs (Lean 4)
  State of the code: 2026-12-23, after tag firmware 0.12.0, Android app 0.18.5, web app 0.7.0, Python bridge
  0.9.0, Android bridge 0.8.0 and ZephCore patch 0094, with the claim round's rule for notes of announced keys.
  SPDX-License-Identifier: MIT

  The theorems are about the transition functions written in these modules, not directly about the C,
  Kotlin, Python or JavaScript sources. Each function names the code it mirrors. Where the C core
  (firmware/lt_core) and the Python reference differ, the C code is followed and the difference is a
  theorem (LibreTag/Ladder.lean, `afterFlood_c_eq_py`). The shared vectors of docs/vectors/ tie the
  implementations together; LibreTag/CmdOrderVectors.lean runs command-order-v1.json and
  LibreTag/QuietMeshVectors.lean three sections of quiet-mesh-v1.json against the proved functions, and
  LibreTag/CmdRoundVectors.lean the claim round steps of mailbox-v2.json. formal/tla holds TLA+ models of the same protocol, checked by TLC for small systems with
  every interleaving; the proofs here hold for all values and traces of any length, about one
  participant's functions at a time.

  No sorry, no axiom beyond `propext`, `Classical.choice`, `Quot.sound`, no `native_decide`:
  LibreTag/Axioms.lean fails the build otherwise.

  Modules:
    Budget     1. Rolling 24 h IDLE flood budget: every 24 h window of any trace holds at most 8 IDLE
               fallback floods.
    Schedule   2. LT3 schedule soundness: the app's anchor state, computed only from what it receives,
               never claims a grid the tag does not listen on, over arbitrary traces with drops, any
               KEEP_ANCHOR policy, schedule changes, late reports, confirmed commands and another
               controller's ACKs. The previous grid:
               kept for 3 slots after every anchor move, at most one, and the limit of that.
    Bridge     3. Bridge command lifecycle, done claims without an own send, the command claim round
               with takeover and its timing inside the tag's listen window.
    Mailbox    4. Bounded mailbox of the ZephCore node: capacity, spam never evicts an owner entry, no slot
               in flight is overwritten.
    LadderOld  5.1, 5.2. Legacy: the ladders of firmware 0.11.0 and 0.11.1 and why they were replaced.
    Ladder     5.3 to 5.5 and 7. The flood-scope ladder: copy 0 never unscoped from any state, every
               scoped level reached at any cadence, proven levels and probes, quiet, all events as a
               transition system, C and Python agree on reachable states, the unscoped allowance.
    Watchdog   6. Phase watchdog across sleep (patch 0077).
    CmdOrder   The command order of firmware 0.12.0: executed commands strictly increase, none runs
               twice, none runs after a newer one, repeats are idempotent, the wrap 255 to 1, the limit
               at 128 steps; the apps' pick rule and what a report says about a pending command.
    Answer     8. The tag's answer to a command: no time rule can tell it from a regular report; the
               bridges' answer wait after any known send; the tag's take rule with CMD_ACK for at most
               three reports.
    Claims     9, 10. The claim rank: one winner among bridges that hold the same claims. The rank of ACKs in
               one window: a near ACK is final.
    Window     11, 12. A timed send and its fallback flood against the slot's window; the app's KEEP_ANCHOR
               decision against the tag's prediction.
    Axioms     The axiom check over every theorem and definition.
-/
import LibreTag.Budget
import LibreTag.Schedule
import LibreTag.Bridge
import LibreTag.Mailbox
import LibreTag.LadderOld
import LibreTag.Ladder
import LibreTag.Watchdog
import LibreTag.CmdOrder
import LibreTag.CmdOrderVectors
import LibreTag.QuietMeshVectors
import LibreTag.CmdRoundVectors
import LibreTag.Answer
import LibreTag.Claims
import LibreTag.Window
import LibreTag.Axioms
