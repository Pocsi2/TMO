# Gate 12.9.2.3 — Automatic reconciliation

Scope: local HTTP fixture, actual Chromium, test clock. Starting commit b55262a. No production code changes.

The production ObservationWorker dispatched the factual capture and subsequently called reconciliation without a manual reconciliation request. One test passed in 9.481s with retained evidence at dist/phase12923-fixture-c99eab1d. Run with PYTHONPATH=src;tests, QT_QPA_PLATFORM=offscreen and TMO_PROJECTION_EVIDENCE pointing to a new empty directory, using python -m unittest integration.test_temporal_projection.TemporalProjectionTests.test_worker_automatically_reconciles_factual_capture.

The test verifies event order, immutable projection, both input hashes, reconciliation output and difference artifact. Result PIXEL_DIFFERENT, 28800 of 1024000 pixels changed. Output policy OBSERVED_IMAGE_VERBATIM: reconciled image equals the factual image.

T: 2026-12-31T07:01:31.660987Z
K: 2026-12-31T07:00:35.035048Z
Observed: 2026-12-31T07:01:33.287541Z

Capture 3aea192e-6bf9-4732-a146-f7e4104dadfb, under the retained fixture captures/2026/12/31 directory.
Projection SHA256 b257d7b553341a03ec5502988fa08d46cc51ba49170b1b7ff5115253a97018c0
Observation and reconciled SHA256 e07c584f2eb105469ec5052f12761506a66d5c609947e5d0d17454ccd55eb652
Difference SHA256 183f271621a909512fc4e5d652fbd59f779921907db8dad6c04cb94f6543a61b

Events include V5CaptureScheduled, V5CaptureDue, FactualCaptureFenceClaimed, V5CaptureClaimed, V5CaptureStarted, V5ObservedArtifactVerified, V5ObservationCompleted, V5ReconciliationStarted, V5ReconciledArtifactVerified and V5Reconciled.

No public capture was executed. The El Universal worker and original artifacts were untouched. Gate 12.9.2.4 has not started. Independent review pending.

Separate AI evidence review APPROVED with limitations. See reconciliation-review.txt. Review did not independently execute tests or inspect the retained files. Application-level immutability was verified; filesystem tamper resistance was not tested.
