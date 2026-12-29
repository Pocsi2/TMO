# Reconstruction intent correction

The previous primary action always requested reconstruction unless saving a draft. The current source did not reproduce a false value from the primary action. Drafts and explicit API requests could produce false. The UI lacked a selectable observation-only workflow and an explicit summary of the operations.

Capture Workspace now offers projection plus future observation and future observation only. The selection is captured for confirmation and passed to request creation. Drafts remain a separate non-executable action. Projection controls are disabled for observation-only requests.

The GUI integration tests submit a target one day ahead against a local HTTP fixture. Real Chromium materializes the projection. Tests inspect the persisted authorization flags, strategy, job registration, PNG dimensions and SHA-256, and verify the observation-only choice produces no projection.

Local evidence is in work/intent-evidence-20261229-v2/intent-proof.json and workspace.png. The fixture is isolated and no external website was tested. 

## Regression

Commit 1f6a6e3d426af9fb8d997f56c70dd505cf1b63ce: 294/294 PASS, 0 failures, 0 errors, 0 skipped. Command: python scripts/run_phase06_1_http_tests.py work/reconstruction-intent-regression.json. Windows 10, Python 3.14.11, SQLite 3.50.4. Started 2026-12-29T00:16:00.468103+00:00, finished 2026-12-29T00:20:30.139945+00:00. The log contains six legacy Qt timer tracebacks for removed temporary databases despite unittest success.
