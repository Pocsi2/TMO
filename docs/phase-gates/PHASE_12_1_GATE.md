# Phase 12.1 — Temporal circuit and lifecycle audit

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED after correction
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

Scope is inspection of the V5 production path at 98c29a5166550c12fe0f244997de7fd0060634ab. No production changes. Product Owner authorized progression from 12.0 with "dale, avanza". Phase 12.0 received a separate AI evidence review APPROVED, limited to supplied evidence. The initial independent repository inspection was BLOCKED by the reviewer environment policy. No independent Git or test reproduction was performed by that reviewer.

## Execution circuit

~~~mermaid
flowchart TD
  G[Qt FilesystemWorkspace.submit] --> P[CapturePipeline.submit]
  P --> DB[(SQLite events)]
  P --> J[(Materialized JSON)]
  G --> Q[Qt timer every 500 ms]
  Q --> R[ReconstructionWorker.poll]
  R --> R1[Single executor thread]
  R1 --> S[SnapshotReconstruction.carry_forward]
  S --> L[Shared browser lock]
  L --> B[Playwright source capture]
  B --> V[Pixel regions and versions]
  V --> T[Resolve T with cutoff K]
  T --> M[Execute selected temporal model]
  M --> C[Raster compose and verify]
  C --> F[(Source, projection, manifest)]
  C --> DB
  Q --> D[CapturePipeline.poll_schedule]
  DB --> D
  D --> DB
  Q --> O[ObservationWorker.poll]
  DB --> O
  O --> O1[Single executor thread]
  O1 --> A[Durable capture fence]
  A --> L
  L --> B2[Playwright factual capture]
  B2 --> F2[(Observation PNG and manifest)]
  F2 --> DB
  F --> X[ObservationService.reconcile]
  F2 --> X
  X --> F3[(Reconciliation and difference)]
  X --> DB
  DB --> H[HistoryReader and CaptureTimeline]
  H --> UI[Viewer and explicit export]
  F --> UI
  F2 --> UI
  F3 --> UI
~~~

## Runtime boundaries

| Stage | Executable reference | Mechanism and limits |
|---|---|---|
| Submit | [v5_workspace.py:269](../../src/tmo/gui/v5_workspace.py#L269), [v5_pipeline.py:32](../../src/tmo/application/v5_pipeline.py#L32) | Qt signal calls submit, user confirms intent. Request and reconstruction events persist in SQLite. Observation registration is a distinct durable event. |
| Poll | [v5_workspace.py:656](../../src/tmo/gui/v5_workspace.py#L656) | Qt timer calls schedule and both workers. Polling requires the application process. |
| Reconstruction | [v5_worker.py:37](../../src/tmo/application/v5_worker.py#L37), [v5_reconstruction.py:89](../../src/tmo/application/v5_reconstruction.py#L89) | One executor with one tracked task. Current source capture occurs under shared browser lock. Source authorization and pre-target checks precede capture. |
| Resolution | [pixel_projection.py:95](../../src/tmo/application/pixel_projection.py#L95), [pixel_temporal_resolver.py:82](../../src/tmo/application/pixel_temporal_resolver.py#L82) | Extract strips, persist versions, choose observed versions valid at T and recorded by K. Unknown or conflicting versions block. Normal requests create versions from the current source. |
| Model | [temporal_models.py:58](../../src/tmo/application/temporal_models.py#L58) | Explicit preservation or authored reflection. Model outputs region operations. Reflection uses an effective instant and rule recorded by K. It does not predict news. |
| Render | [temporal_compositor.py:44](../../src/tmo/application/temporal_compositor.py#L44) | Direct call with layers. Qt raster operations produce PNG bytes. Publication and verification precede completion events. |
| Schedule | [v5_pipeline.py:438](../../src/tmo/application/v5_pipeline.py#L438), [scheduler.py](../../src/tmo/application/scheduler.py) | The capture window opens at T minus 10 seconds and closes at T plus 30 seconds. V5 waits until T to emit due. A poll or lock delay can miss the window. |
| Observe | [v5_observation.py:87](../../src/tmo/application/v5_observation.py#L87), [v5_observation.py:537](../../src/tmo/application/v5_observation.py#L537) | Worker checks authorization and registration, claims durably, then captures. Uncertain execution is not silently repeated. |
| Compare | [v5_observation.py:314](../../src/tmo/application/v5_observation.py#L314), [pixel_reconciliation.py](../../src/tmo/application/pixel_reconciliation.py) | Requires verified artifacts. Stores comparison separately. Reconciled image policy uses observed pixels. |
| Read and export | [capture_timeline.py:113](../../src/tmo/application/capture_timeline.py#L113), [projection_export.py:8](../../src/tmo/application/projection_export.py#L8) | Read verified persisted versions. Export writes a destination. Explicit cancellation is a separate command. |

## Durability and recovery

SQLite append_many uses an immediate transaction, with event identity, append sequence, occurrence and recording times, causation and idempotency keys. [SQLiteEventStore](../../src/tmo/infrastructure/sqlite_event_store.py#L234) persists causal edges. Files are published separately with a staged write and readback. An interruption between file publication and event commit can leave orphan files.

[HistoryReader](../../src/tmo/application/history_reader.py) reads events in append order and supports a recorded-time cutoff. CaptureTimeline folds the events into visible states. It checks artifact hashes on read. This path does not establish a continuously running background service.

## Failure boundaries

- Source capture failure blocks projection while the authorized observation can remain scheduled.
- A missed observation window is recorded without changing the target.
- A durable claim with insufficient evidence is treated as uncertain during recovery.
- Shared browser access can delay a due observation.
- The two executor queues have no explicit capacity at executor level. Application polling limits tracked work.
- Full history scans and decoded images can increase memory and latency with workload.

## Evidence

Phase 12.0 executed python -m unittest discover -s tests with PYTHONPATH=src and QT_QPA_PLATFORM=offscreen. 354 tests passed in 368.317 seconds. This audit inspected the call paths above. No additional tests or external captures were performed for 12.1. Prior scoped evidence is recorded in TEMPORAL_MODEL_CORRECTION_GATE.md and WORKSPACE_MODEL_SELECTION.md.

## Limits

The diagram represents reachable code paths. Physical timing, packaged execution at this HEAD and global cross-request version discovery remain unverified for this phase. Browser serialization provides mutual exclusion, with no guarantee of deadline priority. The historical Phase 11 certification remains tied to 746a9260afa329704faf88bdebd3adf847e4d1ce.

Independent review of this report and Product Owner authorization are required before Phase 12.2.


Subsequent review identified premature completion. The implementation was corrected to verify published artifacts before completion, with regression coverage. See Phase 12.5.

