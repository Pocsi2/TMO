# Regression test report

Source commit 8951180852621f8719803c2cd54b00843c7a3c33, clean working tree. Windows 10 build 19045, Python 3.14.11, SQLite 3.50.4.

Command: python scripts/run_phase06_1_http_tests.py work/submission-final-regression.json

2026-12-28 19:49:13–19:52:37 UTC. PASS, 262 tests, 0 failures, 0 errors, 0 skipped. Full output and machine-readable results are in work/submission-final-regression.log and work/submission-final-regression.json.

Focused tests in tests/unit/test_v5_submission.py

- T01 test_T01_primary_gui_confirmation_registers_job
- T02 test_T02_reconstruction_optional
- T03 test_T03_draft_has_no_job
- T04 test_T04_declined_confirmation_cannot_authorize
- T05 test_T05_restart_recovers_same_job
- T06 test_T06_duplicate_gui_submission
- T09 test_T09_gui_statuses_and_cancelled_dispatch and test_T09_gui_renders_each_lifecycle_state
- test_registration_failure_is_durable_and_retryable
- test_interrupted_registration_recovers_on_poll

T07/T08 tests/integration/test_v5_submission.py::SubmissionBrowserTests.test_T07_T08_scheduled_worker_captures_and_verifies_png uses real Chromium on a loopback fixture, verifies the PNG and manifest hash, and displays it in the UI. GUI tests use Qt offscreen with confirmation responses controlled by the test. T10 is the full regression above.

Windows build command: python scripts/build_tmo_windows.py with TMO_DIST_DIR set to dist/submission-corrected. Build manifest at dist/submission-corrected/TMO-NEXT/BUILD_MANIFEST.json. Packaged --smoke passed UI, reconstruction, persistence and Chromium. EXE SHA-256 a9bfdc642aed2339b267d76d954f407e775cdb4880bcc9f3f0fed2012c6477ee.
