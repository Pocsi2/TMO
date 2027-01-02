# Phase 12.11.2 — Test evidence

Windows, Python 3.14, PySide6, Qt offscreen. Local Chromium fixtures only.

- python -m unittest tests.unit.test_semantic_evolution tests.unit.test_projection_transparency tests.unit.test_scene_evolution tests.unit.test_v5_reconstruction tests.unit.test_v5_submission — 56 PASS.
- python -m unittest tests.unit.test_historical_semantic_diagnostic with TMO_PHASE_1211_1_ROOT pointing to the original local store — 1 PASS.
- Independent AI review ran tests.integration.test_temporal_projection.TemporalProjectionTests.test_causal_scene_browser_projection_replays_and_observes — 1 PASS, with isolated fixture manifest tampering.

Historical read-only result: 2 eligible and executed rules, 0 effective changes, 2 preserved, 0 simulated or inferred, semantic change false, PRESERVATION_ONLY. Both images are 1280 x 4000, with 0 / 5,120,000 normalized pixel mismatches. Source SHA-256 da68173be339d72456f3528296d0b28f5432992e799afeee19c8a9f9f8f06c71. Projection SHA-256 4e9358c9d5c280dae7ffc14fcb0d1b803d9c7c7721f17ed6ef263a525fbe637f. Both normalized hashes fd54eb54bd61a3f3cdf5f7265462810beb919415fca2fc0684f792ec5ba0ebbf.

Full regression: PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, TMO_PHASE_1211_1_ROOT set to the original local store. python -m unittest discover -s tests -q — 429 tests, OK, 475.552 seconds, no skips reported. The historical fixture and the additional blocked-diagnostic browser test are included.

The first full run reported 427 tests and one ERROR in test_start_reuse_and_restart_owned_worker due to a supervisor ownership timeout. The isolated retry passed, followed by the successful full run above. The cause of the transient timeout was not established. Raw logs remain local outside Git.

Focused additional test: tests.integration.test_temporal_projection.TemporalProjectionTests.test_causal_missing_rule_persists_blocked_diagnostic_without_cancelling_job — 1 PASS. It exercises a real local browser and verifies that a blocked projection leaves the scheduled job intact.
