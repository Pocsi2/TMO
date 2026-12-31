# Regression test report

Verified source commit 30dbd1d5a2094f48d5e336e7526e3a6018065480, clean working tree. Windows 10 build 19045, Python 3.14.11, SQLite 3.50.4. Run 2026-12-28 19:32:04–19:34:57 UTC.

Command: python scripts/run_phase06_1_http_tests.py work/v5-final-regression.json

Result: PASS, 251 tests, 0 failures, 0 errors, 0 skipped. Full output REGRESSION_TESTS.log and machine-readable REGRESSION_RESULTS.json are adjacent. The script discovers all tests under tests. Network-dependent tests use local fixtures or mocks. No external site validation was performed.

A: unit.test_v5_incident_correction.IncidentCorrectionTests.test_A_unauthorized_survives_restart_without_dispatch
B: test_B_explicit_authorization_appends_without_mutating_request and test_legacy_schedule_does_not_imply_consent
C: integration.test_v5_observation.LiveTemporalFixtureTests.test_real_browser_reconstruction_observation_reconciliation_replay uses real Chromium on a loopback HTTP fixture, via ObservationWorker.
D: test_D_blocked_reconstruction_does_not_block_observation
E: unit.test_v5_reconstruction.ReconstructionTests.test_complete_deterministic_and_restart and test_gui_displays_only_committed_verified_image
F: the integration test above verifies distinct reconstruction and observed bytes, hash, reconciliation, causal history and read-only replay.
G: unit.test_v5_observation and integration.test_v5_crash_recovery exercise interrupted claims, duplicate dispatch and recovery at publication boundaries. Additional GUI consent, optional reconstruction and expiry tests are in unit.test_v5_incident_correction.

The test artifacts are created in temporary directories and removed after execution. No screenshot exists for the original incident. The packaged offline smoke passed filesystem UI, reconstruction, persistence and Chromium; see PACKAGED_SMOKE.json. Build provenance is in BUILD_MANIFEST.json.
