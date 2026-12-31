# Regression test report

Final clean source 799ba026f4d51e365e1ba0922f87d970f128f0bc. Windows 10 build 19045, Python 3.14.11, SQLite 3.50.4.

Command: python scripts/run_phase06_1_http_tests.py work/conditional-verified-regression.json

2026-12-28 20:10:09–20:13:15 UTC. PASS 266/266, 0 failures, 0 errors, 0 skipped. Full output work/conditional-verified-regression.log and machine-readable work/conditional-verified-regression.json.

The earlier run at b189e36 had one failure in test_navigation_and_rendering_timeouts. The isolated retry reproduced it. Commit 799ba02 changes only the local fixture timing to separate navigation and rendering timeouts reliably, retaining all stage and outcome assertions. The isolated test and final full suite passed.

Tests in tests/unit/test_v5_conditional.py
- A test_A_disabled_never_resolves
- B test_B_missing_snapshot_does_not_block_observation
- C test_C_complete_snapshot_is_published_and_verified
- E test_E_legacy_events_do_not_reactivate_disabled_pipeline

D uses the actual browser test described in PLAYWRIGHT_EXECUTION_EVIDENCE.md. C uses the existing verified snapshot renderer and a deterministic PNG fixture. Additional GUI, cancellation, persistence and recovery tests remain in the suite.

Windows packaged smoke PASS for filesystem UI, reconstruction, persistence and Chromium. Build source b189e36, with clean tree. Build manifest in dist/conditional-corrected/TMO-NEXT/BUILD_MANIFEST.json. EXE SHA-256 43ed30840cb6379f7b8dff2f282e34a70fc5f39b235d01565b37856c1806ad0e.
