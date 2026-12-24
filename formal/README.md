# LibreTag formal model and Lean 4 proofs

This directory checks the LT3 protocol in three ways. The TLA+ models follow the code of 2026-12-19: tag
firmware 0.12.0, Android app 0.18.0, web app 0.7.0, Python bridge 0.9.0, Android bridge 0.8.0, ZephCore
bridge patches up to 0092. The Lean proofs follow the code of 2026-12-23, which adds the claim round's rule
for notes of announced keys (PROTOCOL.md 4.1). The simulator sections below describe firmware 0.11.2 and
were not revisited.

- `model/` is an executable multi-actor simulator. It runs adversarial scenarios and a fault matrix.
- `lean/` holds machine-checked proofs about single transition functions, for all values and for
  traces of any length.
- `tla/` holds TLA+ models of command delivery, the anchor schedule, the ACK link and the mailbox lock,
  checked with TLC for small systems with every interleaving. See `tla/README.md`.

## Limits

- The simulator runs fixed scenarios and a 512-case fault matrix. It is not an unbounded model
  checker. Clients see only what reaches them (reports, ACK notes, their own clock); they never read
  the tag's or a bridge's state. The app's anchor logic is the reference implementation,
  `host/src/libretag/quietmesh.py::AppAnchor`.
- The Lean proofs are about the functions written in `lean/LibreTag/*.lean`, not about the C, Kotlin,
  Python or JavaScript code. Each function names the code it mirrors and was written by reading it.
  Where the C core and the Python reference differ, Lean follows C. The implementations are tied
  together by their own tests and the shared vectors in `docs/vectors/`. Most of the command-order vectors
  and three sections of the quiet-mesh vectors are also run against the proved Lean functions at build
  time. Everything else in Lean is tied to the code by reading only.
- Not covered: 32-bit counter wrap, large clock drift, and the time between a reboot and the BOOT
  report.

## Simulator (`model/`)

Actors:

- **Tag**: NEAR / ROUTED / FAR, anchor plus the previous grid for 3 slots, `anchor_delta`,
  `SCHED_MISMATCH`, `MUST_FLOOD`, `KEEP_ANCHOR` (honoured only on a valid anchor whose grid matches the
  current schedule, in IDLE), command dedupe on `(cmd_seq, cmd_fp)`, QUIET_OWNER / ZONE / PARKED, hold,
  the rolling 24 h IDLE flood budget (8), reboot, and schedule edits over the USB console.
- **Radio and regions**: zero-hop, 1 and 2 hop paths, region scopes, drops, overhearing, several ACKs
  in one window.
- **Bridges**: Python, Android (standalone and in-app), and the Heltec node with its RAM tables
  (`MB_CAP = 24`, `ANCHOR_CAP = 128` and the rest).
- **Clients**: Android app and PWA, optionally a second controller.

Configurations:

| Config | What it changes | Expected result |
|---|---|---|
| `lt3` | proposed app rules on | all scenarios pass, 0 matrix violations |
| `lt3-apps-as-is` | the apps as shipped: no MUST_FLOOD candidate, no claim expiry | S19 and S21 fail |
| `lt3-no-must-flood-candidate` | ablation | S19 fails |
| `lt3-no-claim-expiry` | ablation | S21 fails |
| `lt3-no-ack-note` | no ACK-note reconciliation | S15 fails |
| `lt3-fifo-heltec` | FIFO eviction on the Heltec | S12 fails |
| `lt3-ladder-repeat-evidence` | firmware 0.11.0: a heard repeat stops the scope ladder | S22, S23, S24, S26, S29, S33–S37, S39, S41 fail |
| `lt3-ladder-0.11.1` | firmware 0.11.1 ladder: 24 h wall-clock reset, copy 10 after every unanswered flood, ACKs within 2 hops | S30, S33–S37, S39, S41 fail |
| `lt3-ladder-0.11.2-first` | the first 0.11.2 ladder: 24 h reset, every wrap makes the ladder quiet | S27, S30, S35–S41 fail |
| `lt3-ladder-0.11.2-review1` | the ladder after the first review: quiet after one round, every ACK restarts the probe clock, unscoped allowed as copy 0, 24 h gap, an answer to copy 10 proves copy 10's level | S30, S39, S40, S41 fail |

The two proposed app rules:

1. A report with `MUST_FLOOD` that the app does not ACK makes its `n` a candidate anchor
   (`AppAnchor.on_report(..., live_ack=True)`).
2. The app stops showing the exact schedule once the announced next report is more than half an
   interval overdue.

Scenarios:

| ID | What it checks |
|---|---|
| S01 | steady NEAR tag |
| S02 | routed through a Heltec, flood fallback cancelled |
| S03 | ACK with KEEP_ANCHOR |
| S04 | missed flood, gap of 2 |
| S05 | gap of 3, second client |
| S06 | owner nearby (QUIET_OWNER) |
| S07 | same `cmd_seq`, different `cmd_fp` |
| S08–S13 | bridge lifecycle, Heltec capacity and eviction |
| S14 | hold expiry with MUST_FLOOD |
| S15 | two clients: KEEP_ANCHOR against a re-anchoring ACK |
| S16 | SET_IDLE 60 → 15 min |
| S17 | missed flood, gap of 4, exact `anchor_delta` |
| S18 | `SCHED_MISMATCH` after a USB console edit |
| S19 | MUST_FLOOD not ACKed, flood missed |
| S20 | reboot and BOOT report |
| S21 | scheduled flood missed, no hello before it |

Run the scenarios and the matrix for every config:

```sh
PYTHONPATH=. uv run --project host python -m formal.model.checker
```

Export the traces to `formal/vectors/adversarial-traces.json`:

```sh
PYTHONPATH=. uv run --project host python -m formal.model.checker --export-vectors formal/vectors/adversarial-traces.json
```

The checker exits with 1 when a scenario fails that is not listed as expected for its config.

## Proofs (`lean/`)

Lean 4 (v4.36.0), no dependencies beyond Lean core. `lean/LibreTag.lean` is the root; the proofs are in
`lean/LibreTag/*.lean`, one module per topic. No `sorry`, no `native_decide`, and no axiom beyond the
three standard ones (`propext`, `Classical.choice`, `Quot.sound`): `LibreTag/Axioms.lean` collects the
axioms of every theorem and definition and fails the build on any other. It also prints the axioms of
the main theorems into the build log.

Build:

```sh
cd formal/lean && lake build
```

Three modules are generated from shared vectors and check them against the proved functions with `decide`:

- `LibreTag/CmdOrderVectors.lean` from `docs/vectors/command-order-v1.json`: every section. The hash that
  makes a fingerprint is not modelled, so of `fingerprints` only the split into the report's bytes 38, 44
  and 45 is checked. The generator stops at a section it does not know.
- `LibreTag/QuietMeshVectors.lean` from `docs/vectors/quiet-mesh-v1.json`: only `tag_schedule`,
  `app_anchor` and `areas.ladder`. The schedule model has no absolute time, so the times of the grids are
  not checked.
- `LibreTag/CmdRoundVectors.lean` from `host/tests/vectors/mailbox-v2.json`: only `cmd_round.steps` and the
  wait times of `cmd_round`.

`lake build` does not read the JSON files. After a change of the vectors:

```sh
python3 formal/lean/tools/gen_cmd_order_vectors.py           # write the module again
python3 formal/lean/tools/gen_quiet_mesh_vectors.py
python3 formal/lean/tools/gen_cmd_round_vectors.py
python3 formal/lean/tools/gen_cmd_order_vectors.py --check   # exit 1 when the module is out of date
python3 formal/lean/tools/gen_quiet_mesh_vectors.py --check
python3 formal/lean/tools/gen_cmd_round_vectors.py --check
```

### Budget (`Budget.lean`)

`stepIdleFlood_preserves_inv`, `runBudgetTrace_preserves_inv`, `runBudgetTrace_windowBound`. For any
monotone sequence of wake-up times, every 24 h window holds at most 8 IDLE fallback floods. Event
floods and command answers do not count. The counter lives in RAM and restarts at boot (PROTOCOL.md
2.5).

### Schedule and the previous grid (`Schedule.lean`, namespace `LT3`)

The app computes its anchor only from the reports it receives (`anchor_delta`, `SCHED_MISMATCH`,
`MUST_FLOOD`, `sched_cfg`, the mode, copy kind), its own ACKs, the bridges' notes and its own clock.
Traces may drop any copy, ACK or note, use any KEEP_ANCHOR policy, and change the schedule by SET_IDLE
or the USB console. The tag follows `lt_sched_on_flood_sent`, `lt_sched_on_window_ack` and
`lt_sched_on_prev_slot`: a flood and a re-anchoring ACK are the same move, and the grid the tag leaves
stays open for 3 more slots (PROTOCOL.md 2.6, review F14).

- `step_preserves_inv`, `inv_sound`, `run_preserves_inv`, `lt3_schedule_sound`: over any valid trace,
  a grid the app claims is one the tag listens on. `inv_fresh`, `inv_synced` are the starting states.
- `first_cheap_exact`: a grid resolved from a hello or routed copy is the tag's anchor.
- `move_keeps_old_grid`, `report_move_keeps_old_grid`, `old_grid_three_slots`: after any anchor move
  (flood or ACK) the tag listens on the old grid for exactly 3 more slots.
- `move_idempotent`: a second ACK of the same report moves nothing.
- `at_most_two_grids`, `second_move_drops_first_grid`: the tag keeps one previous grid. A second move
  inside the 3 slots drops the first grid at once. This is the limit of the rule.
- A late report (from the offline queue of a node or a bridge, with only a range for its time) is the step
  `late`: it is never a base for a grid and does not restart the claim's clock. The app keeps its state or
  hides the schedule. `late_preserves`; `late_report_clock_counterexample` shows the wrong claim when the
  clock does restart.
- A report that confirms a command settles the grid the command was sent on, before the report's own rules
  run (`onConfirmed`, `confirmStep`). `lt3_schedule_sound` covers that step for reports with an exact time.
  `late_confirm_counterexample`: with a late report the step claims a grid the tag has left.
- KEEP_ANCHOR is honoured only with a valid anchor, a matching grid and IDLE mode (`Tag.keeps`); the
  app asks for it only on an IDLE report (`Step.valid`).
- Counterexamples: `apps_as_is_must_flood_counterexample` (without rule 1),
  `no_claim_expiry_counterexample` (without rule 2), `ack_0_11_drops_grid_at_once` (the 0.11.x tag,
  which dropped the old grid on an ACK), `foreign_ack_note_lost_counterexample` (another controller
  re-anchors on a hello this app received, and the bridge's "ack sent" note is lost: the app's grid is good
  for the next two slots and dead after the third; an own ACK with KEEP_ANCHOR does not help). The code
  comments know this one as `foreign_ack_without_own_ack_counterexample`. With the note:
  `foreign_ack_note_seen` and, for a report the app does not have, `foreign_ack_ahead_note`.

Assumptions (`Step.valid`). The theorem holds only for traces that meet them, and the protocol does not
ensure the last two:

- report numbers grow, and the app ACKs only reports it received;
- when another controller's ACK moves the anchor to a hello or routed copy this app received (without
  MUST_FLOOD), the app either sent its own ACK without KEEP_ANCHOR or got the bridge's note. If the note is
  lost, the app can claim a dead grid until the next report, as in the counterexample;
- an anchor move the app has no copy of (a missed flood, or another controller's ACK of a report the app
  missed) comes with the note, or no earlier than the next report the app was told about, and such moves
  are at least one slot apart.

### Bridges (`Bridge.lean`, `Mailbox.lean`)

- Lifecycle: `routine_report_never_closes_unsent_group` (P1.1), `failed_tx_preserves_retry` (P1.2, a
  refused send leaves no trace), `direct_overhear_never_cancels_tx` (P1.4).
- Done claims (P1.3, review F11): `done_claim_unknown_sender_rejected`,
  `done_claim_anchor_via_rejected`, `done_claim_without_evidence_rejected`,
  `done_claim_foreign_report_rejected`, `done_claim_stale_rejected`, and
  `done_claim_needs_no_own_send`: a bridge that never sent the group closes it on a good claim and
  drops its timed entries. The model follows the Python and Android bridges, which take their own radio or
  a report from a relay as evidence. The ZephCore node takes only its own radio. It closes fewer groups, and
  the worst result is a timed send the tag no longer needs.
- Claim round with takeover (namespace `Round`, mirror of `market.cmd_round_step` and
  `lt_bridge_cmd_round_step`). A "command sent" note from a peer or a key named in `p` settles the entry. A
  note from a key that is only announced is a hint: it delays the winner until 8 s after it and the runner-up
  until 12 s after it.
  - `round_only_winner_sends`, `takeover_send_needs`, `takeover_never_sends_deleted_or_noted`.
  - `delayed_send_age`: a delayed send happens at most 40 s after the report, never inside the winner's answer
    wait plus 4 s, and never within those 8 or 12 s of a hint.
  - `hint_never_settles`, `hint_only_delays`: a hint alone never settles an entry. For an entry that came
    before its report the winner and the runner-up still send, when the waits end within 40 s of the report.
    For a late entry with a hint the winner sends at once and the runner-up does not send for that copy.
  - `winner_send_by`, `takeover_after_winner`: a takeover comes at least 4 s after the winner's send, less the
    time by which the hint reached the runner-up earlier than the winner. So the two do not send at the same
    moment and the winner's note has time to arrive. Assumed: the winner's round ended at least 4 s before the
    runner-up's first ask, both know the same answer wait, and both got the hint. If only the winner got it,
    the runner-up sends first (`hint_examples`).
  - Two bridges that know each other only by announcement take each other's notes as hints. When the tag's
    answer is not heard both send, the second 12 s after the first one's note (`hint_examples`); the tag takes
    the second copy as a repeat.
  - Inputs of the model, not derived: whether a note is trusted, whether the bridge's own radio heard the
    tag's answer (a report from a relay does not count), and the check for a newer entry just before the send.
- `wait_fits_window`: the winner's send and a takeover reach the tag inside its 60 s listen window when the
  hearing delay and the air time together are at most 15.5 s. It assumes an answer wait of at most 8 s and a
  round that ends within 44.5 s of the report (accepted up to 40 s, 3 s for the deletion check, 1.5 s for
  the claims). Not covered: the fallback flood 12 s after a send, a shorter `listen`, a tag that stops
  listening early after an ACK without `MORE`, and a send that waits behind the bridge's own ACK.
- Mailbox of the ZephCore node, for every number of slots (the builds use 32 and 24): `heltecInsertV2_cap`,
  `heltecInsertV2_spam_never_evicts_owner`, `heltecInsertV2_timed_never_evicts_untimed_owner`,
  `heltecInsertV2_never_evicts_inflight` (a slot in its claim round, answer wait or send is never
  overwritten), `untimed_owner_dropped_only_all_inflight`. `slot0_default_evicts_inflight` shows why the
  search for the oldest entry must not start from slot 0 unchecked. The model covers the choice of the slot
  and the write. When a slot becomes free, expired or in flight, and the checks before an entry gets here
  (signature, duplicates, deletions), are inputs.

### Claim rank and ACK rank (`Claims.lean`)

- `Claim.places_differ`, `Claim.one_winner`: bridges that hold the same claims, with different keys and
  different scores, all agree on one winner and no two take the same place. A claim lost on a relay is
  outside this: two bridges can then both send, and the tag takes the second copy as a repeat.
- `AckRank.near_is_final`, `AckRank.near_wins`: when a near ACK is among the ACKs of a window, the link is
  NEAR after it, in whatever order they came. `AckRank.evidence_keeps_link`: an ACK over more than 2
  repeaters does not change the stored link.

### Slot window and KEEP_ANCHOR (`Window.lean`)

- `Window.send_in_window`, `Window.fallback_in_window`: a timed command sent at `t_k + 1 s`, and its fallback
  flood 12 s later, arrive inside the slot's window when the sender's error is within the guard (2 s and
  100 ppm of the time since the anchor) and the frame fits the rest of the window. That the error stays
  within the guard is an assumption about clocks and receive times.
- `Keep.app_keep_was_predicted`, `Keep.predicted_keep_is_kept`: the app's KEEP_ANCHOR decision and the
  tag's prediction in `next_in` agree when the app's times are not below the tag's (first direction) and
  when there is room for the delay and the rounding (second). `Keep.keep_edge_example`: near the 20 h limit
  they can differ, which shifts one `next_in`.

### Command order (`CmdOrder.lean`, firmware 0.12.0, apps 0.18.0 / 0.7.0)

`cmdOrder` mirrors `lt_cmd_order`: a command number is new when it is 1 to 127 steps ahead of the last
executed one in the circle 1..255, a repeat when number and fingerprint match, stale otherwise. `run`
feeds a tag any list of command copies, in any order, with any repeats.

- `execs_increasing`: the executed commands are strictly increasing in serial order. Each is 1 to 127
  steps ahead of the one before, and the steps add up without wrapping as long as the whole trace
  stays inside 127 steps.
- `no_command_twice`, `executed_never_again`: no command runs twice.
- `never_older_after_newer`, `behind_never_runs`: a command at or behind the tag's number never runs
  later, inside the window.
- `take_idempotent`, `copies_execute_nothing`, `repeat_changes_nothing`, `stale_changes_nothing`:
  repeats and stale copies change nothing.
- `next_valid`, `wrap_255_to_1`, `next_is_new`: the wrap from 255 to 1.
- The limit: `stale_within_window` (an old command is stale while the tag is at most 127 steps past
  it), `old_looks_new_after_128` and `limit_trace` (after 128 or more newer commands an old entry that
  still exists looks new and runs). Entries live 48 h, so this needs more than 127 commands to one tag
  in 48 h.
- `old_rule_runs_stale_command`, `old_rule_runs_replaced_command`: the 0.11.x rule (any other pair is
  new) ran a late copy of a replaced command.
- `fpSame_not_transitive`: the fingerprint comparison of mixed 8-bit and 24-bit values is not
  transitive.
- Apps: `nextSeq_valid`, `nextSeq_new_for_tag`, `nextSeq_new_for_own`, `nextSeq_limit` (the number the
  app picks is new for the tag and for its own pending command); `confirmed_shows_pair`,
  `confirmed_was_executed` (a confirmation means the tag executed a command with that number and a
  matching fingerprint); `superseded_is_stale`, `superseded_never_runs` (a command the app ends as
  superseded can no longer run); `requeue_only_without_gap`.

### The tag's answer to a command (`Answer.lean`)

- `regular_gap_ge_listen`, `regular_gap_ge_interval`, `time_rule_skips_a_retry`,
  `time_rule_skips_a_retry_fixto`, `time_rule_safe_only_if`: no rule on the gap between two reports
  can tell the answer from a regular report. With Track every 2 min (or 5 min with a 600 s GPS
  timeout) a regular report comes 62 or 65 s after the one before.
- The bridges' answer wait (review F10). `any_known_send_waits`: every known send of the group for
  another report makes the entry wait, whoever sent it and in whatever form. `restart_waits`,
  `same_report_no_wait`. `timed_send_then_no_second_command`: after a timed send the app's deletion
  stops the next entry, which the rule before F10 sent at once. `unknown_send_no_wait`: a bridge that
  knows of no send does not wait; the tag's order rule then makes the copy a repeat.
- `no_lost_retry`, `wanted_retry_is_sent`: a command the tag did not execute is withheld only when the
  owner ended it (replace, cancel, expiry, superseded). `no_second_command`, `app_offline_sends`.
- The tag (`take`, `report`, `ack`, `console`, mirror of `take_command` and `apply_command`):
  `take_core` (the pair moves exactly as in `CmdOrder`, so those theorems are about this tag),
  `runs_iff_new`, `stale_does_nothing`, `new_command_answered`, `unknown_opcode_taken` (0.12.0: taken,
  acknowledged with the refused bit, nothing run), `repeat_after_ack_no_report`,
  `cmd_ack_three_reports`, `ack_clears_cmd_ack`, `console_keeps_pair`, `old_rule_extra_report`.

The one assumption (`World.valid`): an app confirms a command only when the tag executed it. Two
commands with the same number and the same 24-bit fingerprint would break it.

## Flood-scope ladder (0.11.2)

`model/ladder.py` models the ladder (PROTOCOL.md 2.7) and the part of MeshCore that decides whether a
scoped flood reaches a bridge: a repeater forwards a scoped flood only when it carries exactly that
region (no inheritance), an unscoped one only when its wildcard `*` allows floods, and a bridge ACKs a
flood it heard within 3 hops (2 before 0.11.2). A routed ACK can be lost on the way back, by a seeded
probability or a fixed pattern.

The tag's ladder is written from the final 0.11.2 rules, not imported:

- a level with evidence (an ACK or a command attributed to copy 0) is proven and survives one
  unanswered flood;
- time never resets an unproven climb;
- a proven level above the narrowest probes one level narrower 24 h after it was first proven or last
  probed (48 h, 96 h, at most 7 days after failed probes); more evidence at the same level keeps that
  clock; a failed probe sends copy 10 at the proven level whatever the flood;
- past the widest scoped level the ladder goes back round; unscoped is only ever that round's copy 10,
  sent whenever the allowance (one per 24 h - 10 min) is free, never copy 0;
- the ladder goes quiet (no copy 10 except in LOST and the unscoped one) after two unanswered rounds
  from level 0 in a row; climbing off level 0 counts as such a round;
- the tracker glue: an answer proves copy 0's level only when copy 10 was not on air; otherwise the
  report was delivered (quiet and the round count clear, nothing is proven);
- reboot: the level is kept (the proven one while a probe was in flight), not as proven; from0 = (level
  0); the allowance is free, except after a reset loop.

The older ladders stay in the model for the ablations (`ProtoConfig.ladder_rules`).

"Ladder conformance" compares the model with `libretag.quietmesh` and `libretag.link` exhaustively on
small inputs, return value and post-state (`lvl`, `widened_at`, `quiet`, `proven`, `miss`, `from0`,
`probe`, `back`, `probe_bk`, `rounds`): `ladder_after_flood`, `level_next` (with the probe tick, at
several times since the level was proven, and with the allowance right at the 24 h - 10 min edge), the
link's gating of copy 10 by quiet and LOST and its unscoped bookkeeping (`on_flood_result`), near and
routed ACKs, evidence, `ladder_delivered` and area change. Invariants: `INV_LADDER_REACHES`,
`INV_UNSCOPED_24H` (24 h - 10 min), `INV_LADDER_COVERS`, `INV_LEVEL_KEPT`, `INV_NEAR_NARROW`,
`INV_COPY10_BOUND`, `INV_QUIET`, and the ones named below.

| ID | What it checks |
|---|---|
| S22 | Košice: sk-ke and sk-vychod are repeated locally, only sk reaches a bridge (3 hops) |
| S23 | no bridge for 3 days: the scoped levels cycle, unscoped at most once per 24 h - 10 min |
| S24 | bridge 2 hops away on sk: after the routed ACK no more copies 10 |
| S25 | bridge hears the tag directly: always the narrowest level |
| S26 | repeaters deny unscoped (`region denyf *`, as in Swiss and some Dutch and German guides) |
| S27 | one flat country region (`hu`, `ch`), unscoped denied, bridge 3 hops away (A) or nobody answering (B, the no-ACK path): every report arrives, copy 10 at most once in 24 h |
| S28 | area/kraj change (`sk-ke` → `sk-ba`): a fresh climb from level 0 |
| S29 | R29 hold flood: silent hold flood sets `again`, repeated hold flood clears `again` while the ladder still widens |
| S30 | reboot: no unscoped copy 0 on boot; a scoped level is kept but not proven; after a reset loop the allowance counts as spent; a probe in flight keeps its proven level |
| S31 | late routed ACK after the copy 10 check wrapped the ladder (no copy 10 on air): copy 0's level (`sk`) is proven |
| S32 | border copy 1 rides with flood copy 0 only, delivers on alt net without double-stepping the ladder |
| S33 | bridge 3 hops away on sk: an ACK settles the ladder on sk |
| S34 | nobody answers for 3 days: quiet after the second unanswered round, then only the daily unscoped copy 10; LOST keeps copy 10 |
| S35 | review F1: standing IDLE tag, daily heartbeat (24 h + 20 s, no copy 10), Košice 4 levels, bridge on sk only: settles on sk, every heartbeat from the third on arrives |
| S36 | review F1: indoor tag without a fix at its 24 h backoff, `[cz-jm, cz, *]`, bridge on cz: leaves level 0 and reaches cz |
| S37 | review F6.1: bridge 3 hops on sk, lossy routed ACKs. A: every third ACK lost: never leaves sk, never quiet, every report arrives. B: p = 0.65 seeded: one lost ACK keeps sk, quiet never starts without a climb from level 0, delivery at least 85 % |
| S38 | review F6.3: `[ch, *]`, repeaters deny `*`, bridge 4 hops (no ACK), TRACK: copy 0 never unscoped, every report arrives |
| S39 | 24 h probe. A: daily heartbeats: a failed probe of sk-vychod sends copy 10 at sk (not important) and the report arrives; daily ACKs keep the probe clock, so later probes come after 48 h and 96 h. B: then an answered probe (7 days later) adopts sk-vychod and clears the back-off; its own probe of sk-ke fails back with copy 10. C: TRACK, ACKed every 30 min: the probe still comes 24 h after sk was proven |
| S40 | `[ch, *]`, daily heartbeats every 24 h + 20 s and every 24 h - 5 min: copy 0 never unscoped the day after an unscoped copy 10, every heartbeat arrives, and with the 10 min slack the unscoped copy 10 goes out every day |
| S41 | quiet needs two rounds: after a fresh climb, the phone off for one round does not make the ladder quiet and the tag settles on sk once it is back; off for good: quiet exactly after the second round, then no scoped copy 10 |

### Findings from the model

- Fixed: `ladder_delivered` used to clear `rounds` but keep `from0`, so an answer to copy 10
  in the middle of a climb from level 0 did not stop that climb from counting as an unanswered round.
  In 300 seeded 100 h runs on a 3-hop link with p = 0.65, 58 % went quiet at least once (97 % at
  p = 0.5); with `from0 = false` in `ladder_delivered`, as the code now has it, the figures are 24 % and 82 %, and the
  no-answer case still goes quiet after two rounds.
- Delivery on a 3-hop link with p = 0.65: final 0.11.2 89 %, after the first review 90 %, 0.11.1 with
  3-hop ACKs 79 %, the first 0.11.2 59 %.

## Proofs about the ladder (`lean/LibreTag/Ladder.lean`, `LadderOld.lean`, `Watchdog.lean`)

`LadderOld.lean` (namespace `LibreTag.Legacy`) keeps the ladders of 0.11.0 and 0.11.1 for their
counterexamples; nothing in it describes current firmware. A tag without ACKs is at `(l + k) mod m`
after `k` floods, with a repeat as evidence (0.11.0) it never leaves its level, and
`old_ladder_daily_floods_stuck_at_0` (review F1): with floods 24 h or more apart, the 0.11.1 ladder
sends every copy 0 at level 0.

`Ladder.lean` models the current ladder with the whole state of `lt_ladder_t` (`Lad`: level, probe
clock, `quiet`, `proven`, `miss`, `from0`, `rounds`, `probe`, `back`, probe back-off) and `Lad.flood`,
the step the tag runs for every flood: probe tick, `levelNext`, copy 0, the link's gating of
`important` by quiet and LOST, the copy 10 check. The environment chooses the time, whether unscoped is
allowed, evidence, `important` and LOST freely at every flood. The functions follow the C core
(`lt_level_next`, `lt_ladder_after_flood`).

- `copy0_never_unscoped`, `copy0_never_unscoped_run`, `copy0_never_unscoped_events`: copy 0 is never
  unscoped, from any state at all, over any sequence of floods and of the other events (delivered,
  late evidence, an answer that closes the window before the copy 10 check, routed ACK, near ACK or area
  reset, reboot). Unscoped is only ever a copy 10.
- `levelNext_unproven_keeps`: an unproven climb at a scoped level keeps its level at any time.
- `flood_noev`, `dist_decreases`, `ladder_reaches_every_level_any_cadence`: without evidence, copy 0
  visits every scoped level within `m` floods (the number of scoped levels), from any unproven state,
  at any cadence, quiet or not, in any mode (review F1, F12.2).
- `proven_survives_one_miss`: a proven scoped level survives one unanswered flood (review F6.1).
- `probe_fails_back`: when the probe time came, copy 0 probes one level narrower; without an answer
  copy 10 goes at the proven level whatever `important`, quiet or LOST, and the level is proven again
  with one more failed probe (at most 3).
- `probe_answered_adopts`, `evidence_same_level_keeps_clock`.
- `step_ok`, `runEv_ok`: the invariant `Lad.Ok` (a probe runs only from a proven level, a proven level is
  not in a counted climb from level 0, the back-off is at most 3, `back` is 0 outside a probe) holds
  after every event of the model (`Ev`) from the fresh and the booted state. A probe can still be open after
  `copy0Only`, a flood whose window an answer closed before the copy 10 check.
- `afterFlood_c_eq_py`: the C core and the Python reference differ in the failed-probe branch (C keeps
  `from0` and `rounds`; Python clears them). On every state with `Lad.Ok` the two give the
  same result, so the difference cannot be reached. `afterFlood_c_ne_py_outside` shows a state outside
  the invariant where they differ.
- `copy10_unscoped_needs_allowance`, `unscoped_gap`: an unscoped copy 10 goes out only with the
  allowance free, and two of them are at least 24 h less 10 min apart (`lt_idle_unscoped_ok`). A
  reboot frees the allowance and is not part of this model.
- Quiet: `quiet_sticky`, `quiet_copy10_only_unscoped_probe`, `quiet_needs_two_rounds`,
  `flood_quietOk` (a ladder goes quiet only with two unanswered rounds on record),
  `delivered_proves_nothing`, `lost_keeps_copy10`.

`Watchdog.lean` proves the phase watchdog across sleep (patch 0077): without clearing `phase_was` on
wake-up, two consecutive identical phases separated by a sleep longer than the deadline always trigger
a false stall; with `wakeReset`, the first tick arms fresh and never stalls within the deadline.
