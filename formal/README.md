# LibreTag formal model and Lean 4 proofs

This directory checks the LT3 wire format (firmware 0.11.1, app 0.17.1) in two ways:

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
| `lt3-ladder-repeat-evidence` | firmware 0.11.0: a heard repeat stops the scope ladder | S22, S23, S24, S26 fail |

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

Build:

```sh
cd formal/lean && lake build
```

## Flood-scope ladder (0.11.1)

`model/ladder.py` models the ladder (PROTOCOL.md 2.7) and the part of MeshCore that decides whether a
scoped flood reaches a bridge: a repeater forwards a scoped flood only when it carries exactly that
region (no inheritance), an unscoped one only when its wildcard `*` allows floods, and a bridge ACKs a
flood it heard within 2 hops. The tag's rule is written from the protocol text and compared
exhaustively on small inputs with `libretag.quietmesh.ladder_after_flood` and `libretag.link.level_next`
(printed as "Ladder conformance"). Invariants: `INV_LADDER_REACHES` (a report reaches a reachable bridge
within 2 floods), `INV_UNSCOPED_24H`, `INV_LADDER_COVERS` (every scoped level is tried in one cycle),
`INV_LEVEL_KEPT` (a routed ACK keeps the level), `INV_NEAR_NARROW`, `INV_COPY10_BOUND`.

| ID | What it checks |
|---|---|
| S22 | Košice: sk-ke and sk-vychod are repeated locally, only sk reaches a bridge (3 hops, no ACK) |
| S23 | no bridge for 3 days: the scoped levels cycle, unscoped at most once in 24 h |
| S24 | bridge 2 hops away on sk: after the routed ACK no more copies 10 |
| S25 | bridge hears the tag directly: always the narrowest level |
| S26 | repeaters deny unscoped (`region denyf *`, as in Swiss and some Dutch and German guides) |
| S27 | one flat country region (`hu`, `ch`), unscoped denied, bridge 3 hops away: every report arrives, copy 10 at most once in 24 h |

Lean section 5 proves the step function: evidence keeps the level, the level stays in range, unscoped
only when allowed, a tag without ACKs is at `(l + k) mod m` after `k` floods and reaches every scoped
level within `m` floods, and with a repeat as evidence (0.11.0) it never leaves its level. Not modelled:
the 24 h reset after widening in Lean (the simulator has it), area changes, copy 1 (neighbour network).
