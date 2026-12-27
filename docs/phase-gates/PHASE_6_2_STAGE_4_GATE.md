# Phase 6.2 — Stage 4 privacy and retention

Status `PENDING_REVIEW`. Stage 3 user decision `APPROVED` recorded. Independent reviewer identity was not separately verified.

Centralized allowlisting filters diagnostic fields at collection and export. URLs are reduced to origins. Derived JSON and Markdown exports use unique names in an explicitly supplied directory. Explicit retention pruning only considers recognized export pairs. Defaults are 30 days and 100 exports. Immutable events and factual media are outside this pruning interface.

Fresh command `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_2_STAGE4_FINAL_REGRESSION.json` exited 0, 83/83 passed, zero failures, errors or skips. Windows 10, Python 3.14.11, SQLite 3.50.4. [Final evidence](PHASE_6_2_STAGE4_FINAL_REGRESSION.json) records the execution timestamp and base commit `0eacd0aac3cc75a110efae78365adb85ca0f6aa0` with uncommitted Stage 4 changes. [Earlier run](PHASE_6_2_STAGE4_REGRESSION.json) is preserved.

Tests exercise synthetic secrets, export sanitization and pruning without touching unrelated files. Local regression includes controlled local browser testing. No external network or external screenshots were used. No screenshot paths or SHA-256 media values apply to this privacy gate.

Limitations include operator-managed OS directory permissions and explicit pruning. Full fixture coverage, reporting and performance verification remain scheduled for subsequent stages.

Next permitted action is Team Lead review of Stage 4. Stages 5–8 and Phase 7 remain gated.
