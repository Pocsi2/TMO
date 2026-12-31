# TMO Test Strategy

## Rules

- Test statuses are `PASS`, `FAIL`, `BLOCKED`, `NOT_RUN`, or `SKIPPED`; only executed successful tests count as PASS.
- `TestClock` may be constructed only in automated tests. Production wiring uses `PhysicalClock` and `MonotonicClock`.
- Tests that inspect future site content must use actual captures or remain explicitly not run. Never replace the live time-reference test with a mock and call it live PASS.
- Fast unit tests do not depend on external websites. Live test is explicitly invoked.
- Maintain a machine-readable run report and a human-readable summary with environment and evidence path.

## Verification matrix

| Layer | Required evidence | Clock/network | Current status |
|---|---|---|---|
| Architecture traceability | Every harness requirement maps to a design component and gate | No network | Phase 1 approved; implementation gates active |
| Unit | Clock boundary, event schema, DAG cycle rejection, projection determinism, immutable target, transitions, hashing, idempotency, egress guard | TestClock in tests; no external network | Phase 5 regression: 60 tests PASS |
| Persistence integration | SQLite migrations/transactions, event store, media metadata, read model rebuild, recovery | Temporary workspace-local SQLite files | Phase 3: 32 tests PASS; media bytes and atomic filesystem write are Phase 5 |
| Temporal/scheduler | Window boundaries, missed windows, restart, duplicate/retry provenance, +1 to +7 day targets | TestClock in tests | Phase 2: core boundaries PASS (13 tests); restart and duplicate behavior await Phase 3 |
| Projection | Same inputs/rule/render version yield same logical artifact; browser constructor never called | Test-only dependency inspection; no network | Phase 4: deterministic digest, provenance, persistence, and browser separation PASS |
| Reconciliation | Valid/invalid hashes, timely/late, URL redirect, pending/unavailable/failure, immutable source artifacts, causal persistence | Actual local Chromium capture and controlled file tamper; no external website | Phase 6: included in 65-test PASS; includes capture finishing after the frozen window and bounded streaming integrity verification; see `PHASE_06_RECONCILIATION_TESTS.json` |
| Observation integration | Isolated Playwright context, actual screenshot, stored hash, capture-window gate, durable event chain, failure/retry, redirect/subresource policy | Controlled local page and real Chromium; no external website | Phase 5: included in 60-test PASS; see `PHASE_05_OBSERVATION_TESTS.json` |
| GUI/E2E | Request to immediate projection; visible distinction; responsive capture and restart recovery | Windows desktop | `NOT_RUN` — source not implemented |
| Live `TIMEANDDATE_RECONCILIATION_E2E` | Single actual T0; +150/+210 sec captures; no browser during projection; timestamps, hashes, reconciliation, restart | PhysicalClock + authorized World Clock | `BLOCKED` — capture permission required |
| Resource | Startup, Python + browser subprocess RAM, storage growth at documented workload | Windows host | `BLOCKED` — available RAM not measured |
| Windows package | Clean PyInstaller build, independent launch and persistence/capture/restart checks | Windows host | `NOT_RUN` — PyInstaller absent |
| Seven-day operational | Real targets, waits, restarts, no duplicates, evidence across actual elapsed horizon | Physical time over seven days | `NOT_RUN` — no elapsed-time evidence |

## Report format

Each run records run ID, UTC start/end, OS/Python/dependency versions, command, selected tests, exact status per test, failures and their disposition, artifact paths/hashes, external dependency outcomes, and whether the run is unit/integration/live/operational. A blocked test never becomes PASS after a retry unless the retry is separately executed and succeeds.
