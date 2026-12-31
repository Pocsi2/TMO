# Phase 2 — Temporal Core Gate

**Status:** `PASS` — human Team Lead approved Phase 3 on 2026-12-27 at 04:29 UTC.
**Entry authorization:** Phase 1 `PASS`, human Team Lead `APPROVED — authorize Phase 2` on 2026-12-27 04:18 UTC.
**Branch:** `feature/phase-02-temporal-core` (reviewed and remote verified at `72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd`).

## Acceptance criteria

| Criterion | Status | Evidence |
|---|---|---|
| Production physical UTC clock | PASS | `src/tmo/domain/clocks.py`; UTC-aware OS clock |
| Production monotonic elapsed clock | PASS | `src/tmo/domain/clocks.py`; `time.monotonic_ns()` only |
| `TestClock` only in automated tests | PASS | Defined only in `tests/unit/test_temporal_core.py`; architecture production module contains no TestClock implementation |
| Aware UTC coordinates and product horizon | PASS | `__post_init__` applies the +1 to +7 day invariant to direct and factory construction; direct-construction edge/out-of-range tests pass. |
| Immutable target and capture window | PASS | Frozen dataclasses; exact target -10s/+30s; direct inconsistent construction rejected |
| Scheduler boundary and missed-window policy | PASS | `src/tmo/application/scheduler.py`; WAIT/DUE/MISSED decisions using physical time |
| Mandatory temporal automated tests | PASS | `PHASE_02_TEMPORAL_CORE_TESTS.json`, 13 tests PASS, no external network |
| Independent review | PASS | Reviewer approved at `72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd`; constructor horizon correction and 13-test evidence verified |
| Human Team Lead decision | PASS | User explicitly selected `APPROVED — authorize Phase 3` on 2026-12-27 at 04:29 UTC after reviewing the gate evidence. |
| GitHub checkpoint and verified remote SHA | PASS | Local and `origin/feature/phase-02-temporal-core` both at `72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd` |

## Verification evidence

Run: `python scripts/run_phase02_tests.py`  
Result: **PASS — 13 tests, 0 failures, 0 errors**
Environment: Python 3.14.11, Windows 10, no external network.
Machine report: [Phase 2 test run](PHASE_02_TEMPORAL_CORE_TESTS.json).

The initial discovery attempt with `unittest discover -s tests` found zero tests because `tests/unit` was not a package. The package marker was added. Independent review then found an invariant bypass in direct construction; `__post_init__` now enforces the horizon and direct-construction tests cover exact edges and outside values. The corrected run executed all thirteen tests successfully. Zero tests is not counted as a passing run.

## Known boundary

This phase implements and tests temporal decisions only. It does not persist `CaptureWindowMissed`, recover scheduler state after restart, or prevent duplicate durable events; those depend on the Phase 3 event store. A capture attempt that starts within the window but returns bytes after it closes will remain factual and be classified late by later observation/reconciliation phases.

## Current decision

```text
PHASE: 2 — TEMPORAL CORE
STATUS: IN_PROGRESS
IMPLEMENTATION: Temporal domain and scheduler decision complete
TESTS: PASS (13/13)
INDEPENDENT REVIEW: APPROVED at 72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd
TEAM LEAD: Human user, acting as Team Lead
REVIEW DECISION: APPROVED — authorize Phase 3
REVIEW EVIDENCE: Independent reviewer approval at 72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd; final report checkpoint 962ac91cf3f57a87492fe868be1b674d9d24c000
GITHUB CHECKPOINT: PASS — 72904ffd19a87ea95c0689c9aa70ee2e34c4c0bd
NEXT PHASE: 3 — Persistence and Recovery (authorized)
ADVANCEMENT STATUS: PASS; Phase 3 authorized
```
