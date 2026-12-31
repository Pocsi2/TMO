# Gate 12.9.2.4 — Controlled regression

Starting commit 16cf3fda7036fcbd35005c76415d8b86ae1dfdc9. Added a GUI heartbeat integration test; no production code changes.

Full regression: 367 tests passed in 467.078s. Command: PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, python -m unittest discover -s tests.

Separate reruns (overlap the full suite and must not be added to its count):
- Observation lifecycle: 17 tests passed, unit.test_v5_observation, integration.test_v5_observation, integration.test_runtime_execution.
- Reconciliation: 2 tests passed, test_worker_automatically_reconciles_factual_capture and test_model_export_preserves_scheduled_observation_and_reconciles.
- GUI and Windows: 4 tests passed, integration.test_pixel_workspace_native, integration.test_temporal_navigator_native, test_real_browser_worker_keeps_ui_responsive_and_measures_memory, test_gui_timer_runs_during_local_observation_and_reconciliation.
- Of these, two native Windows Qt subprocess probes ran with QT_QPA_PLATFORM=windows. The browser responsiveness tests used offscreen Qt and local Chromium fixtures.

The new GUI test retained 95 timer ticks and a maximum 497.26ms gap in one local observation/reconciliation run. Evidence: gui-timing.json and dist/phase12924-gui-496bdc48. It does not establish a strict latency guarantee or manual native visual acceptance.

Logs and individual commands are in the adjacent evidence files. Tests use local fixtures and test clocks where applicable. No public capture was initiated. PID 19680 was not changed. The public observation is still scheduled for its original target.

Status PASS for controlled regression, pending independent evidence review. Gate 12.9.2.5 has not started.

Separate AI evidence review APPROVED with limitations. See regression-review.txt. The reviewer did not independently execute tests. Gate 12.9.2.5 remains pending Product Owner authorization.
