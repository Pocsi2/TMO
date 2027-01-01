# Phase 12.9.3.0 — Projection execution audit

Status: audit complete; corrective implementation NOT_RUN. Architecture verdict: PARTIAL_INTEGRATION. Independent AI review: REJECTED for a claim of independent foresight. Product Owner authorization for 12.9.3.1: PENDING. No human certification is implied.

## 1. Baseline

Repository inspected at C:\Users\HP\Documents\Codex\2026-12-26\read-and-follow-docs-tmo-harness. Branch feature/phase-07-live-verification, HEAD 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Working tree clean before this report. Local main 7c3e940 is stale. git ls-remote --heads origin main feature/phase-07-live-verification returned main a91c4a7a5d8dda72714a9077db689843b7f2ccf1 and feature 5571a6d7cff6518ed141bbb902a9a1850418efbb; local feature was ahead 12. fc5fe960caff207f15da80d874be4e10850d617b and 5571a6d are ancestors of HEAD (merge-base --is-ancestor exit 0). Remote main object not present locally; ancestry of that remote tip could not be established without fetching. Latest merge shown by git log --merges -5 was 7bb379f. HEAD includes later detached-worker and Windows startup work. No fetch, source changes, dependency changes, process restarts or external captures performed in this audit.

## 2. Production call path

Paths below are relative to src/tmo.

* gui/v5_workspace.py:96-118,263-278,280-303,321-340: selection and confirmation lead to create_request; preservation returns None from selected_temporal_model. Projection workflow sets outer strategy CARRY_FORWARD_LAST_OBSERVATION; explicit transform and swap carry a version and rule coordinates.
* application/v5_pipeline.py:32-107 submit validates and persists request and authorization, and schedules independently when authorized. matching_submission:205 onward compares request attributes including model spec; audit does not prove every concurrent reuse case.
* Reconstruction dispatch invokes application/v5_reconstruction.py:89 carry_forward. It obtains a real browser source, verifies resources and invokes create_pixel_projection at :185-187 with source capture time, target, clock-derived K and request model spec. Browser failure prevents a valid projection.
* application/pixel_projection.py:98 onward creates pixel regions and versions from the captured source. render_pixel_versions:43 onward resolves target and cutoff, calls execute_temporal_model and composes the selected operations via the raster compositor; persistence verifies output and records manifest metadata.
* application/pixel_temporal_resolver.py:82-140 filters evidence by observation and recorded times at K and validity at T. application/temporal_models.py:20-110 discovers, validates and executes a versioned model. None becomes PRESERVATION_MODEL v1. Transformation and swap require an authored rule, effective instant and recorded time at or before K. Operations are REUSE, REFLECT_X or PLACE_REGION depending on model and T. Swap requires two equal adjacent unmasked regions.
* Workspace reads the persisted projection artifact for display. The manifest records selected versions and operations. MATERIALIZED confirms a persisted projection; it does not by itself establish foresight.
* Scheduler registration is separate in v5_pipeline.py; cancellation is an explicit cancel_observation call at :197. The isolated export described below called it after materialization. The audit did not test live GUI rendering or scheduler execution.

## 3. Actual inspected execution

Capture 4305fbff-ca41-4774-bcf2-c3b221c7743d, isolated export root C:\Users\HP\AppData\Local\TMO-Exports\projection-0972dd18e92a4ad69870bb8c6a303750. This is the 13:00 local request, not the earlier 14:00 request. Files under captures/2027/01/01/4305fbff-ca41-4774-bcf2-c3b221c7743d/.

request.json: requested_at_utc 2027-01-01T01:27:08.248134+00:00; submitted 2027-01-01T13:00:00-06:00; T 2027-01-01T19:00:00+00:00; source and observation authorized true, reconstruction true. Source observed 2027-01-01T01:27:16.606882+00:00; K 2027-01-01T01:27:17.547065+00:00; projection created 2027-01-01T01:27:21.887752+00:00. All precision is recorded microseconds, not a claim of clock accuracy.

composition_manifest.json records selection PRESERVATION_DEFAULT_OR_EXPLICIT, effective PRESERVATION_MODEL v1, EXECUTED, INFERRED, two REUSE operations, and SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET. Two 1280x2000 regions are placed at (0,0) and (0,2000). The output is independently rasterized, with no non-identity temporal transformation. source.png and projection.png are both 1280x4000. Actual SHA-256 source b440b8a5fe7f0ea402a872b759a982e29762b029935b39d7293768ea1fde0777; projection be337f56d70a3b53ec65472c917d769d80b2e7ac271f3f0f712d0093a4a44aaf. Manifest reports equal decoded RGBA hash cf7bc813c0ccab4c4e7dec6cb21ecfe3a73fa1005f7e79b466cb12e31438a2d9. Independent file hashing and PNG header dimensions verified. Distinct PNG byte hashes do not demonstrate different pixels.

manifest.json records CANCELLED, no job or captured timestamp in final observation details. SQLite events include V5CaptureScheduled and V5ObservationCancelled. The isolated export explicitly cancelled observation after materialization via cancel_observation(operator_confirmed=True); this was an export workflow decision, not proof of scheduler failure. No production observation occurred in this audit. The final reconciliation label WAITING_FOR_OBSERVATION is misleading after cancellation.

## 4. Findings and limits

Preservation is the default when no model spec is supplied, including the inspected export. The outer carry-forward strategy is not the executed model identity. The compositor did run and preservation is legitimate under the stated assumption. An arbitrary future news page remains unknown. There is no evidence of independent foresight in this capture. Explicit transformation and swap models exist but require declared rules. Model execution alone cannot substantiate a prediction.

The export was run directly through ReconstructionWorker and cancelled the isolated observation after materialization; its execution is not evidence that the GUI or production scheduler cancelled anything. Original artifacts and event records remain untouched. No actual GUI screenshot was collected in this audit. No tests were run in this read-only gate; existing test definitions are not execution evidence.

## 5. Risks and minimal corrections

Keep requested and effective model, selection source, operations, T/K, source hash, output hash and assumptions visible separately. Distinguish preservation from transformation in user-facing status. Require explicit rule metadata and reject unavailable models; never silently fall back on failed execution. Keep observation lifecycle independent of export, and report cancellation consistently. Do not alter historical artifacts or scheduler timing.

## 6. Next gate acceptance (12.9.3.1, authorization required)

Define a contract distinguishing selected, executed, preserved, transformed, unavailable and failed. Verify through production entry points that explicit model identity and version survive submission, deduplication, persistence and execution. Test default preservation, transformation before/at effective time, post-K rule rejection, unavailable model rejection and exact expected pixels on an asymmetric fixture. Confirm immutable source, reproducible output and independent scheduled observation. Capture actual test commands, results and GUI evidence at the appropriate later gate. Review by an independent reviewer before further progression.

## 7. Review

Rodrigo-style AI temporal review confirmed preservation and explicit-rule distinction. Separate Esteban-style AI review rejected an independent foresight claim and confirmed partial integration. These are AI code and artifact reviews, not independent human certification. No implementation authorization is inferred. STOP at gate 12.9.3.0.
