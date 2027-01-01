# Phase 12.11.1 — Actual request trace

Diagnostic only. Source inspected at 1ca4148b21924f2af0daa6ec3caa0928f4862f2d, branch feature/phase-07-live-verification. No new capture was created.

## Identity and evidence

Capture 8db4d059-7966-4bfe-b856-57aeb04af480, URL https://www.eluniversal.com.mx/. The workspace is %LOCALAPPDATA%/TMO/projection-tests/universal-20270101-1400. Its capture directory is captures/2027/01/01/8db4d059-7966-4bfe-b856-57aeb04af480. All paths below are relative to that directory.

- request.json: requested_at_utc 2027-01-01T05:55:02.358539+00:00, target_utc 2027-01-01T20:00:00+00:00, observation authorized, CAUSAL_SCENE_MODEL v1.
- composition_manifest.json: source observation 2027-01-01T05:55:09.696499+00:00, K 2027-01-01T05:55:10.307357+00:00, T 2027-01-01T20:00:00+00:00, effective model CAUSAL_SCENE_MODEL, execution EXECUTED, scene PROJECTED.
- manifest.json: same capture ID, projection MATERIALIZED, observation SCHEDULED. Durable job 8db4d059-7966-4bfe-b856-57aeb04af480:observation. No factual target image was established by this audit.
- projection/source.png SHA-256 da68173be339d72456f3528296d0b28f5432992e799afeee19c8a9f9f8f06c71
- projection/projection.png SHA-256 4e9358c9d5c280dae7ffc14fcb0d1b803d9c7c7721f17ed6ef263a525fbe637f
- Both images decode to 1280 x 4000. Qt RGBA8888 normalized SHA-256 for each is fd54eb54bd61a3f3cdf5f7265462810beb919415fca2fc0684f792ec5ba0ebbf. Pixel mismatch count 0 / 5,120,000. PNG encoding hashes differ despite equal decoded pixels.

## Origin and call path

The assistant created this request via work/phase1211/run_universal_projection.py, not the GUI. That script explicitly supplied keep-upper and keep-lower PRESERVE_STATE rules and submitted them to CapturePipeline.submit. It was not an extracted evolution model from the user. No evidence shows an earlier user-supplied model being replaced or normalized. The script selected preservation because it had no declared evidence of future changes.

CapturePipeline.submit persisted V5CaptureRequested, V5ReconstructionRequested and V5CaptureScheduled. The independent supervisor worker invoked SnapshotReconstruction.carry_forward in src/tmo/application/v5_reconstruction.py. It acquired a real browser source, recorded SourceStarted and SourceCompleted, then passed K, T and the request model to create_pixel_projection. v5_pipeline.scene_authority bound the rules to the persisted request event. pixel_projection.render_causal_projection called scene_evolution.render_scene and plan_scene. split_horizontal created two 2000-pixel-high strips. Both rules executed, leaving geometry and visibility unchanged, and the existing raster compositor rendered the layers. The resulting PNG was written and verified. The UI select_file path loads verified persisted bytes as a QPixmap.

The request event 5f9ca29a-57f0-48fd-92f2-bcc1f0b3eae9 was the authority for both inline rule revisions. keep-upper revision 1 hash c93ed2c3c4a5d349913c7fec3553f3e34e57b31f70f76da750e3eec10871ee4d, keep-lower revision 1 hash f653a845e88cae0a8d9807908efe7776c20e332e2a315b0b7c5edefef15fd357. Both decisions EXECUTED with trigger_signal true. Each element classified PRESERVED. There were no external catalog revisions used.

SQLite read-only inspection found V5CaptureScheduled c988b884-f5c6-4165-99f0-842fd7c6d8bf, SourceCompleted eb60dd1b-2a57-422e-bdd2-da2d5731c91d, InputsResolved 22f58726-c92f-44e5-b4b7-c0ef329b33f6, ArtifactVerified db2b2a92-4c0a-4877-a240-a86826946542, and ReconstructionCompleted 8a36b4d3-7a05-494d-a342-873cf9733202. Their aggregate and correlation IDs match the capture ID. The observation remained scheduled at inspection. No event or artifact was rewritten.
