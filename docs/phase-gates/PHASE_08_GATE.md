# Phase 8 — Long-horizon scheduling

Status IN_PROGRESS. Phase 7 PASS and separate AI Team Lead APPROVED are recorded in the Phase 7 gate.

## Initial implementation

The daily series uses the production CaptureRequest horizon validation and ProjectionService. A caller supplies a stable series UUID and original UTC anchor. Each day receives a deterministic child ID and an immutable projection. Repeating the same series and anchor reuses the existing projections.

[Initial regression](PHASE_08_INITIAL_REGRESSION.json) passed 171/171 on Windows 10, Python 3.14.11 and SQLite 3.50.4. The new local test reopens SQLite, checks all seven targets, idempotent scheduling and DUE/MISSED boundaries using a test-only clock.

## Remaining verification

Exercise restart and interrupted reconciliation across a series, failure and retry provenance, immutable targets and capture fencing in dedicated integration tests. Define and run a separate real elapsed-time operational certification. The local test does not certify seven elapsed days. Record independent review and owner decision before gate PASS. Phase 9 remains gated.
