# Playwright execution evidence

Actual local Chromium 145.0.7632.6, controlled loopback HTTP fixture. The test-only clock advances to the target after physical time reaches it. ObservationWorker dispatches through the real browser capture path. Qt verifies and displays the committed PNG.

Test tests/integration/test_v5_submission.py::SubmissionBrowserTests.test_T07_T08_scheduled_worker_captures_and_verifies_png passed. A separate run retained its local evidence under work/conditional-playwright-evidence/daa93d22-bc5a-4827-9b65-0f5e4aaa67e7/captures/2026/12/28/ee65c047-4bef-4b77-b3ca-cbddfcbd8f9f/.

Observed.png: 1280 x 800, 10317 bytes.
SHA-256 3f13b23543c04085dfcb66df80dec088ee59d6adec4ccbed6ab1bc5feb3b9ed1
Target 2026-12-28T20:05:22.939667+00:00
Captured 2026-12-28T20:05:27.855411+00:00

The test verified PNG decoding, dimensions, SHA-256, observation.json, manifest linkage, OBSERVED status, NOT_APPLICABLE reconciliation, and the UI pixmap. Repeated dispatch produced one claim. This evidence is local fixture media. No El Universal screenshot was captured.
