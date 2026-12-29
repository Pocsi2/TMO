# TMO NEXT — Temporal navigation correction

## Scope and implementation

Baseline commit `8dcffa2`. The v5 workspace already submits separate projection and observation operations. The missing user-facing navigation was a read-only view of the versions in the event stream. The existing filesystem view opened the latest manifest and did not provide historical navigation. The carry-forward resolver also checked the target snapshot registry before honoring the explicit strategy.

The new **Navegar estados temporales** action opens a read-only version selector and a recorded-time query. It displays the persisted, hash-verified PNG, target, source time, assumptions, and path. Its history panel exposes event lineage and the dependencies evidenced by the source diagnostics. Selecting a version or querying a cutoff never dispatches a browser. A cutoff is the time the system knew an event, while the requested target remains the immutable temporal coordinate. New targets are submitted through the existing capture form.

The primary path is `FilesystemWorkspace.submit/create_request` → `CapturePipeline.submit/register_observation` → `ReconstructionWorker` → `SnapshotReconstruction.carry_forward`. The existing browser acquires the current source, and verified bytes are published as a carry-forward projection with `SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET`. Independently, `CapturePipeline.poll_schedule` and `ObservationWorker` dispatch through `ObservationService`. Reconciliation verifies both originals and appends a started event and a separate result. The result currently copies the factual image and records a pixel equality/difference classification. It is not a composite or a visual difference overlay.

`CaptureTimeline` uses `HistoryReader` and the indexed aggregate query in `SQLiteEventStore`. It checks PNG readability and SHA-256 before displaying a version. Historical records are unchanged. New submissions record the requested interpretation. Observation-only requests remain projection-free.

## Reference mechanism mapping

Repository links and background are in [Reference study](../../REFERENCE_STUDY.md). These are conceptual comparisons. No external runtime was added.

| Reference | Mechanism | Actual TMO location | Gap and action |
|---|---|---|---|
| StoryTangl | Possibility resolution and traversal | `domain/temporal_media.py`, `application/capture_timeline.py` | Domain composition supports alternatives and resolution. The v5 inspector exposes actual resource and artifact relationships; it does not run a general possibility engine. |
| OpenTimelineIO | Temporal media references | `application/capture_timeline.py`, `application/v5_pipeline.py` | Versions have target and provenance. No multitrack editing model is introduced. |
| eventsourcing | Event replay and projections | `application/history_reader.py`, `infrastructure/sqlite_event_store.py` | Existing immutable events now drive the navigator through indexed capture queries. |
| XTDB | Valid and transaction time | `application/history_reader.py`, `application/capture_timeline.py` | Target and recorded cutoff are distinct. This is not a general bitemporal database. |
| Remotion | Declarative rendering | `application/v5_reconstruction.py` | Existing carry-forward uses verified browser bytes. Arbitrary frame rendering is outside scope. |
| Temporal Python SDK | Durable execution boundaries | `application/v5_pipeline.py`, `application/v5_observation.py` | Local durable registration and one-shot claims remain in use. There is no distributed workflow runtime. |
| NetworkX | Dependency ordering | `domain/temporal_media.py` | Existing topological ordering belongs to the separate composition model. The v5 inspector displays evidenced edges without introducing a graph dependency. |
| GStreamer | Media composition | `application/v5_observation.py` | PNG comparison exists. Audio/video composition is outside the current scope. |
| Qt Quick | Native presentation | `gui/temporal_navigator.py`, `gui/v5_workspace.py` | Existing PySide6 Widgets present verified images. No QML runtime is required. |
| React Flow | Node and edge inspection | `gui/temporal_navigator.py` | History and dependency records are inspectable as structured text. A graphical graph editor is not implemented. |
| ink / Yarn Spinner | Branching state traversal | `application/capture_timeline.py` | Read-only selection traverses available versions. No narrative scripting runtime or arbitrary branch execution is provided. |

The explicit carry-forward strategy now always uses the current authorized source. The former primary snapshot-preference test was converted to a legacy target-snapshot test. The separate carry-forward test asserts that the target registry is not invoked. This changes the former precedence intentionally while preserving the legacy snapshot path.

## Evidence and limitations

Windows Qt and real Chromium were exercised with an isolated loopback fixture. The integration test changes the page between source and target, verifies independent images and reconciliation, reopens the database and navigates without capture. Separate GUI tests submit tomorrow in both workflow modes. Test evidence remains outside Git under `work/temporal-navigation-windows-reviewed-20261229`, `work/temporal-intent-tomorrow-20261229` and `work/temporal-observation-only-20261229`.

The scheduler runs in the application process. Durable jobs recover on restart; a stopped application cannot capture while it is stopped and a missed window is not silently rescheduled. This work does not prove external website capture or deploy a new packaged executable. Resource dependency details reflect recorded diagnostics, not a complete browser dependency graph. The navigator queries available versions of a capture, with no external activity on seek.

## Gate

Independent review initially returned corrections for the Qt timer lifetime, missing authorization transitions, legacy unauthorized schedules and whole-database replay. Esteban subsequently issued APPROVED for the reviewed source scope. The final Windows evidence and full regression are recorded separately. Owner progression approval remains pending. PNG decoding and per-capture replay remain synchronous on the Qt thread.
