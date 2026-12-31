# Corrective task gate

Technical reviewer: Esteban, separate AI reviewer, APPROVED for the corrected scope. The reviewer checked timezone handling, viewport classification, failed image decoding and origin authorization. The reviewer noted that script essentiality remains heuristic. Human Product Owner approval remains pending.

Focused tests: `python -m unittest tests.unit.test_local_time_and_dependencies tests.integration.test_temporal_projection -v` passed 16 tests. Real URL materialization and exact scaled UI pixel matching are recorded in [LIVE_INTEGRATION_EVIDENCE.md](LIVE_INTEGRATION_EVIDENCE.md).

Full regression: PASS, 285 tests, zero failures, errors or skips. [Result](REGRESSION.json).
Command: `python scripts/run_phase06_1_http_tests.py work/timezone-resource-final-regression.json`.
Run: 2026-12-28T23:07:52.613471+00:00 to 2026-12-28T23:11:42.584503+00:00.
Tested commit: `b9d6d4dca90001e385174e3ec732610b6eee8a6e`.
An earlier run found a zero-horizon compatibility error. The original inclusive pipeline boundary was restored, independently reviewed and the full suite rerun successfully. The GUI still requires a future instant.

Corrective technical gate: PASS for the tested scope. Product Owner progression remains pending.
Implementation commit: `cebd2ad656aa04e1e3b662c3a42a8a0e43937122`.



Windows package built successfully from a clean tree. [Build manifest](WINDOWS_BUILD_MANIFEST.json) and [packaged smoke](WINDOWS_PACKAGED_SMOKE.json) record the results. The packaged smoke covers Qt, persistence, the snapshot path and bundled Chromium. The real URL test was performed from source.
