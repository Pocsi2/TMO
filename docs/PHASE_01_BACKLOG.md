# Phase 1 — Architecture Backlog

| ID | Objective / scope | Dependencies | Responsible role | Acceptance / verification | Status |
|---|---|---|---|---|---|
| P1-01 | Extract requirements and resolve wording conflicts among the copied harness/devguide | Phase 0 PASS | Technical Lead | Traceable requirements and decisions | PASS |
| P1-02 | Define domain model and lifecycle invariants | P1-01 | Technical Lead / Temporal Systems | Projection, observation, reconciliation, replay are distinct and testable | PASS |
| P1-03 | Define services, module boundaries, and browser isolation | P1-01 | Technical Lead / Media Engineer | Projection path cannot invoke browser; observation owns factual capture | PASS |
| P1-04 | Define UTC coordinates, capture windows, and immutable target semantics | P1-01 | Temporal Systems Engineer | Target, execution, capture, and processing timestamps distinct | PASS |
| P1-05 | Define versioned event contracts and causal DAG rules | P1-02–04 | Infrastructure Engineer | Event envelopes, causation/correlation, idempotency, replay rules documented | PASS |
| P1-06 | Define SQLite persistence, media storage, and provenance | P1-05 | Infrastructure Engineer | Transaction and artifact integrity design documented | PASS |
| P1-07 | Define projection, observation, reconciliation, and read-model contracts | P1-02–06 | Media Engineer | No future factual claims; immutable artifacts and evidence references | PASS |
| P1-08 | Define PySide6 UI and Windows packaging/resource boundaries | P1-03–07 | GUI/Release Engineer | 4 GB target, one browser worker, writable paths, recovery described | PASS |
| P1-09 | Define layered test strategy and verification matrix | P1-01–08 | QA Engineer | Automated/live/elapsed-time limits explicit; TestClock restricted | PASS |
| P1-10 | Independent architecture review and corrections | P1-01–09 | Team Lead / Independent Reviewer | Independent reviewer APPROVED; human Team Lead APPROVED | PASS |
| P1-11 | Gate report, checkpoint, and Phase 2 activation | P1-10 | Engineering Orchestrator | Mandatory criteria pass; Team Lead approval; verified remote commit | PASS |
