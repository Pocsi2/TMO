# TMO CYBERNETIC CIRCUIT MAP v1

## Scope and finding

Diagnostic audit of the V5 Capture Workspace path at commit 98c29a5166550c12fe0f244997de7fd0060634ab. No production changes or external captures. The circuit is a local desktop application using direct calls, thread executors, SQLite events and filesystem artifacts. The projection is a deterministic rendering of available pixels. A future target selects evidence under rules; it does not supply future facts.

The diagrams describe code paths, not a claim that a particular live website was captured during this audit. IMPLEMENTED means code exists, INVOKED_AT_RUNTIME means a production call path reaches it, and VERIFIED_BY_TEST refers to the tests listed below. These labels can coexist. PARTIALLY_IMPLEMENTED and UNKNOWN mark limits of the evidence.

## A. Complete information flow

~~~mermaid
flowchart TD
  U[User URL, target, intent and consent] --> G[Capture Workspace]
  G --> P[CapturePipeline.submit]
  P --> S[(SQLite event stream)]
  P --> M[Materialize JSON views]
  G --> Q[Qt timer polls pipeline and workers]
  Q --> R[ReconstructionWorker]
  R --> B[Playwright source capture now]
  B --> F[(Source PNG and pixel regions)]
  F --> T[Resolve versions at target T and cutoff K]
  T --> E[Execute selected model]
  E --> C[Raster compositor]
  C --> V[(Verified projection and manifest)]
  Q --> D[Scheduler due decision]
  S --> D
  D --> O[ObservationWorker and durable claim]
  O --> B2[Playwright factual capture]
  B2 --> W[(Verified observation)]
  V --> X[Compare and reconcile]
  W --> X
  X --> Y[(Reconciliation and differences)]
  V --> UI[Read-only timeline and viewer]
  W --> UI
  Y --> UI
  UI --> EX[Explicit export of verified projection]
  EX --> OUT[(Export destination)]
  S --> UI
~~~

The two browser operations share a lock. The scheduler and workers are polled while the Workspace is running. The target is a coordinate for projection and a separate deadline for factual observation.

## B. Message flow

~~~mermaid
sequenceDiagram
  participant G as Qt Workspace
  participant P as CapturePipeline
  participant DB as SQLite
  participant R as ReconstructionWorker
  participant O as ObservationWorker
  participant B as Browser lock and Playwright
  G->>P: submit URL, target, flags
  P->>DB: append request and reconstruction events
  P->>DB: register observation event
  G->>P: materialize request view
  G->>P: poll_schedule on Qt timer
  G->>R: poll, submit run to executor
  R->>P: transition and perform
  R->>B: capture current source
  R->>DB: source and composition evidence
  R->>P: complete verified projection
  G->>P: poll_schedule at target
  P->>DB: append CaptureDue
  G->>O: poll and submit dispatch
  O->>DB: claim before browser
  O->>B: capture within window
  O->>DB: observation verified and completed
  O->>DB: reconciliation when both exist
~~~

Arrows represent calls or persisted records, not a network bus. SQLite records are durable messages in the sense that workers inspect them on polling. Executor tasks are in-process futures, not durable queue entries. The timeline viewer reads history and verified files. Export reads a verified version and publishes to a separate destination.

| Transport | Actual mechanism | Code |
|---|---|---|
| GUI to application | Direct Python calls, Qt signals and timer | [Workspace](../../src/tmo/gui/v5_workspace.py#L269), submit, create_request, poll |
| Application to worker | Events inspected by poll, then ThreadPoolExecutor.submit | [ReconstructionWorker](../../src/tmo/application/v5_worker.py#L37) |
| Worker to resolver | Direct synchronous calls inside worker | [SnapshotReconstruction](../../src/tmo/application/v5_reconstruction.py#L89), carry_forward |
| Resolver to compositor | Direct calls with selected versions and Layer objects | [pixel projection](../../src/tmo/application/pixel_projection.py#L41) |
| Scheduler to observation | Persisted V5CaptureDue, then polling and executor submission | [pipeline](../../src/tmo/application/v5_pipeline.py#L438), [observation](../../src/tmo/application/v5_observation.py#L537) |
| Persistence | SQLite transactions and file writes with readback | [event store](../../src/tmo/infrastructure/sqlite_event_store.py#L234), [publication](../../src/tmo/infrastructure/v5_snapshots.py#L83) |
| Export and display | Direct read and write, no scheduler command | [export](../../src/tmo/application/projection_export.py#L8), [timeline](../../src/tmo/application/capture_timeline.py#L113) |

Playwright controls a Chromium subprocess through its own protocol. TMO does not implement a separate application message broker or inter-process event bus on this path. Asyncio.run drives browser coroutines in the worker thread.

## C. Buffer and memory map

~~~mermaid
flowchart LR
  DB[(SQLite events and WAL)] --> Poll[Python event lists]
  Poll --> R[One reconstruction task]
  Poll --> O[One observation task]
  R --> Lock[Shared browser lock]
  O --> Lock
  Lock --> Chrome[Chromium and Playwright]
  Chrome --> Bytes[PNG bytes in memory]
  Bytes --> Qt[QImage and canvas]
  Qt --> Buf[QBuffer PNG encoder]
  Buf --> Disk[(Immutable files)]
  Disk --> Viewer[QImage and QPixmap viewer]
~~~

| Holding area | Writer / reader | Bound and overflow | Lifetime / restart |
|---|---|---|---|
| Reconstruction executor and pending map | ReconstructionWorker.poll / future.result | One worker and one pending task by application policy; executor itself has no explicit queue bound | Memory only; recovery scans persisted requests |
| Observation executor and future | ObservationWorker.poll / dispatch | One worker and one tracked future; executor has no explicit queue bound | Memory only; recovery examines durable claims, does not repeat uncertain captures |
| Browser lock | Projection and observation / both | One holder; source waits up to 15 seconds, observation waits up to min(remaining window, 30 seconds) | Process memory; no lock survives restart |
| Resource diagnostics list | carry_forward resource callback / source event | Up to 2,049 entries, then overflow flag | In memory until event persistence; no independent recovery |
| Browser and network buffers | Playwright / capture service | Browser-managed; navigation default timeout 15 seconds. Not a proven total memory cap | Process memory, lost on exit |
| Raster buffers | Qt QImage, QPainter, QBuffer / encoder and viewer | PNG limit 32 MiB, 8,192 per dimension and 16 million pixels; compositor also caps layers at 256 and aggregate pixels at 16 million | Memory copies released with objects; persisted PNGs are recoverable |
| SQLite event lists | list_events / pipeline, timeline, workers | No explicit global list size bound; full scans can grow with history | Lists are temporary, events persist |
| SQLite WAL and transactions | SQLite / connections | WAL enabled, busy timeout 5 seconds by default; no application disk quota demonstrated | SQLite recovery; contention can time out |
| Artifact staging | publish_once / filesystem | Temporary same-directory file, fsync, hard-link publication and readback; errors propagate | Temporary file removed in finally under normal exception handling; crash may leave orphan |
| Source, regions, projection and manifests | projection pipeline / replay and UI | Content-addressed regions can be reused; no global retention or quota demonstrated on this path | Persistent files; missing or corrupt data fails verification |
| Forensic records | ForensicSession / event writes | 1–256 records, default 256; excess counted as dropped | Memory until persisted; diagnostic retention differs from event history |
| Legacy CaptureWorker | asyncio lock and pending counter | Default 4, range 1–32; rejects excess | Separate older workflow, not the V5 Workspace executor |

The narrow BrowserLayerAdapter also has a single worker and nonblocking slot, bounded asset bytes and pixels at 16 million each. It can decline layout publication. It is used for optional factual inventory, not a required semantic decomposition of the source projection. Its deadline and asynchronous shield can leave a bounded write finishing without a bound digest in the event. The source capture uses pixel strips.

## D. Temporal windows

~~~mermaid
flowchart LR
  A[Request accepted] --> B[Source captured now]
  B --> C[Projection at target T using knowledge K]
  C --> D[Wait]
  D --> E[T minus 10 seconds: window opens]
  E --> F[T: V5 poll permits due]
  F --> G[T plus 30 seconds: window closes]
  G --> H[Later poll: missed if not claimed]
~~~

- The fixed capture window is inclusive from T−10 s to T+30 s. TemporalScheduler.evaluate returns DUE at window start, but V5 poll_schedule explicitly waits until T before persisting due. The observation dispatcher also checks the target. Polling and lock contention can delay execution.
- Product target validation in domain/temporal.py permits +1 to +7 days. The V5 pipeline's submit method itself accepts now through +7 days, and local GUI validation must be assessed separately. This is a horizon, not a stream window.
- The pixel resolver queries target T and knowledge cutoff K. Only observed versions recorded by K and valid in the half-open interval [valid_from, valid_until) are eligible. Open-ended versions can carry forward. Future observations cannot leak into earlier K.
- No sliding or session stream windows are implemented in this path. No general rolling retention policy was established. A browser session is an isolated execution context, not a stream session window.
- The V5 Qt timer is 500 ms. It is a polling cadence, not a guarantee of capture at the exact instant. Closing the app stops polling; reopening can recover durable pending work or mark a closed window missed.

## E. Event store and replay

~~~mermaid
flowchart TD
  R[V5CaptureRequested] --> S[V5CaptureScheduled]
  R --> P[V5ReconstructionRequested]
  P --> A[SourceStarted and SourceCompleted]
  A --> I[InputsResolved]
  I --> V[ArtifactWritten and ArtifactVerified]
  S --> D[V5CaptureDue]
  D --> F[Durable fence and CaptureClaimed]
  F --> C[CaptureStarted and ObservationCompleted]
  V --> J[ReconciliationStarted]
  C --> J
  J --> K[ReconciledArtifactVerified and V5Reconciled]
  R --> H[HistoryReader]
  K --> H
  H --> T[CaptureTimeline view and seek]
~~~

This is a simplified causal map. The actual event sequence also includes resolving, rendering, verifying, access and fence events. An event's causation_id and additional causal_edges encode predecessors. The reconciliation start binds the observation cause and the reconstruction predecessor. Do not infer causality from timestamps alone.

EventEnvelope contains UUID event_id, event_type, aggregate_id, schema_version, occurred_at_utc, payload, correlation_id, optional causation_id and idempotency_key. SQLite adds append_sequence and recorded_at_utc. The sequence is the replay order, and the two timestamps describe occurrence and persistence separately. An idempotency key is unique within an aggregate. SQLite append_many uses BEGIN IMMEDIATE and commits or rolls back the batch. WAL is enabled.

HistoryReader.replay reads the aggregate in append order. seek filters by recorded time, then CaptureTimeline.view folds events into statuses, versions and graph nodes. read_version verifies the persisted image hash and PNG dimensions before display. JSON request/manifest files are materialized views, not a replacement for the event stream. There is no general periodic checkpoint compactor in this path. Artifact manifests and pixel versions support verification and replay; file publication and database commit are separate operations, so an interruption can leave files requiring recovery.

## F. Projection and reconciliation feedback

~~~mermaid
flowchart LR
  S[Source observed now] --> P[Projected pixels at T]
  P --> C[Compare verified artifacts]
  O[Independent factual observation at T] --> C
  C --> R[Reconciliation and difference map]
  O --> V[Observed region versions]
  V --> K[Persisted evidence for eligible later queries]
  P --> E[Read-only export]
  R --> U[Timeline viewer]
  P --> U
  O --> U
~~~

Reconciliation preserves the original projection and observation. The current reconciled image policy is OBSERVED_IMAGE_VERBATIM, with separate comparison evidence. Pixel comparison can measure changed regions and bounded patch displacement hints; it cannot identify semantic news changes. Observed region versions are persisted during reconciliation. Automatic global discovery of all prior region versions for every new request was not established: the normal create_pixel_projection path creates versions from its current source.

Export_projection reads a verified projected version, writes an external destination and checks the hash. It has no cancellation call. Cancellation is a separate pipeline command. The local integration test below verifies the scheduled job survives export and reopening. A failed projection does not itself cancel the observation.

## G. Beginner guide and critical review

A buffer is a temporary tray for data. A durable store is a notebook that survives closing the program. The scheduler watches the notebook for a due request. The compositor places verified image pieces on a canvas. The resolver chooses which recorded pieces are eligible at T given what was known by K. A model can preserve pixels or apply an explicitly authored transformation. Reconciliation compares what was projected with what was later observed.

| Component | Classification | Evidence and boundary |
|---|---|---|
| GUI, submission, event registration | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Workspace model tests and local integration |
| Worker transport | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | In-process polling, durable event recovery |
| Fixed capture window | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Scheduler and V5 target check |
| Pixel extraction and version selection | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Two horizontal strips by default, not recovered browser layers |
| Temporal models | PARTIALLY_IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Preservation and explicit horizontal reflection; movement and separate evolution unavailable |
| Raster rendering | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Verified layers, masks, bounds and deterministic PNG output |
| Reconciliation | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Pixel differences and provenance; semantic changes UNKNOWN |
| Export | IMPLEMENTED, INVOKED_AT_RUNTIME, VERIFIED_BY_TEST | Local test preserves scheduled observation |
| Global temporal knowledge discovery | PARTIALLY_IMPLEMENTED | Version resolver accepts supplied versions; automatic cross-request scene discovery not demonstrated |
| Continuous background service | NOT_IMPLEMENTED on this path | Workspace owns polling and process lifetime |
| Real-world future content | UNKNOWN | Target time cannot establish unobserved facts |
| Peak memory and long-run throughput | UNKNOWN | No new benchmark in this audit |

### Bottlenecks and minimal recommendations

1. Measure event count and poll latency before optimizing. Pipeline.events loads and filters histories repeatedly; poll_schedule builds per-capture histories from the full list, which can approach quadratic work. Use existing aggregate indexes and incremental read cursors if measurements justify it.
2. Measure browser lock wait and missed windows. Two executor pools share one browser slot; a source capture can delay a due observation. Consider a bounded priority admission policy only after reproducing contention, preserving the immutable target and claim rules.
3. Track disk usage and orphan staging files. Source PNGs, crops, media-store copies and projections can duplicate pixels. Content-addressed region storage reduces some duplication. Define retention and safe orphan inspection before any deletion.
4. Measure peak memory with large images and many events. PNG decoding, canvas, byte copies and display pixmaps coexist. Existing per-image limits do not bound total process memory or SQLite history size.
5. Keep export read-only and add targeted regression tests for lifecycle isolation. Do not introduce a broker or stream processor without a measured need.

## Verification

Code inspection plus local tests at the stated commit. No external navigation was performed. Local integration uses a controlled HTTP fixture and test clock, not a public-site observation.

- python -m unittest discover -s tests/unit -p test_pixel*.py — 21 OK.
- python -m unittest discover -s tests/unit -p test_temporal_models.py — 3 OK.
- python -m unittest discover -s tests/unit -p test_workspace_temporal_model.py — 3 OK, Qt offscreen.
- python -m unittest integration.test_temporal_projection.TemporalProjectionTests.test_model_export_preserves_scheduled_observation_and_reconciles — 1 OK, local Chromium fixture.

Set PYTHONPATH to src;tests on Windows and QT_QPA_PLATFORM to offscreen for the integration command. The focused unit commands used PYTHONPATH=src. Qt emitted mirrored() deprecation warnings. The complete regression was not rerun for this diagnostic audit. Native visual acceptance and independent reviewer signoff remain unverified for this document.

