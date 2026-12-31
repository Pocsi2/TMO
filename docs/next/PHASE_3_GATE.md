# TMO Next — Phase 3 gate

Status PASS. Esteban, independent AI technical reviewer, APPROVED source `586a1f7486cad0b7ed9a2d722791fa7edb522316`.

## Delivered

- Typed media alternatives bind ordered candidates to a consumer. Resolution propagates prerequisite states and selects the first available candidate deterministically.
- Direct and alternative dependency cycles are rejected. Graphs, source references and alternatives persist with immutable versions.
- Explicit branch names maintain independent heads and causal parents. Version numbers remain unique per composition. Valid-time and recorded-time queries select a branch without triggering capture.
- The Compositions workspace exposes branch/version selection and dependency resolution details. Earlier approved document digests remain compatible.

## Verification

`QT_QPA_PLATFORM=offscreen python scripts/run_phase06_1_http_tests.py work/next-phase3-final-regression.json` passed 208/208, zero failures, errors or skips on clean source. [Regression](PHASE_3_REGRESSION.json). Four focused graph tests cover selection, cycles, branches, historical cutoffs, digest compatibility and GUI navigation.

Esteban returned the initial implementation for correction because selection did not affect the consumer. The corrected source passed independent probes for consumer resolution, cycles, SQLite reload and GUI display.

## Scope

Branch snapshots are explicit and queries do not implicitly inherit a parent branch before its first version. Intermediate unapproved experimental documents with alternatives but no dependent field are not supported. Physical observation integration and reconciliation of new versions remain Phase 4. Native interactive Windows acceptance and a new packaged build are not claimed.

Project Owner closure is recorded below. Phase 4 is eligible.

## Project Owner closure

Decision APPROVED. Project Owner replied ‘Aprovado’. Recorded 2026-12-28T04:20:09.565596+00:00. Phase 3 PASS. Phase 4 Physical Observation and Temporal Collapse may proceed.
