# Phase 12.9.0 — Baseline and incident

HEAD 38f3d1fe821ea3cb5e540f391fc0c761a52bbcba; branch feature/phase-07-live-verification matched its remote tracking branch, clean at inspection. Historical candidate 1595d53; subsequent commit 38f3d1f adds evidence and documentation.

The original incident is dist/projections/el-universal-2027-01-01-553c15f7. composition_manifest.json records PRESERVATION_MODEL v1 EXECUTED, INFERRED, CARRY_FORWARD_LAST_OBSERVATION, observation_scheduled=false. Source SHA256 2d93e7c2a60798353722d9a28a7202431cb069560fa2b847a0b4c6a707915c8a; projection SHA256 eba71909d7073297b9a667f8f531420887b8364fb9a78d3725548bcbbdd914d7. Normalized pixels equal. Target 2027-01-01T20:00:00Z and K 2026-12-31T06:11:06.164942Z are in temporal_coordinates. The upper-level *_utc values use -06:00 offsets representing the same instants. SQLite events count is zero. No request authorization or V5CaptureScheduled exists. No recapture was performed.

## Root cause and production path

The incident directly invoked ObservationService.browser().capture() and create_pixel_projection(), then wrote PNGs and the manifest. It did not call CapturePipeline.submit. This bypassed request persistence and scheduling. It was not a cancelled scheduled job.

The normal GUI FilesystemWorkspace.submit calls selected_temporal_model and CapturePipeline.submit. The GUI currently exposes preservation and pixel transformation; the registry and compositor also support DECLARED_REGION_SWAP_MODEL. Pipeline validates temporal_model, stores it in V5CaptureRequested and registers V5CaptureScheduled after authorization. ReconstructionWorker invokes SnapshotReconstruction, which calls create_pixel_projection with the persisted model. ObservationService independently handles due capture. Review v5_workspace.py, v5_pipeline.py, temporal_models.py, v5_reconstruction.py and pixel_projection.py.

## Minimal plan

Expose the existing swap model and its rule reference, recorded and effective times in the existing GUI. Validate aware timestamps, cutoff and geometry through the existing model contract. Display selected and effective model and classification. Verify exact persisted request and manifest, independently authorized scheduling and restart. Test through the GUI and local browser fixture, keeping original incident untouched. No scheduler redesign or new registry.

## Gate

Baseline inspection complete. Independent review and owner authorization required before implementation. The supplied harness ends mid-sentence at Gate 12.9.1; later sections were not supplied.

## Reproduction and evidence references

- git status -sb and git rev-parse HEAD returned the branch and commit above before creating this report. Current untracked file is this report.
- git log -2 --oneline shows 38f3d1f and 1595d53. Historical gate: docs/phase-gates/PHASE_12_8_GATE.md and docs/PHASE_12_GATE_REGISTER.md.
- Incident: dist/projections/el-universal-2027-01-01-553c15f7/composition_manifest.json, source.png, projection.png and tmo.sqlite3. Read SQLite in mode=ro and count events; Get-FileHash source.png and projection.png -Algorithm SHA256.
- Code: src/tmo/gui/v5_workspace.py selected_temporal_model and submit; src/tmo/application/v5_pipeline.py submit, register_observation and authorize_observation; src/tmo/application/temporal_models.py validate_model_spec and execute_temporal_model; src/tmo/application/v5_reconstruction.py carry_forward.
- The prior projection script invoked browser and compositor directly. Its SQLite was initialized without request events. No existing capture was modified.
- The supplied attachment ends at line 208. Only 12.9.0 and the visible 12.9.1 tasks can be evaluated. Review so far is a separate AI evidence session, without independent command execution. Owner advancement is pending.
