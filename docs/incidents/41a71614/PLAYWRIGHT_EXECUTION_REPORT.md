# Playwright execution report

The isolated test tests/integration/test_runtime_execution.py::RuntimeExecutionTests.test_real_scheduled_browser_and_artifact uses an advancing test clock and a loopback HTTP fixture. It submits an isolated test capture, reopens SQLite, runs the production ObservationWorker and ObservationService, and uses the real ScopedPlaywrightCapture and scoped authorization handler. Only local network validation and proxy routing are adapted for the loopback fixture. The worker, browser launch, navigation, screenshot and storage are real.

Evidence is retained under work/runtime-execution-proof-reviewed. runtime-proof.json records capture fc20f14e-a184-401e-9626-989b748ae8a3, Chromium 145.0.7632.6, one fixture GET, authorization checks, the job identity, and UI verification. The database contains one each of V5CaptureDue, FactualCaptureFenceClaimed, V5CaptureClaimed, V5CaptureStarted, V5ObservedArtifactVerified and V5ObservationCompleted. Repeated dispatch did not create another claim.

Target 2026-12-28T21:13:40.928068+00:00
Physical capture timestamp 2026-12-28T21:13:43.536316+00:00
Measured deviation +2.608248 seconds. The test clock advances from a physical UTC anchor using monotonic elapsed time. This is a measured local test, not a guarantee of exact target execution.

The boundary test RuntimeExecutionTests.test_target_window_boundaries verifies no due event before target, one at target, inclusive window end, and missed after end. Both focused tests passed.

The UI test selects the PNG after showing the filesystem window, verifies the pixmap and OBSERVED status, and saves work/runtime-execution-proof-reviewed/filesystem-ui.png. The Qt offscreen environment renders some labels as square glyphs; the image panel is visible and the test checks the actual pixmap.
