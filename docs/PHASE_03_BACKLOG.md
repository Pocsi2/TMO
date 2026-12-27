# Phase 3 — Persistence and Recovery Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P3-01 | Versioned additive SQLite migrations | Versions 1–3 apply, upgrade from v1, WAL/busy timeout/foreign keys configured, future schema refused | PASS |
| P3-02 | Append-only event envelope and durable sequence | UUID, type, aggregate, schema, occurrence/recording UTC, canonical JSON, cause/correlation, idempotency | PASS |
| P3-03 | Atomic event batch and causal edges | Request/schedule/projection batch has one transaction; failure leaves no partial events; missing parent rejected | PASS |
| P3-04 | Idempotency and duplicate prevention | Identical replay returns prior record; changed content/media conflicts; duplicate event ID rejected | PASS |
| P3-05 | Media metadata transaction | Every verified event matches metadata request, attempt, hash, size, and PASS result; failed insert rolls back event | PASS — independent review correction and tests |
| P3-06 | Rebuildable request status view | Rebuild is repeatable and derived only from immutable event history | PASS |
| P3-07 | Restart recovery inspection | Reopen preserves events and classifies interrupted/verified-unfinalized attempts without fabricating completion | PASS |
| P3-08 | Full regression run and evidence | Phase 2 regressions and Phase 3 integration tests; machine report; no external network | PASS |
| P3-09 | Independent review and correction | Review source, tests, transaction boundaries, recovery, and evidence | IN_PROGRESS |
| P3-10 | Gate decision and verified checkpoint | Mandatory tests PASS, independent review and human Team Lead APPROVED, remote SHA verified | BACKLOG |

## Scope boundary

This phase persists media metadata but does not write screenshot bytes or verify a real capture; that is Phase 5. Recovery reports incomplete attempts and verified-but-unfinalized records without automatically launching a browser. SQLite history and read models are durable; scheduler/browser continuation remains for later application integration.
