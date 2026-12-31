# Temporal Media Oracle (TMO)

## Phase 12 local candidate

The [Phase 12 register](docs/PHASE_12_GATE_REGISTER.md) and [final audit](docs/audits/PHASE_12_FINAL_AUDIT.md) describe the verified local candidate, source commit and limitations. The candidate passed 360 source tests and packaged smoke. Public release authorization remains pending. Historical phase statements below retain their original scope.

TMO is a Windows desktop project for deterministic temporal request projections, factual browser captures, and evidence-based reconciliation.

## Historical status before Phase 12

TMO includes temporal projections, SQLite persistence, factual browser capture, reconciliation, HTTP access resilience and forensic diagnostics. Phase 6.2 has user-supplied final approval. Phase 7 remains blocked pending documented permission for external capture and retention. Offline projection planning is available. See the [phase register](docs/PHASE_GATE_REGISTER.md).

## Local non-live test suite

Run `python scripts/run_phase06_1_http_tests.py docs/phase-gates/LOCAL_REGRESSION.json` from the repository root. The suite uses local fixtures and requires Playwright Chromium and the `forensic-tests` extra. Run `python scripts/check_phase_6_2_harness.py` to verify governance integration. See the [Stage 7 gate](docs/phase-gates/PHASE_6_2_STAGE_7_GATE.md) for benchmark instructions.

## Project records

- [Authoritative technical harness](docs/TMO_HARNESS.md)
- [Development guide](docs/TMO_Devguide.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Phase gates](docs/PHASE_GATE_REGISTER.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Development handoff](docs/DEVELOPMENT_HANDOFF.md)

The application must distinguish `PROJECTION → OBSERVATION → RECONCILIATION`; replay is read-only. See the phase register before continuing engineering work.

## Phase 6.3

Movement 14 has user approval. The [final assessment](docs/phase-gates/PHASE_6_3_FINAL_REVIEW.md) awaits independent Team Lead review. The [gate](docs/phase-gates/PHASE_6_3_GATE.md) records decisions and evidence. Phase 7 remains blocked pending the final Phase 6.3 gate and separate external permission.

Run `python scripts/check_phase_6_3_docs.py` for the documentation check. The [controlled matrix](docs/phase-gates/PHASE_6_3_MOVEMENT_11_MATRIX.json), [Windows benchmark](docs/phase-gates/PHASE_6_3_MOVEMENT_12_BENCHMARK.json) and [source review](docs/phase-gates/PHASE_6_3_MOVEMENT_13_SOURCE_MATRIX.json) contain local evidence. External candidates remain gated.

## Phase 6.3 review decision

Phase 6.3 PASS. Project Owner approved and a separate AI Team Lead reviewer approved the technical scope at 7e84e3e. No human independent signoff was supplied. Phase 7 may proceed with the httpbin dual-time specification. Phase 7 PASS and independent review remain prerequisites to Phase 8.

## Phase 7 dual-time checkpoint

Both httpbin physical captures and reconciliation succeeded. Phase 7 is PENDING_REVIEW. Complete dedicated interrupted-run recovery verification and independent review before PASS. Phase 8 remains gated. See docs/phase-gates/PHASE_07_GATE.md for evidence.

## Phase 7 final approval

Phase 7 PASS. Project Owner and separate AI Team Lead approved the corrected checkpoint. Independent regression passed 170/170. Phase 8 is eligible to start. See the Phase 7 gate and independent review.
