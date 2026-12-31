# Temporal semantics audit — El Universal

## Independent verdict

LINEAR_TIME_LEAKAGE_DETECTED

Esteban, separate AI reviewer, reviewed the read-only SQLite records, files
and production call path. The verdict uses the requested criterion that a
present observation supplies the representation assigned to a future target.
The renderer genuinely reassembles pixels, and the manifest explicitly
declares carry-forward. There is no evidence of a falsely recorded factual
observation at T1. The finding concerns the semantic dependence on T0, not
a binary file copy or a hidden future observation.

## Scope and identity

Capture f35bb215-5c98-42c9-b643-12b813d4ede0
URL https://www.eluniversal.com.mx/
Target 2027-01-01T20:00:00+00:00 = 2027-01-01 14:00:00 UTC-06:00.
Workspace %LOCALAPPDATA%/TMO-requests/20270101-1400-c4f7d40562bf493fae26a700eee1559b
Capture folder captures/2026/12/30/f35bb215-5c98-42c9-b643-12b813d4ede0
All timestamps below are UTC with microsecond serialization. Precision of
serialization does not establish clock accuracy.

## Five timestamps

| Field | Value | Evidence and interpretation |
|---|---|---|
| request_created_at | 2026-12-30T23:17:06.375898+00:00 | Actual physical clock reading in V5CaptureRequested requested_at_utc |
| observation_started_at | 2026-12-30T23:17:06.942514+00:00 | V5ReconstructionSourceStarted operation event, a lower-bound proxy for browser work; actual navigation start was not persisted on this path |
| source_captured_at | 2026-12-30T23:17:11.699462+00:00 | Browser clock reading after screenshot returns, before storage, recorded in SourceCompleted captured_at_utc |
| projection_materialized_at | 2026-12-30T23:17:12.929237+00:00 | Stored reconstructed_at_utc is a pre-publication stamp. Actual materialization occurred later; V5ArtifactVerified occurred 2026-12-30T23:17:13.961541+00:00 and was recorded 23:17:13.964988Z |
| target_time | 2027-01-01T20:00:00+00:00 | User-selected coordinate persisted in request, schedule and manifests, not a capture time |

The source-start event precedes browser invocation. capture.py obtains a
navigation start clock value around page.goto, but this projection path
does not persist it through the source callback. Do not infer the exact
navigation time or a browser launch time from the operation event.
The source-completed event is at 23:17:11.878302Z. The source document
resource reports HTTP 200 and the final URL matches the requested URL.

## Lineage and artifact verification

V5CaptureRequested -> V5ReconstructionRequested and V5CaptureScheduled.
The schedule was registered at 2026-12-30T23:17:06.461283+00:00,
before source capture. Job identity is the capture ID followed by :observation.
V5ReconstructionResolving -> AccessAttemptReserved ->
V5ReconstructionSourceStarted -> AccessAttemptReleased ->
V5ReconstructionSourceCompleted -> V5ReconstructionInputsResolved ->
V5ArtifactWritten -> V5ArtifactVerified -> V5ReconstructionCompleted.
The request authorizes both operations. The source operation ID is
09d34709-70d8-4706-9e84-0bf6dc9a202a.
No factual observation or reconciliation was present in this capture
when audited. Manifest states SCHEDULED and WAITING_FOR_OBSERVATION.

| File relative to capture folder | SHA-256 |
|---|---|
| projection/source.png | 598cf3e0b783faeed39e7b13be1f8ae5a9b2ec6044d28fb3694e02d9fc1b66ec |
| projection/projection.png | 18ea71f9f96357435f993c4f4ba58436396bb83385da3dc925a3efc2a1b17444 |

Both images are 1280 x 800. Source is 312915 bytes, projection 347863 bytes.
Normalized Qt RGBA SHA-256 for both is
ae2692f7558656a041b48cf24510915edc7fad7bc52268eaf9f32dfc22b1d69c.
The prior chat displayed the projection file via the image viewer.
The workspace code loads the verified projection for the capture folder;
no independent record establishes that this particular GUI window displayed it.

## Production path and semantic finding

- v5_pipeline.py: submit persists intent and authorization, registers the
  job, and preserves the target and observation window.
- v5_reconstruction.py:89-218 invokes Chromium, checks the source timestamp
  precedes the target, verifies source bytes, and calls create_pixel_projection.
  capture.py:192-194 navigates; capture.py around the screenshot stage
  records the physical clock after taking the screenshot.
- pixel_projection.py:38-78 splits the single observed frame into two
  horizontal regions, creates versions with open validity and invokes the
  compositor after resolving for the requested target.
- pixel_temporal_resolver.py:78-114 selects observed versions valid at
  the target and known by the cutoff. Both selected versions originate
  at 23:17:11.699462Z, with no valid-until value. No T1 observation enters
  the selection.
- temporal_compositor.py reassembles the verified regions into a new
  raster. The composition manifest records two selected versions and
  SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET. Different PNG hashes reflect
  encoding differences; normalized pixels match exactly.
- v5_workspace.py:517-597 checks the committed hash and labels the image
  Proyectada desde T0 - estado conservado. It displays the persisted PNG.
  v5_observation.py handles future execution separately; projection and
  observation use separate artifact paths and verification.

The target participates in interval selection, but it cannot supply unknown
future content. With only the T0 frame and open validity, the result is the
current frame carried forward. No direct copy of the whole source PNG was
used on this path. The audit found no overwrite or substitution of an
observed timestamp with the target in the inspected records. The separate
legacy registered-snapshot branch in v5_reconstruction.py:20-75 preserves
registered PNG bytes; it was not used for this capture.

## Supplementary extended capture

3bc68385-994f-4883-97cf-a0d30f16dfd1 used the separate long workspace
%LOCALAPPDATA%/TMO-requests/20270101-long-406440a553dd46bab0b725cca4401a6e.
Source 2026-12-31T00:49:12.718277Z, projection stamp
2026-12-31T00:49:20.169236Z, verified event 00:49:28.130222Z.
Source SHA-256 1d4ce399db7f70a2895683d717590f149751b7c9fcb53b198de6a6040a76fead,
projection SHA-256 77ebea76491f5ac73892059e4c826c05b786a022a2499303c45f9afba030ad98.
Normalized RGBA hash b101c881fd74a32ebbcbfe40d67eba5e804feb27151afbe4c83c8d76a237dad1.
The 1280 x 8192 supplementary observation job was cancelled after
projection; the original job was left intact.

## Reproduction

Open the workspace tmo.sqlite3 using sqlite3.connect(path.as_uri() +
"?mode=ro", uri=True). Query events by aggregate_id, ordered by
append_sequence. Read request.json, reconstruction.json, manifest.json and
composition_manifest.json as JSON without loading through the application.
Hash both PNGs with hashlib.sha256. Decode with QImage and compare
pixel_digest from tmo.application.pixel_decomposition. Inspect the
selected_versions and their validity intervals in the composition manifest.
No browser or scheduler invocation is required.

## Limitations

The verdict distinguishes an explicit carry-forward assumption from
factual future knowledge. It does not establish that the future page
will match the projection. No production code, scheduler, records or
artifacts were modified during this audit. Corrective implementation is
not authorized by this diagnostic report.
