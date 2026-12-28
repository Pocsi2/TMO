# Corrective changelog

Production source b189e36fc56eb69cf5299e999ecabe18bb432390.

- src/tmo/application/v5_pipeline.py honors the immutable request flag in state, readiness, transition and revalidation. A disabled reconstruction cannot be activated later on the same request. Reconciliation is NOT_APPLICABLE with no blocker reason. Legacy reconstruction events remain in the audit history and are identified in the manifest.
- src/tmo/application/v5_worker.py and v5_reconstruction.py guard execution, recovery and source resolution. src/tmo/application/v5_observation.py skips reconciliation when it was not requested.
- src/tmo/gui/v5_workspace.py shows separate lifecycle states and verified artifact labels. Revalidation is enabled only for a blocked requested reconstruction. Historical images, if present, remain identifiable.
- Tests cover disabled and enabled paths, legacy events, restart, actual Chromium capture and image display. The previous test permitting later activation was updated to enforce the clarified immutable opt-out contract.

No original incident events, targets or jobs were edited. The corrected Windows executable is dist/conditional-corrected/TMO-NEXT/TMO-NEXT.exe. Its source build is b189e36; subsequent 799ba02 changes only the test fixture.
