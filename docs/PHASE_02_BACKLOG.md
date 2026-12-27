# Phase 2 — Temporal Core Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P2-01 | Implement aware UTC and monotonic clock interfaces with OS adapters | Wall clock normalizes to UTC; monotonic API is elapsed-only | PASS |
| P2-02 | Implement immutable request, UTC target, and frozen capture window | Exact -10/+30 second policy; aware values only; all construction paths enforce +1 to +7 day target horizon | PASS — invariant fix and direct construction tests |
| P2-03 | Implement deterministic scheduler decision boundaries | WAIT before window, DUE at inclusive boundaries and inside, MISSED only after close | PASS |
| P2-04 | Cover physical/monotonic clocks and temporal boundaries with automated tests | No network; deterministic boundary tests; TestClock confined to tests | PASS |
| P2-05 | Persist machine-readable run evidence and update handoff | Phase 2 report records actual environment, tests, status, and limitations | PASS |
| P2-06 | Independent review and correction | Reviewer checks implementation, boundaries, tests, and TestClock scope | IN_PROGRESS — one constructor invariant finding addressed; re-review pending |
| P2-07 | Gate decision and remote checkpoint | All mandatory tests PASS, independent review and human Team Lead APPROVED, remote SHA verified | BACKLOG |

## Deliberate scope boundary

The scheduler currently makes a pure temporal decision for a request and an injected physical clock. Persistence, durable missed-event recording, restart recovery, and duplicate prevention are Phase 3 responsibilities. It does not sleep or launch browser work. The application must not construct `TestClock` or disable the normal +1 to +7 day product horizon.
