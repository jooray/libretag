# LibreTag Formal Protocol Model & Lean 4 Proofs

This directory holds the executable multi-actor protocol model (Phase 1) and machine-checked
Lean 4 safety proofs (Phase 2) for LibreTag LT2 / Quiet Mesh.

## Phase 1: Executable Model & Adversarial Model Checker (`formal/model/`)

Models all actors with separated local epistemic state:
- **Tag** (LT2 / Quiet Mesh 0.10.6: `NEAR/ROUTED/FAR`, `anchor` + 3-slot `prev`, `SYNC`, `QUIET_OWNER/ZONE/PARKED`, `hold`, rolling 24 h IDLE flood budget `<= 8`)
- **MeshCore RF & Regions** (direct zero-hop, 1–2 hop paths, region scopes, packet drops, bridge overhearing)
- **Bridges** (Python, Android standalone/in-app, Owner's own-node, and Heltec ESP32-S3 with its exact bounded RAM tables: `ANCHOR_CAP=176`, `MB_CAP=16`, `LOCK_CAP=32`, `FB_CAP=8`, `SREF_CAP=8`, `DONE_CAP=8`, `ONAIR_CAP=32`)
- **Clients** (Android app, PWA, optional second control-share client)

Run all 13 adversarial scenarios + 256-history exhaustive fault exploration across protocol variants:

```sh
PYTHONPATH=. uv run --project host python -m formal.model.checker
```

Export conformance vectors (`formal/vectors/adversarial-traces.json`):

```sh
PYTHONPATH=. uv run --project host python -m formal.model.checker --export-vectors formal/vectors/adversarial-traces.json
```

## Phase 2: Machine-Checked Proofs in Lean 4 (`formal/lean/`)

Proves 11 theorems with zero `sorry`s and no external dependencies:
- `tryIdleFlood_respects_budget`, `runIdleFloodAttempts_budget` (rolling 24 h IDLE flood cap `<= 8`)
- `steady_near_zero_floods` (0 floods over arbitrary steady-state NEAR wake-ups)
- `v0163_happy_path_epistemic_violation` (machine-checked counterexample on v0.16.3 UI schedule)
- `honest_live_ack_preserves_soundness`, `routine_no_reanchor_keeps_exact_schedule` (epistemic soundness of honest candidate UI + explicit ACK `ANCHOR` bit)
- `routine_report_never_closes_unsent_group` (P1.1), `failed_tx_preserves_retry` (P1.2), `forged_done_claim_rejected` (P1.3), `direct_overhear_never_cancels_tx` (P1.4)
- `heltec_mb_cap_preserved`, `evictOnePriority_keeps_owner` (Heltec bounded RAM + spam-resilient eviction)

Build and type-check:

```sh
cd formal/lean && lake build
```
