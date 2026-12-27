# Phase 2 — Temporal Core Gate

**Status:** `IN_PROGRESS` — implementation and tests complete; independent and human Team Lead reviews pending.
**Entry authorization:** Phase 1 `PASS`, human Team Lead `APPROVED — authorize Phase 2` on 2026-12-27 04:18 UTC.
**Branch:** `feature/phase-02-temporal-core`.

## Acceptance criteria

| Criterion | Status | Evidence |
|---|---|---|
| Production physical UTC clock | PASS | `src/tmo/domain/clocks.py`; UTC-aware OS clock |
| Production monotonic elapsed clock | PASS | `src/tmo/domain/clocks.py`; `time.monotonic_ns()` only |
| `TestClock` only in automated tests | PASS | Defined only in `tests/unit/test_temporal_core.py`; architecture production module contains no TestClock implementation |
| Aware UTC coordinates and product horizon | PASS | `src/tmo/domain/temporal.py`; +1 to +7 days inclusive, offset normalization, naive rejection |
| Immutable target and capture window | PASS | Frozen dataclasses; exact target -10s/+30s; direct inconsistent construction rejected |
| Scheduler boundary and missed-window policy | PASS | `src/tmo/application/scheduler.py`; WAIT/DUE/MISSED decisions using physical time |
| Mandatory temporal automated tests | PASS | `PHASE_02_TEMPORAL_CORE_TESTS.json`, 12 tests PASS, no external network |
| Independent review | IN_PROGRESS | Pending independent reviewer |
| Human Team Lead decision | PENDING | Required after final report and independent review |
| GitHub checkpoint and verified remote SHA | IN_PROGRESS | Pending final checkpoint after review |

## Verification evidence

Run: `python scripts/run_phase02_tests.py`  
Result: **PASS — 12 tests, 0 failures, 0 errors**  
Environment: Python 3.14.11, Windows 10, no external network.  
Machine report: [Phase 2 test run](PHASE_02_TEMPORAL_CORE_TESTS.json).

The initial discovery attempt with `unittest discover -s tests` found zero tests because `tests/unit` was not a package. The package marker was added and the recorded run above executed all twelve tests successfully. Zero tests is not counted as a passing run.

## Known boundary

This phase implements and tests temporal decisions only. It does not persist `CaptureWindowMissed`, recover scheduler state after restart, or prevent duplicate durable events; those depend on the Phase 3 event store. A capture attempt that starts within the window but returns bytes after it closes will remain factual and be classified late by later observation/reconciliation phases.

## Current decision

```text
PHASE: 2 — TEMPORAL CORE
STATUS: IN_PROGRESS
IMPLEMENTATION: Temporal domain and scheduler decision complete
TESTS: PASS (12/12)
INDEPENDENT REVIEW: PENDING
TEAM LEAD: PENDING
GITHUB CHECKPOINT: PENDING
NEXT PHASE: 3 — Persistence and Recovery (not authorized)
```
