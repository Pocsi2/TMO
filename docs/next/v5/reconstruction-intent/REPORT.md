# Reconstruction intent correction

The previous primary action always requested reconstruction unless saving a draft. The current source did not reproduce a false value from the primary action. Drafts and explicit API requests could produce false. The UI lacked a selectable observation-only workflow and an explicit summary of the operations.

Capture Workspace now offers projection plus future observation and future observation only. The selection is captured for confirmation and passed to request creation. Drafts remain a separate non-executable action. Projection controls are disabled for observation-only requests.

The GUI integration tests submit a target one day ahead against a local HTTP fixture. Real Chromium materializes the projection. Tests inspect the persisted authorization flags, strategy, job registration, PNG dimensions and SHA-256, and verify the observation-only choice produces no projection.

Local evidence is in work/intent-evidence-20261229-v2/intent-proof.json and workspace.png. The fixture is isolated and no external website was tested. Full regression results follow after execution.
