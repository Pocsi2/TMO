# Gate 12.9.2.2 — Observation lifecycle reliability

Starting commit 6a36d62149ca51b5f5c553218766d11ffadbe8fb. No production code changed in this gate. Added two tests in tests/unit/test_v5_observation.py.

Existing tests cover authorization, restart after claim, concurrent dispatch, interrupted fence, missing evidence rejection, missed window and reconciliation preservation. New tests cover browser lock contention without a physical capture or duplicate claim, and shutdown/reopen with the same pending job and target.

The contention test confirms an explicit V5ObservationFailed after lock acquisition times out. It does not establish automatic retry after the window expires. The browser factory is instantiated before lock acquisition; capture is not invoked when the lock is unavailable.

Command with PYTHONPATH=src;tests and QT_QPA_PLATFORM=offscreen:
python -m unittest unit.test_v5_observation integration.test_v5_observation integration.test_runtime_execution integration.test_temporal_projection.TemporalProjectionTests.test_immediate_projection_then_factual_observation_and_replay integration.test_temporal_projection.TemporalProjectionTests.test_model_export_preserves_scheduled_observation_and_reconciles integration.test_temporal_projection.TemporalProjectionTests.test_explicit_observation_cancellation_is_separate

19 passed in 33.989s, before adding the shutdown test. Then python -m unittest unit.test_v5_observation: 14 passed in 5.487s including shutdown. The initial contention test incorrectly asserted that the factory was never called; it was corrected to assert capture was not called.

Local fixtures and test clocks are distinct from the scheduled public observation. No new public capture or live worker intervention. The existing PID 19680 holds the workspace lock and runs previously loaded code. No real observation is claimed here.

Status: PASS for tested lifecycle scope, independent review pending. Gate 12.9.2.3 has not started.

Additional local Chromium integration test test_verified_browser_media_recovers_after_commit_interruption passed in 6.658s. It interrupts the first commit after PNG and manifest persistence, verifies recovery without a second claim, and checks the original projection and observation hash.

Esteban's separate AI evidence review APPROVED the tested lifecycle scope before this additional test. It did not independently execute commands. See lifecycle-review.txt. No real public observation or release certification is claimed.
