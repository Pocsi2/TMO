# Phase 6 Gate — Reconciliation

## Scope

Link persisted projection and observation artifacts, compare capture time to the frozen target/window, verify screenshot bytes, explain URL/evidence differences, and persist immutable reconciliation results without editing either source artifact.

## Implementation

- `ReconciliationService` loads the stored projection and latest completed observation by request/attempt ID.
- It classifies `RECONCILED`, `RECONCILED_WITH_DIFFERENCES`, `PENDING_OBSERVATION`, `OBSERVATION_UNAVAILABLE`, `INTEGRITY_FAILURE`, and `RECONCILIATION_FAILED`.
- A verified observation is checked against on-disk byte size and SHA-256. The record includes projection algorithm/provenance, target and actual UTC, signed deviation, integrity, outcome, and findings.
- Schema migration 6 stores immutable reconciliation records. `ProjectionReconciled` and `ReconciliationFailed` require an exactly matching artifact, and successful reconciliation must causally reference its projection and observation event.
- Duplicate identical reconciliation results return the prior immutable record. Later differences create a new record; neither source artifact is changed.
- No visual prediction or future page content is introduced. The real-browser tests use only a controlled local fixture.

## Mandatory verification

Evidence: [Phase 6 test run](PHASE_06_RECONCILIATION_TESTS.json), command `python scripts/run_phase06_tests.py`: 65/65 PASS on Windows 10, Python 3.14.11, SQLite 3.50.4, with external network not used. It includes actual local Chromium reconciliation of clean, redirected, integrity-tampered screenshots, a capture finishing outside its frozen window with signed deviation, bounded integrity verification, and all earlier regressions. Implementation checkpoint `1c3e4d2edf4f414f432e2b64add823e035a34a33` is pushed and verified at `origin/feature/phase-06-reconciliation`. Independent review APPROVED implementation and exact report checkpoint `03c7eedffb6f1ff70a6a63931c9f999e0e3989bc`. The Team Lead approved Phase 7 on 2026-12-27.

## Known boundary

Reconciliation reports factual metadata and file-integrity comparisons. It does not compare screenshot pixels to the structured projection because the projection contains no predicted page image.

## Gate outcome

`PASS` — mandatory tests passed 65/65, independent review approved, and the human Team Lead approved Phase 7 on 2026-12-27. The final approval record and integration merge are recorded in Git history.
