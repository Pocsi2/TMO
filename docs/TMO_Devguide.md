
# TMO NEXT
## DEVELOPMENT GUIDE v5.0
### Filesystem UI & Event-Driven Temporal Screenshot Pipeline

**Principal Architect:** Esteban  
**Engineering Team Lead:** Juan  
**Product Owner:** User  
**Platform:** Windows · Local-first · Low-resource PC  
**Primary Objective:** Immediate reconstruction, visualization and durable storage of URL screenshots assigned to specific future timestamps.

---

# 1. PRODUCT SCOPE

TMO NEXT has one purpose:

Allow a user to submit a URL and a specific future timestamp, immediately resolve and display the corresponding complete reconstructed screenshot when its required information is available, persist the result, and execute the factual screenshot observation at the scheduled target.

The product must support targets from T0 to T0 + 7 days.

The system is a:

**Filesystem UI + Event-Driven Media Pipeline + Temporal Screenshot Reconciliation Engine.**

It is not:

- A general-purpose multimedia editor.
- A video production engine.
- A general-purpose temporal database.
- A distributed workflow platform.
- A general-purpose graph research environment.
- An autonomous web crawler.
- A browser automation framework replacement.

All implementation decisions must serve the screenshot use case.

# 2. NON-NEGOTIABLE OUTPUT CONTRACT

A successful immediate reconstruction must be a real, complete, rendered and persisted image.

It must not be:

- A scheduling card.
- A generic preview.
- An invented screenshot.
- A partial image presented as complete.
- A screenshot of the current page falsely labeled as the future state.
- A placeholder substituted for missing media.

The reconstruction pipeline must resolve all mandatory visual inputs before reporting `RECONSTRUCTED`.

If the required target-state information cannot be established, return `RECONSTRUCTION_BLOCKED`. Do not create a fake image to satisfy the UI.

## 2.1 Physical feasibility boundary

A URL and a future timestamp alone do not disclose the future contents of a mutable website.

Immediate exact reconstruction is possible only when all required target-rendering inputs are already available or deterministically derivable.

Esteban must define and validate the supported reconstruction conditions.

Possible inputs include:

- A complete, previously stored source snapshot.
- A source-provided version or scheduled representation.
- A complete set of verified media resources.
- A deterministic source adapter with a reproducible output contract.

A request-time screenshot of today's page is not a future reconstruction.

The factual screenshot taken at the target remains a separate observation.

The system must never claim universal future-state knowledge for arbitrary URLs.

# 3. ROLES

## 3.1 Esteban — Principal Temporal Systems Architect

Esteban owns the technical architecture and its acceptance criteria.

Responsibilities:

- Define the minimum architecture.
- Inspect the certified TMO foundation.
- Determine which existing components are reusable.
- Define filesystem, event and media contracts.
- Define reconstruction eligibility.
- Define artifact completeness and integrity.
- Establish temporal semantics.
- Specify the UI-to-pipeline connection.
- Review implementation independently.
- Reject unnecessary infrastructure.
- Approve or reject phase evidence.

Esteban must reason from the product requirements, not reproduce architecture names as implementation tasks.

## 3.2 Juan — Team Lead & Engineering Orchestration

Juan owns engineering execution.

Responsibilities:

- Inspect the repository.
- Coordinate implementation work.
- Delegate focused research where useful.
- Integrate existing components.
- Implement Esteban's specifications.
- Run tests.
- Fix defects.
- Maintain Git checkpoints.
- Manage engineering tasks.
- Prepare concise gate reports.

Juan must work proactively and must not ask the user to coordinate routine implementation.

## 3.3 User — Product Owner

The user approves material architectural decisions and phase advancement.

The user does not manage agents, code changes or routine engineering tasks.

# 4. MINIMUM ARCHITECTURE

Use five components.

## 4.1 Filesystem UI — PySide6

The filesystem is the user's navigation model.

Use existing PySide6 components:

- `QFileSystemModel`.
- `QTreeView`.
- `QListView` or a compact capture list.
- `QImageReader` / existing Qt image display.
- A details and provenance panel.

The initial workspace should show:

**Left:** Date- and capture-organized filesystem tree.

**Center:** Actual selected reconstructed or observed screenshot.

**Right or lower panel:** URL, target, status, version, timestamps, SHA-256 and provenance.

Use Qt's model/view system rather than building a new frontend.

`QFileSystemModel` already provides filesystem browsing, asynchronous directory population and filesystem change monitoring. Use those existing capabilities instead of adding another monitoring framework without need.

Reference:
https://doc.qt.io/qtforpython-6/PySide6/QtWidgets/QFileSystemModel.html

## 4.2 Persistent local storage — SQLite and filesystem

Use the existing SQLite database and Event Store.

SQLite is appropriate for this local application because it is disk-based and requires no separate database server.

Reference:
https://github.com/python/cpython/blob/main/Doc/library/sqlite3.rst

Responsibility separation:

- SQLite: requests, events, scheduling metadata, job state and history.
- Filesystem: original image bytes and versioned media artifacts.
- Manifest: provenance and integrity information for each artifact.
- UI: presents the persisted state.

Do not store large image binaries inside the event log.

## 4.3 Event-driven pipeline

Use the existing Event Store and scheduler.

If a durable work queue is missing, implement the smallest persistent queue inside the existing SQLite architecture.

Do not introduce a message broker.

One event should initiate the next processing step.

Use one bounded reconstruction worker and the existing single Playwright worker.

## 4.4 Reconstruction and artifact pipeline

One pipeline resolves eligible source inputs, renders the complete screenshot, verifies its integrity and writes the artifact.

Reuse:

- Existing media storage.
- Existing media staging.
- Existing SHA-256 verification.
- Existing DAG where actual dependencies justify it.
- Existing rendering capabilities where applicable.

Do not introduce a general multimedia rendering engine for a single screenshot.

## 4.5 Future observation and reconciliation

Reuse:

- Existing temporal scheduler.
- Existing Playwright capture.
- PhysicalClock.
- Existing HTTP resilience.
- Existing access forensics.
- Existing media verification.
- Existing reconciliation and replay.

The scheduled browser observation is separate from initial reconstruction.

# 5. TEMPORAL MODEL

This use case requires a small temporal model, not a general-purpose temporal graph.

Persist these distinct timestamps:

- `requested_at_utc`
- `target_at_utc`
- `reconstruction_started_at_utc`
- `reconstructed_at_utc`
- `observed_at_utc`
- `reconciled_at_utc`

The original target is immutable.

Preserve the user's selected timezone or offset for display and input interpretation. Store the canonical target in UTC.

Distinguish:

- Request time.
- Target time.
- Actual observation time.
- Reconstruction time.
- Reconciliation time.

Never use simulated time as proof of physical observation.

The non-linear temporal behavior comes from preserving and navigating multiple versions and events associated with different time references.

# 6. EVENT-DRIVEN PIPELINE

Use the existing event infrastructure.

The minimum logical event sequence is:

### Immediate reconstruction

`CaptureRequested`  
→ `ReconstructionQueued`  
→ `InputsResolved`  
→ `RenderStarted`  
→ `ArtifactWritten`  
→ `ArtifactVerified`  
→ `ReconstructionCommitted`

### Future observation

`ObservationScheduled`  
→ `ObservationDue`  
→ `CaptureStarted`  
→ `ScreenshotCaptured`  
→ `ObservationVerified`

### Reconciliation

`ReconciliationQueued`  
→ `DependencyResolved`  
→ `ReconciledArtifactWritten`  
→ `ReconciliationCommitted`

Failures must be recorded with:

- Event identity.
- Capture identity.
- Failure reason.
- Attempt number.
- Next eligible retry time, when applicable.

## 6.1 State machine

Use a small explicit state model.

Reconstruction:

`REQUESTED → RESOLVING → RENDERING → VERIFYING → RECONSTRUCTED`

Failure:

`RESOLVING / RENDERING / VERIFYING → BLOCKED or FAILED`

Observation:

`SCHEDULED → DUE → CAPTURING → OBSERVED`

Reconciliation:

`OBSERVED → RECONCILING → RECONCILED`

Use a Python enum and a validated transition map unless the existing project already has a suitable state-machine implementation.

Do not add a general state-machine library for a small fixed lifecycle.

## 6.2 Idempotency and recovery

Every job must have a stable identity.

Duplicate event delivery must not produce duplicate screenshots or overwrite existing versions.

The event and job state must survive application restart.

Retries must be bounded and must not produce uncontrolled processing loops.

A failed artifact write must never be reported as a committed reconstruction.

# 7. FILESYSTEM CONTRACT

Use a simple, readable workspace.

Example:

```text
TMO_WORKSPACE/
│
├── tmo.sqlite3
│
└── captures/
    └── YYYY/
        └── MM/
            └── DD/
                └── <capture_id>/
                    ├── request.json
                    ├── manifest.json
                    │
                    ├── reconstructed.png
                    ├── reconstruction.json
                    │
                    ├── observed.png
                    ├── observation.json
                    │
                    └── reconciled/
                        ├── v0002.png
                        └── v0002.json
```

Only create an artifact file when the artifact actually exists.

Do not create empty or fake screenshot files for pending operations.

The folder identity must remain stable.

Original media artifacts must be immutable.

Write new artifacts to temporary files, validate them, then atomically publish them using an appropriate filesystem replacement operation.

The database must record the committed artifact path and integrity hash.

# 8. RECONSTRUCTION CONTRACT

Define a narrow source-adapter interface.

A source adapter must answer:

1. Can this request be reconstructed for the specified target?
2. What complete inputs are required?
3. Are those inputs available and verifiable?
4. Can the target representation be deterministically rendered?
5. What provenance must be recorded?

Conceptual interface:

```python
resolve_inputs(request) -> ResolvedRenderInputs | BlockedReason

render(inputs) -> RenderedArtifact
```

`ResolvedRenderInputs` must identify:

- Source URL.
- Target timestamp.
- Source snapshot/version.
- Required media resources.
- Resource hashes.
- Rendering parameters.
- Viewport dimensions.
- Temporal validity.
- Provenance.

A successful result requires complete mandatory inputs.

Do not implement a general-purpose crawler.

Support only explicitly validated reconstruction strategies.

The resolver must not silently convert a live request-time observation into a future reconstruction.

# 9. RESOURCE POLICY

The target environment is a low-resource Windows PC.

Prefer the existing stack.

Rules:

- One reconstruction worker by default.
- One Playwright worker.
- No concurrent browser storms.
- No cloud services.
- No message broker.
- No microservices.
- No unnecessary graph frameworks.
- No heavy video-rendering dependencies.
- Lazy image loading.
- Thumbnail generation only when needed.
- Reuse image buffers carefully.
- Avoid loading entire screenshot histories into RAM.
- Keep event payloads small.

Measure actual RAM and CPU before introducing performance dependencies.

# 10. TECHNOLOGY ADOPTION POLICY

| Technology | Decision | Reason |
|---|---|---|
| PySide6 | KEEP | Existing UI and filesystem model |
| SQLite | KEEP | Local durable event and metadata storage |
| Existing Event Store | KEEP | Existing event history |
| Existing Scheduler | KEEP | Future observation timing |
| Existing Playwright | KEEP | Factual capture at target |
| Existing DAG | CONDITIONAL | Only where real media dependencies require it |
| Pillow | OPTIONAL | Reuse only if already useful or required |
| watchdog | DEFER | Qt already provides filesystem monitoring for its model |
| transitions | DEFER | Small lifecycle can use explicit Python states |
| NetworkX | DEFER | Do not add for a simple screenshot pipeline |
| Petri Nets | REJECT FOR CURRENT SCOPE | No demonstrated need for generalized concurrency modeling |
| Temporal Graph | REJECT FOR CURRENT SCOPE | Temporal records and event history are sufficient |
| Hypergraph | REJECT FOR CURRENT SCOPE | No demonstrated higher-order graph requirement |
| Cyclic Graph / LangGraph | REJECT FOR CURRENT SCOPE | No general feedback workflow needed |
| Blackboard | REJECT FOR CURRENT SCOPE | No multi-agent runtime knowledge engine needed |
| SimPy | REJECT FOR CURRENT SCOPE | No general-purpose simulation requirement |
| OpenTimelineIO | DEFER | Editorial timelines are outside the screenshot scope |
| Remotion | REJECT FOR CURRENT SCOPE | Video composition infrastructure is unnecessary |
| GStreamer | REJECT FOR CURRENT SCOPE | Video/audio pipeline is unnecessary |
| OpenUSD / Zarr | DEFER | Spatial and volumetric media are outside scope |
| Temporal Server | REJECT FOR CURRENT SCOPE | Existing local scheduler and event infrastructure suffice |

Esteban may revise a decision only with a concrete use case, evidence, cost comparison and test plan.

# 11. SUCCESS CRITERIA

A user enters a URL and a future timestamp.

TMO immediately starts the reconstruction pipeline.

When the complete target rendering inputs are available:

- A complete image is rendered.
- Its integrity is verified.
- Its artifact is persisted.
- The filesystem UI displays it.
- The target observation remains scheduled independently.

At the target:

- Playwright captures the actual source.
- The actual screenshot is verified and preserved.
- Reconciliation produces a new version.
- The original reconstruction remains unchanged.

When the target image cannot be reconstructed from the available information, TMO must report that limitation rather than show fabricated or incomplete media.

This is the minimum correct product.


## TMO NEXT immediate projection correction

For new primary GUI submissions, authorize both current-source projection and the future factual observation. Prefer a verified target-specific snapshot. If none exists, use CARRY_FORWARD_LAST_OBSERVATION with the explicit SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET assumption. This projection contains current observed pixels and makes no claim about future content.

Keep the source time strictly before the target. Record source provenance, resource checks, viewport, hash and immutable artifact paths. A missing mandatory resource blocks only projection. Keep the future job independent. Serialize browser work, retain the original target and reconcile only verified artifacts. Do not change historical requests or fabricate images.

The correction evidence and independent review are recorded in docs/next/v5/projection-correction/PHASE_GATE_REPORT.md. Follow the linked test and resource reports before advancing.


## Local time and viewport resource correction

New GUI targets are entered in machine local time or with an explicit offset. Resolve the selected date using local timezone rules, show the UTC instant before confirmation and persist both representations. Reject past and over-seven-day targets. Ambiguous local times require an explicit offset.

Projection classification uses DOM and viewport evidence. Preserve critical layout and editorial dependencies, distinguish degradable resources and nonblocking integrations, and retain requested/effective strategy on failure. Keep the existing origin guard. See docs/next/v5/timezone-resource-correction/REVIEW_AND_GATE.md and its live evidence. Product Owner progression is pending.


## Extended vertical projection capture

New submissions can select VIEWPORT, FULL_PAGE or EXTENDED_VIEWPORT (default height 2400 px). The setting applies to immediate projection; future observation retains its configured viewport. Preserve native pixels, immutable artifacts, provenance and SHA-256. Extended capture clamps to document height. Full-page lazy loading uses bounded scrolling and fails when limits are exceeded. See docs/next/v5/vertical-capture-correction/REVIEW_AND_GATE.md for the independent review, evidence and limitations.

## Storage visibility correction

Capture Workspace exposes existing storage paths, verification and filesystem actions. Preserve the storage architecture and use verified artifact records. Windows demonstration and independent review are recorded in docs/next/v5/storage-visibility/REVIEW_AND_GATE.md.

## Reconstruction intent

Capture Workspace explicitly selects projection plus future observation or future observation only. Confirm the operations before submission. Drafts remain unscheduled. See docs/next/v5/reconstruction-intent/REPORT.md.

## Pixel temporal composition — current execution contract

Use the pixel pipeline for new projection requests. Chromium supplies the authorized source image. The production pipeline extracts and persists pixel regions, resolves observed versions for the target and knowledge cutoff, and renders through the existing compositor. Preserve the original source and projection separately. A carried-forward frame may be pixel-identical to the source. Neither hash equality nor inequality proves composition.

The scheduler remains independent. Read-only navigation retrieves verified persisted artifacts without capturing. Reconciliation compares the factual observation and projection and preserves both originals. Pixel regions do not recover original browser layers or predict future content.

Phase evidence and limitations are recorded in docs/audits/PIXEL_COMPOSITION_GATE_8.md. Progression requires the applicable independent review and Product Owner approval.

### Phase 8 closure

Product Owner explicitly approved Gate 8 in the conversation. Phase 8 is
CLOSED for the controlled test scope documented in
docs/audits/PIXEL_COMPOSITION_GATE_8.md. Independent technical review was
APPROVED and regression passed 341/341. Public-site validation and packaged
Windows executable validation remain outside the verified scope.

## Consulta arquitectónica temporal

Para revisiones del contrato temporal, consultar
[la alberca de conocimiento](consultants/TEMPORAL_MEDIA_KNOWLEDGE_POOL.md) y
[el rol del consultor](consultants/ROLE_TEMPORAL_MEDIA_CONSULTANT.md).
El consultor orienta a Esteban con fuentes y pruebas. La revisión independiente
y las autorizaciones de avance siguen el gobierno de este Harness.


## Temporal resolution integration evidence

See [local integration evidence](audits/TEMPORAL_INTEGRATION_EVIDENCE.md) and the [independent review](audits/RODRIGO_TEMPORAL_INTEGRATION_REVIEW.md). Recorded KNOWN, INFERRED and UNKNOWN region decisions are visible in the read-only navigator. External capture and native visual acceptance remain separate.


## Native and physical validation

See [native and timing evidence](audits/NATIVE_TIMING_VALIDATION.md). Local native Qt and a single physical-clock capture were verified. Independent review of this evidence remains pending.


## Esteban native review scope

Use [Esteban's native review role](roles/ESTEBAN_NATIVE_TEMPORAL_REVIEWER.md) for Windows, physical timing and packaged-build evidence. Record independent scope and limitations before gate progression.


## Temporal model execution correction

See [model contract](TEMPORAL_MODEL_EXECUTION_CONTRACT.md) and [phase evidence](audits/TEMPORAL_MODEL_CORRECTION_GATE.md). Export is read-only with respect to observation lifecycle. Explicit model execution and preservation are recorded separately.

## Workspace model selection

Choose the explicit reflection model only when a rule reference and an
offset-aware effective instant are available. The default preserves observed
pixels. Reflection is a deterministic authored transformation. It does not
forecast website content. Observation scheduling remains independent.

Workspace technical review: APPROVED for scoped integration. See docs/audits/WORKSPACE_MODEL_SELECTION.md. Native visual acceptance remains NOT_RUN.
