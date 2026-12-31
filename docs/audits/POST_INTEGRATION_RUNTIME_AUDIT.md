# Post-integration runtime audit

## Verdict

PARTIAL_INTEGRATION. The actual runtime executed deterministic bitemporal
pixel selection and raster composition under the carry-forward rule. No
separate foresight model was discovered or invoked in this request. The
projection is INFERRED preservation, not evidence of future content.
The observation was registered and then explicitly cancelled by the export
invocation. It was not rejected by the scheduler. This is a diagnostic review;
no new capture, production edit, scheduler edit or dependency was made.

## Evidence boundary

Capture 9fd14cee-b622-46f7-867c-bf0dc8613f53. Read SQLite with URI mode=ro
under C:/Users/HP/AppData/Local/TMO-projection-exports/d3a2ccdc-5d3c-44d6-81f7-afcf2d218935.
Inspect captures/2026/12/31/<capture>/request.json, manifest.json,
reconstruction.json, composition_manifest.json, projection/source.png and
projection/projection.png. Pixel region and version files are under the same
root. The actual export was created by an isolated programmatic invocation
of CapturePipeline.submit and ReconstructionWorker.run, not the GUI.
The prior invocation explicitly supplied strategy and authorization, then
called cancel_observation in its finally block and did not run an
ObservationWorker. The stored request alone does not encode the caller identity.

## Runtime trace

| Step | Code and inputs | Output and evidence |
|---|---|---|
| GUI | gui/v5_workspace.py submit/create_request maps PROJECT_AND_SCHEDULE to explicit carry-forward and authorization | Not executed for this export; programmatic call used instead |
| Intent | application/v5_pipeline.py CapturePipeline.submit(url, target, authorize_observation=True, request_reconstruction=True, projection_strategy=CARRY_FORWARD_LAST_OBSERVATION, capture_mode=EXTENDED_VIEWPORT, extended_height=4000) | V5CaptureRequested, V5ReconstructionRequested; target 2027-01-01T20:00:00Z |
| Registration | CapturePipeline.register_observation | V5CaptureScheduled, job 9fd14cee-b622-46f7-867c-bf0dc8613f53:observation |
| Strategy | v5_worker.ReconstructionWorker.run -> v5_reconstruction.SnapshotReconstruction.perform | Explicit request strategy dispatches carry_forward; no failure fallback |
| Source | SnapshotReconstruction.carry_forward -> ObservationService.browser -> Playwright | V5ReconstructionSourceStarted/Completed; actual observed 2026-12-31T03:39:20.798456Z, Chromium 145.0.7632.6 |
| Knowledge | pixel_projection.create_pixel_projection(source, target, observed_at, known_at) | split_horizontal extracts two observed pixel regions; PixelRegionVersion.create and persist_version record open validity; K 2026-12-31T03:39:21.345220Z |
| Selection | pixel_projection.render_pixel_versions -> pixel_temporal_resolver.resolve_versions(versions,T,K,region_ids) | Two INFERRED SELECTED LATEST_VALID_OBSERVATION; rule carry-forward/1, open intervals |
| Composition | temporal_compositor.compose(layers,size,T) | Raster canvas and pixel replacement from verified regions; assumption SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET |
| Persistence | SnapshotReconstruction.carry_forward, verify_published | V5ReconstructionInputsResolved, V5ArtifactWritten, V5ArtifactVerified, V5ReconstructionCompleted; source/projection PNG and manifest |
| Future | register_observation succeeded; export finally calls cancel_observation(operator_confirmed=True) | V5ObservationCancelled after completion; no V5CaptureDue/Claimed/Completed |
| Publication | manifest.json materialized from events | reconstruction RECONSTRUCTED, observation CANCELLED, reconciliation WAITING_FOR_OBSERVATION; user-facing export said not scheduled |

Manifest source SHA-256 c7ce9e674b1f5db43eddd6c7f77f2660aa072cb604a052bf28beaa4ed1ebc999
and projection SHA-256 26acc36d3d7f3248a353549d456657f339c537287ee79063ec0686d23e2ac786.
Dimensions 1280 x 4000; document scroll height 23591. The source and projection
hashes differ in encoding; the manifest records normalized pixel comparison.
Neither differing bytes nor matching pixels establish future knowledge.

## SQLite timeline

Append sequences 1-3 requested, reconstruction requested, scheduled at
03:39:13 UTC on 2026-12-31. 4 resolving, 5 access reserved, 6 source started,
7 access released, 8 source completed at 03:39:21. 9 inputs resolved at
03:39:24, 10-12 artifact written/verified/completed at 03:39:27, 13 observation
cancelled at 03:39:27. Request metadata and manifest confirm authorization
was true at submission. Registration preceded source capture. Cancellation
was intentional in the caller, not an exception or missing authorization.

## Knowledge Pool runtime matrix

| Capability | Highest observed status | Evidence / limitation |
|---|---|---|
| T and validity intervals | INVOKED_AT_RUNTIME | resolve_versions tests target in [from,until) |
| Bitemporal knowledge | INVOKED_AT_RUNTIME | K filters observed and recorded times; K in manifest |
| Deterministic simulation time | NOT_IMPLEMENTED | Deliberately excluded by approved scope; no SimPy |
| Temporal state transitions | INVOKED_AT_RUNTIME | Event transitions and carry-forward selection; no domain dynamics model |
| Versioned pixel regions | INVOKED_AT_RUNTIME | Two persisted version records, selected_versions |
| Temporal scene resolution | INVOKED_AT_RUNTIME | Pixel region selection and ordered raster layers, one source version per region |
| Deterministic composition | INVOKED_AT_RUNTIME | compose uses verified region artifacts and target |
| Causal dependency resolution | INVOKED_AT_RUNTIME | Event causal edges and layer dependency validation; no distinct foresight dependency planner demonstrated |
| Reproducibility manifests | INVOKED_AT_RUNTIME | composition manifest records versions, decisions, hashes and rule |
| Independent foresight model | NOT_IMPLEMENTED | Knowledge Pool references and model discussion do not provide a separate runtime model |

Existing tests in test_pixel_temporal_resolver.py, test_pixel_projection.py,
test_pixel_reconciliation.py and test_temporal_projection.py cover selection,
rendering and reconciliation; prior regression reported 346 OK. This audit
did not rerun tests or establish execution of any additional model. Knowledge
Pool research and governance documents are DOCUMENTED_ONLY where no concrete
runtime subsystem is identified. No simulation is claimed or required.

## Root cause and corrective design

The requested workflow selected carry-forward explicitly. The production
resolver selects available observed versions; with only one source version
per region it preserves current pixels as INFERRED. There is no discovery
or model execution step beyond this rule. The export caller cancelled the
registered observation after obtaining the projection. Projection completion
is distinct from request lifecycle completion; the final export message
accurately stated no future observation remained scheduled, but the request
contract and UI do not provide a separate model-execution status.

Proposed only: retain T/K resolver, pixel compositor, event store, artifact
verification, scheduler and reconciliation. Introduce an explicit strategy
capability/decision record with requested and effective rule, availability,
reason and model-executed status, and expose projection, observation and
reconciliation independently. If no model is available, classify carry-forward
as preservation/inference; require an approved evidence-backed deterministic
rule before claiming a temporal reconstruction. Make observation cancellation
or omission an explicit caller choice and report durable registration or
cancellation accurately. No new foresight model or external capture is proposed
without a defined source of future-effective evidence.

## Acceptance tests to authorize later

- Explicit carry-forward yields INFERRED and never claims model execution.
- Missing model produces an explicit unavailable decision without silent fallback.
- Different T/K select valid observed versions, including boundary/conflict cases.
- Projection succeeds while authorized observation registration is independently verified;
  cancellation remains visible and is never reported as SCHEDULED.
- Replay reproduces bytes and provenance without network access; reconciliation
  preserves both originals and reports missing observations as pending.
- Verify status JSON, UI and persisted events agree for each operation.

Preserve existing artifacts and histories. Juan may implement only after
Product Owner authorization. Independent Esteban review is a separate decision.
