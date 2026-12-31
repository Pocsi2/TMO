# Phase 6.1 corrective backlog

| Task | Role | Dependency | Acceptance and evidence | State |
|---|---|---|---|---|
| Audit checkout and prior gates | Engineering | None | Inspect Git, guide, gate records and live failure | DONE |
| Correct concurrent reconciliation | Implementation | Audit | Two simultaneous identical calls persist one record; synchronized integration test | DONE |
| Verify regression | QA | Correction | `python scripts/run_phase06_1_tests.py`, 67/67, no skips | DONE |
| Review corrective gate | Supervisor | Verification | Project Owner authorized Phase 7 in the review conversation | DONE |
