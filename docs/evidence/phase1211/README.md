# Phase 12.11 evidence

- fixture-final contains the final source's local Chromium and offscreen Qt integration evidence.
- fixture contains an earlier preliminary integration run before the final workspace metadata wording correction.
- BUILD_MANIFEST.json and FROZEN_SMOKE.json describe the clean Windows build of a7b07d2.
- REGRESSION_SERIAL.log is the complete serial test output for that source commit.

All web content is a loopback fixture. The copied store contains image and JSON artifacts, not a complete SQLite workspace. Temporary absolute paths in the UI screenshot reflect the test workspace and are not usable after test cleanup.
