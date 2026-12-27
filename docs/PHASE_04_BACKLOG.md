# Phase 4 — Deterministic Projection Backlog

| ID | Work item | Acceptance / evidence | Status |
|---|---|---|---|
| P4-01 | Pure structured ProjectionEngine | Explicit inputs only; no clock, database, browser, or network dependency | PASS |
| P4-02 | Stable logical digest and rule versions | Equivalent inputs/evidence/causal refs/versions yield same SHA-256 digest; rule or evidence changes alter it | PASS |
| P4-03 | Unobserved artifact and evidence provenance | PROJECTED status, request/window/anchor, versions, known refs, causal deps; no page text/screenshot | PASS |
| P4-04 | Projection persistence migration | Version 4 projection artifact table, request lookup, persisted digest verified on read | PASS |
| P4-05 | Immediate atomic request workflow | CaptureRequested, CaptureScheduled, ProjectionGenerated and artifact commit in one SQLite transaction | PASS |
| P4-06 | Safe uncertain retry | Existing committed projection returned for same request; changed request/evidence conflicts; no duplicates | PASS |
| P4-07 | Full regression and projection tests | Determinism, provenance, persistence, atomic rollback, browser separation, and prior phase regressions | PASS |
| P4-08 | Independent review and corrections | Reviewer checks source, persistence, tests, and non-factual representation | IN_PROGRESS |
| P4-09 | Gate decision and remote checkpoint | Mandatory tests PASS, independent review and human Team Lead APPROVED, remote SHA verified | BACKLOG |

