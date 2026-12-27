# Phase 6.2 — Stage 3 failure assessment

Status `PASS`. Stage 3 user decision `APPROVED` received at the Stage 3 review checkpoint. Reviewer identity and independent findings were not separately verified. Stage 2 was approved by the user with `APPROVED` in response to the review request. No separate reviewer identity or detailed findings were supplied.

`access_forensics/assessment.py` produces a canonical SHA-256 fingerprint from sanitized origin, stage, status, error class and outcome. Failed capture sessions persist `AccessFailureFingerprintGenerated` and `RootCauseAssessmentRecorded` with causal links. The assessment prioritizes main-document and explicit access failures over incidental subresource errors. An HTTP 403 establishes the response status while the underlying cause remains `UNKNOWN`. Proxy socket refusal and resolver errors can establish a cause limited to the tested proxy operation.

Fresh command `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_2_STAGE3_REGRESSION.json` exited 0, 81/81 passed, zero failures/errors/skips on Windows 10, Python 3.14.11 and SQLite 3.50.4. [Evidence](PHASE_6_2_STAGE3_REGRESSION.json) records timestamps and base commit `3f6e7d1f62b98fe3e62a60c8df25495cc9ec6b4f`. Tests cover stable fingerprints, redacted inputs, scoped refusal and persistent 403 assessment. No external capture occurred.

Stage 4 privacy/retention and export work, Stage 5 fixture matrix, Stage 6 reporting, Stage 7 performance and Stage 8 harness integration remain outstanding. Stage 4 may proceed under the recorded user decision.
