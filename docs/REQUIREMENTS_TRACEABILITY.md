# TMO Requirement Traceability

This matrix maps the supplied authoritative harness to the design and implementation gate. `Design defined` does not mean implemented or tested.

| Requirement | Architecture/design evidence | Implementation gate | Status |
|---|---|---:|---|
| Physical UTC time, monotonic duration, TestClock only in automated tests | `TEMPORAL_MODEL.md`; `ARCHITECTURE.md` §4 | 2 | Design defined |
| Immutable target, capture window, +1 to +7 day scheduling | `TEMPORAL_MODEL.md`; decisions D-003/D-007 | 2, 8 | Design defined |
| Event Store, schema versioning, append-only facts, SQLite transactions, migrations | `ARCHITECTURE.md` §6–7; `EVENT_CATALOG.md` | 3 | Design defined |
| Causal DAG independent from chronological order; reject cycles | `ARCHITECTURE.md` §6; `EVENT_CATALOG.md` | 3 | Design defined |
| Immediate deterministic projection, provenance, no browser or fabricated future media | `ARCHITECTURE.md` §3/5/8; `DATA_PROVENANCE.md` | 4 | Design defined |
| Factual Playwright capture, isolated contexts, actual UTC, SHA-256 read-back verification | `ARCHITECTURE.md` §5/7/9; `DATA_PROVENANCE.md`; Phase 5 gate and evidence | 5 | Phase 5 implementation complete; awaiting gate approvals |
| Reconciliation preserves source artifacts and explains temporal/URL/integrity differences | `ARCHITECTURE.md` §8; D-002; Phase 6 gate and tests | 6 | Phase 6 implementation complete; awaiting gate approvals |
| Live `TIMEANDDATE_RECONCILIATION_E2E`, physical T0 and +150/+210 second captures | `TEMPORAL_MODEL.md`; `TEST_STRATEGY.md` | 7 | Blocked pending permission |
| Seven-day scheduler logic distinct from real elapsed-time certification | `TEMPORAL_MODEL.md`; `TEST_STRATEGY.md` | 8 | Design defined; not operationally verified |
| PySide6 request/projection/timeline/observation/reconciliation/monitor GUI | `ARCHITECTURE.md` §10 | 9 | Design defined |
| PyInstaller Windows build, data paths, browser runtime and independent EXE validation | `ARCHITECTURE.md` §7/10; `KNOWN_LIMITATIONS.md` | 10 | Design defined; not built |
| Resource target, one worker, bounded queue, disk media and actual measurement | `ARCHITECTURE.md` §2/5/12; `TEST_STRATEGY.md` | 2, 5, 9–10 | Design defined; RAM measurement blocked |
| Read-only historical replay, no side effects | `ARCHITECTURE.md` §1/5/6; `TEST_STRATEGY.md` | 3 | Design defined |
| Full regression, resource, live, and release certification evidence | `TEST_STRATEGY.md`; `KNOWN_LIMITATIONS.md` | 11 | Blocked pending permission |
| Security, no secrets/private browsing data in commits | `ARCHITECTURE.md` §9; `DATA_PROVENANCE.md`; `.gitignore` | all | Design defined; ongoing checks required |

## Explicit interpretation decisions

- Projection is structured request metadata rather than a screenshot. This avoids inventing future page content.
- Reconciliation compares facts and metadata. Visual similarity to unknown future page content is not meaningful in this MVP.
- `REPLAYED` is a read-only presentation state, never a factual observation or scheduler state.
- The `+1..+7 day` normal UI horizon coexists with a test-only short-delay integration entry point that still uses physical time and actual captures.
