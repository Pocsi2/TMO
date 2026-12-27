# Phase 6.3 — Multi-provider observation gate

Overall status PENDING_REVIEW. Movement 0 was approved by the user. Movement 1 is implemented locally and awaits independent Team Lead review. Phase 7 remains BLOCKED.

| Movement | Status | Evidence and decision |
|---|---|---|
| 0 — Baseline | PASS | User APPROVED [audit](../audits/PHASE_6_3_BASELINE_AUDIT.md) at checkpoint 52b42c0. |
| 1 — Provider contract | PENDING_REVIEW | `domain/provider_contracts.py`; five focused tests and 110/110 regression. Independent decision pending. |
| 2–15 | NOT_STARTED | Follow the approved baseline sequence. |

## Movement 1 evidence

The protocol declares capability, authorization, inspection, observation, retrieval, provenance and health interfaces. Immutable declarations distinguish browser screenshots, manual screenshots, HTTP documents, structured API evidence and discovery. Exact type matching prevents implicit substitution. Authorization checks are separate from capability declarations and verified checks require an evidence reference.

`python -m unittest unit.test_provider_contracts -v` with `PYTHONPATH=src;tests` passed 5/5. `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_3_MOVEMENT_1_REGRESSION.json` passed 110/110, zero failures, errors or skips. [Regression evidence](PHASE_6_3_MOVEMENT_1_REGRESSION.json) records the base commit 52b42c07a16b44f1212ee66d298413109f6b4ab2, working tree, UTC timestamps and Windows/Python/SQLite versions.

## Limits and risks

The protocol and metadata are declarations. A digest field does not verify artifact bytes. Runtime provider adapters, source authorization enforcement, selection, persistence, capture fencing and reconciliation integration remain for later movements. No external access or screenshot was performed. Source-specific authorization remains unverified.

## Review

Team Lead decision NOT_RECORDED. An independent reviewer must inspect the contract and tests and record APPROVED, REJECTED or RETURN_FOR_CORRECTION. Next movement is 2 after approval. Final Phase 6.3 approval and separately documented external permission are required for Phase 7.
