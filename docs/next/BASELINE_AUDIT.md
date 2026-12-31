# TMO Next — Phase 0 baseline audit

Baseline source `1622d683ba811e8c1c4babcdf8eed363539cfd28`, branch feature/phase-07-live-verification. The v0.1.0 release was certified at 9a781a6 under its recorded scope. The intervening commit changes the two governing documents. No production implementation is changed by this audit.

## Inventory

| Capability | Existing implementation | Decision |
|---|---|---|
| Event Store | SQLiteEventStore, transactional append, projections and causal_edges | Reuse; extend schema for composition versions. |
| DAG | Causal event predecessors in sqlite_event_store.py | Reuse lineage; add typed media dependency graph. Event edges alone do not resolve media. |
| Scheduling | TemporalScheduler and DesktopDispatcher polling | Reuse physical window and fence; GUI process must run to dispatch. |
| Clocks | SystemPhysicalClock, SystemMonotonicClock | Reuse. TestClock remains test-only. |
| Browser | BrowserObservationProvider, Playwright capture and scoped authorization | Reuse at due time only; projection must not launch it. |
| HTTP | HostAdmission, resilience and access forensics | Reuse including scoped recovery and redaction. |
| Media | MediaStore and ProviderArtifactStore, SHA-256 readback | Reuse immutable artifacts; add composition references. |
| Reconciliation | ReconciliationService verifies evidence and appends records | Adapt to append a new composition version after verification. |
| Replay | HistoryReader.replay and seek filter persisted events by recorded time | Reuse read-only; add media state resolution for target and knowledge time. |
| GUI | PySide6 Workspace, request form and event tables | Extend with actual visual composition preview and version selection. |
| Tests | Unit and integration suite including browser fixtures, recovery and Windows dispatch | Preserve; add focused TMC tests. |

## Baseline execution

`python scripts/run_phase06_1_http_tests.py work/next-phase0-regression.json` passed 190/190, zero failures, errors or skips. Windows 10, Python 3.14.11, SQLite 3.50.4. [Evidence](BASELINE_REGRESSION.json) records UTC times and clean source. Local tests include controlled fixtures and mocks. No new external capture was performed.

The certified release waived clean Windows and four manual accessibility checks. Seven days of physical operation and 4 GB total-system compatibility remain unverified. Phase 0 does not extend the prior certification.

## Decision

Audit complete for review. No production code or dependencies added. Independent technical review and Project Owner approval are recorded in [Phase 0 review](PHASE_0_REVIEW.md). Phase 1 is eligible.
