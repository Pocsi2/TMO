# v5 Phase 2 test report

Implementation commit: 2d50a01d7680ef0f664b3fff1afd0e45093fa728.

Windows 10, Python 3.14.11, SQLite 3.50.4. Qt offscreen. Execution 2026-12-28 05:30:30–05:32:29 UTC.

- `python -m unittest discover -s tests/unit -p test_v5_workspace.py -v` — 9 PASS, 0 FAIL.
- `python scripts/run_phase06_1_http_tests.py work/v5-phase2-accepted-regression.json` — 217 PASS, 0 FAIL, 0 errors, 0 skipped. [Result](PHASE_2_REGRESSION.json).

Tests cover GUI submission, real folders and metadata, restart, duplicate identity, immutable targets, scheduler due/missed decisions, bounded worker, durable retries and pre-claim storage failure recovery. GUI tested through Qt offscreen. No live website or reconstruction rendering was tested in this phase. Resource profiling remains Phase 5.
