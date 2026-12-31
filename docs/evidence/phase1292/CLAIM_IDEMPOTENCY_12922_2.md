# Phase 12.9.2.2.2 — Claim ownership and idempotency

PHASE STATUS: PASS (scoped claim and cancellation behavior)
IMPLEMENTATION REVIEW: APPROVED
PRODUCT OWNER AUTHORIZATION: GRANTED for 12.9.2.2.2

## Implementation

Source commit d1d69a5. Tests commit 512151b.
Changed src/tmo/infrastructure/capture_fence.py,
src/tmo/application/v5_pipeline.py and src/tmo/application/v5_observation.py.
The SQLite BEGIN IMMEDIATE transaction validates consent, registration,
immutable target/window, due event and cancellation, then appends the
fence and V5CaptureClaimed together. Cancellation uses the same transaction
and refuses a previously claimed request. The per-capture QLockFile prevents
another process from treating a live owner as a crashed one. Storage lock
errors surface to the worker. Historical fence-only records remain uncertain
without a new physical capture.

## Evidence

Windows, Python 3.14, QT_QPA_PLATFORM=offscreen, PYTHONPATH=src;tests.
python -m unittest unit.test_durable_observation_claims unit.test_v5_observation unit.test_v5_submission integration.test_v5_observation
36 tests passed in 15.673 seconds.

PYTHONPATH=src, QT_QPA_PLATFORM=offscreen:
python -m unittest discover -s tests
374 tests passed in 376.484 seconds on the final source.

The five new tests use isolated SQLite workspaces and Windows spawn processes
for concurrent dispatch and cancellation. They cover rollback, pre-cancellation
and legacy fence-only recovery. The new process tests disable browser execution;
existing local browser integration tests run in the full suite. No production
capture or live process was changed.

## Review and limits

Esteban's separate AI source review APPROVED the scoped diff and the final
lock-error handling change. The review inspected the code and tests; it did
not independently execute the suite. Rodrigo's approved architecture
specification defines the later supervisor and startup work.

This gate does not establish autonomous execution after GUI closure,
supervisor restart, Windows logon or reboot. Those require implementation
and separate runtime tests. The existing El Universal worker has not loaded
these source changes. No new external capture was started.

Stop here. Subsequent worker supervision and recovery gates require Product
Owner authorization.
