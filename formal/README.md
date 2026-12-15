# LibreTag formal model and Lean 4 proofs

This directory checks the LT3 wire format (firmware 0.11.2, app 0.17.1) in two ways:

- `model/` is an executable multi-actor simulator. It runs adversarial scenarios and a fault matrix.
- `lean/` holds machine-checked proofs about simplified transition functions.

## Limits

- The simulator runs fixed scenarios and a 512-case fault matrix. It is not an unbounded model
  checker. Clients see only what reaches them (reports, ACK notes, their own clock); they never read
  the tag's or a bridge's state. The app's anchor logic is the reference implementation,
  `host/src/libretag/quietmesh.py::AppAnchor`.
- The Lean proofs are about the functions written in `LibreTag.lean`, not about the C, Kotlin, Python
  or JavaScript code. The implementations are tied together by their own tests and the shared vectors
  in `docs/vectors/`.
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

No `sorry`, no dependencies beyond Lean core, standard axioms only.

1. **Rolling 24 h IDLE budget** (`stepIdleFlood_preserves_inv`, `runBudgetTrace_preserves_inv`,
   `runBudgetTrace_windowBound`). For any monotone sequence of wake-up times, every 24 h window holds
   at most 8 IDLE fallback floods. Event floods and command answers do not count. The counter lives
   in RAM and restarts at boot (PROTOCOL.md 2.5).
2. **LT3 schedule soundness** (namespace `LT3`). The app computes its anchor only from the reports it
   receives (`anchor_delta`, `SCHED_MISMATCH`, `MUST_FLOOD`, `sched_cfg`, copy kind), its own ACKs
   and its own clock. Traces may drop any copy, ACK or note, use any KEEP_ANCHOR policy, and change
   the schedule by SET_IDLE or the USB console.
   - `step_preserves_inv`: every valid step keeps the invariant.
   - `inv_sound`: under the invariant, a claimed grid is one the tag listens on.
   - `run_preserves_inv`, `lt3_schedule_sound`: the same over whole traces.
   - `inv_fresh`, `inv_synced`: starting states.
   - `first_cheap_exact`: a grid resolved from a hello or routed copy is the tag's anchor.
   - Counterexamples, each a valid or explicitly invalid trace where the app claims a grid the tag
     no longer uses:
     - `apps_as_is_must_flood_counterexample`: without rule 1.
     - `no_claim_expiry_counterexample`: without rule 2.
     - `foreign_ack_without_own_ack_counterexample`: another controller re-anchors on a report this
       app did not ACK. This is outside the guarantee.

   Assumptions (`Step.valid`): the app ACKs only reports it received; a foreign re-anchoring ACK is
   covered only when the app ACKed the same report and got the bridge's note; a flood the app misses
   completely comes no earlier than the next report it was told about, and such floods are at least
   one slot apart.
3. **Bridge command lifecycle**: `routine_report_never_closes_unsent_group` (P1.1),
   `failed_tx_preserves_retry` (P1.2), `done_claim_unknown_sender_rejected`,
   `done_claim_anchor_via_rejected`, `done_claim_nonpeer_unsent_rejected`,
   `done_claim_unheard_rejected` (P1.3), `direct_overhear_never_cancels_tx` (P1.4).
4. **Heltec eviction (`MB_CAP = 24`)**: `heltecInsertV2_cap`, `heltecInsertV2_spam_never_evicts_owner`,
   `heltecInsertV2_timed_never_evicts_untimed_owner`.

5. **The tag's answer to a command** (section 8, firmware 0.11.4, bridges 0.8.3).
   - `regular_gap_ge_listen`, `regular_gap_ge_interval`: the tag's report timing (the interval runs
     from wake-up to wake-up, the next wake-up at least the listen window after the report).
   - `time_rule_skips_a_retry`, `time_rule_skips_a_retry_fixto`: counterexamples to "a report within
     110 s of the last one is the answer". With Track every 2 min (or 5 min with a 600 s GPS timeout)
     a regular report comes 62 or 65 s after the one before, so the rule would drop a needed retry.
     `time_rule_safe_only_if`: it holds only when the interval less the longest search is at least
     110 s, which the bridge cannot check.
   - `no_lost_retry`: with the rule the bridges use (wait 8 s for the owner's deletion), a command the
     tag did not execute is always sent for the next report. `no_second_command`: when the app deleted
     in time, nothing is sent. `app_offline_sends`: without the app the bridge behaves as before.
   - `repeat_after_ack_no_report`, `new_command_answered`, `old_rule_extra_report`: the tag's 0.11.4
     rule. A repeat in the window of a report that carried CMD_ACK makes no extra report and keeps
     CMD_ACK pending; a new command is always executed and answered; under 0.10.6 alone the repeat
     made a report (n = 196 on 2026-12-12, n = 491 on 2026-12-15).

Build:

```sh
cd formal/lean && lake build
```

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

### Open findings from the model

- `ladder_delivered` clears `rounds` but keeps `from0`. An answer to copy 10 (counted as delivered)
  in the middle of a climb from level 0 therefore does not stop that climb from counting as an
  unanswered round when its next flood loses its ACK. Trace (S37 B setting, p = 0.65, seed 0): after two
  lost ACKs at a proven sk, the climb from level 0 has its copy 10 at sk answered (delivered,
  rounds 0); the next copy 0 at sk loses its ACK and the wrap counts round 1; the next climb loses its
  sk ACKs too and the ladder goes quiet, losing the next two reports. In 300 seeded 100 h runs, 58 %
  go quiet at least once at p = 0.65 (97 % at p = 0.5). With `from0 = false` in `ladder_delivered` the
  figures drop to 24 % and 82 %, and the no-answer case still goes quiet after two rounds.
- Delivery on a 3-hop link with p = 0.65: final 0.11.2 89 %, after the first review 90 %, 0.11.1 with
  3-hop ACKs 79 %, the first 0.11.2 59 %.

## Proofs about the ladder (`lean/`, sections 5 and 7)

Section 5.1 (0.11.1) proves the step function (`ladderStep`), `ladderReset` and `levelNext`: evidence
keeps the level, the level stays in range, unscoped only when allowed, a tag without ACKs is at
`(l + k) mod m` after `k` floods, and with a repeat as evidence (0.11.0) it never leaves its level.
Section 5.2, `old_ladder_daily_floods_stuck_at_0` (review F1): with floods 24 h or more apart, the
0.11.1 ladder sends every copy 0 at level 0.

Section 5.3 models the final 0.11.2 ladder with the whole state of `lt_ladder_t` (`Lad`: level, probe
clock, `quiet`, `proven`, `miss`, `from0`, `rounds`, `probe`, `back`, probe back-off) and `Lad.flood`,
the step the tag runs for every flood: probe tick, `levelNext`, copy 0, the link's gating of
`important` by quiet and LOST, the copy 10 check. The environment chooses the time, whether unscoped is
allowed, evidence, `important` and LOST freely at every flood.

- `levelNext_unproven_keeps`: an unproven climb at a scoped level keeps its level at any time.
- `flood_noev`, `dist_decreases`, `ladder_reaches_every_level_any_cadence`: without evidence, copy 0
  visits every scoped level within `m + 1` floods (the number of levels), at any cadence, quiet or
  not, in any mode (review F1, F12.2).
- `proven_survives_one_miss`: a proven scoped level survives one unanswered flood: copy 0 at the level,
  no copy 10, still proven, and the next flood goes there again (review F6.1).
- `probe_fails_back`: when the probe time came, copy 0 probes one level narrower; without an answer
  copy 10 goes at the proven level whatever `important`, quiet or LOST, and the level is proven again
  with one more failed probe.
- `probe_answered_adopts`: an answered probe adopts the narrower level and clears the back-off.
- `evidence_same_level_keeps_clock`: more evidence at the same proven level keeps the probe clock.

Section 7 is about the same `Lad.flood`, where `quiet` and `rounds` are part of the state:

- `flood_scoped`, `copy0_never_unscoped_run`: from a scoped state, copy 0 is never unscoped, with or
  without evidence, at any time (unscoped is only ever a copy 10).
- `quiet_never_copy0_unscoped`, `quiet_run_never_unscoped`: a quiet ladder never sends copy 0 unscoped,
  from any state (review F6.3).
- `quiet_sticky`: without an answer a quiet ladder stays quiet.
- `quiet_copy10_only_unscoped_probe`: outside LOST a quiet ladder sends no copy 10 except the unscoped
  one.
- `quiet_needs_two_rounds`: a ladder that is not quiet and has no unanswered round on record does not
  go quiet in one flood.
- `delivered_proves_nothing`: an unattributed answer ends quiet and the round count and changes
  neither the level, `proven` nor the probe clock.
- `lost_keeps_copy10`: LOST keeps copy 10 on a quiet ladder.

Lean section 6 proves the phase watchdog across sleep (patch 0077): without clearing `phase_was` on
wake-up, two consecutive identical phases separated by a sleep longer than the deadline always trigger
a false stall; with `wakeReset`, the first tick arms fresh and never stalls within the deadline.
