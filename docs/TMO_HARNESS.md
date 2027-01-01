
# TMO NEXT
## MASTER DEVELOPMENT HARNESS v5.0
### Filesystem UI & Event-Driven Temporal Screenshot Pipeline

**Architecture Authority:** Esteban  
**Team Lead:** Juan  
**User:** Product Owner

The Development Guide v5.0 is the architectural source of truth.

This Harness defines implementation order, testing, phase gates and execution behavior. Do not copy the Development Guide into every report.

---

# 0. EXECUTION RULES

Juan owns engineering execution and orchestration.

Esteban owns architecture and independent technical acceptance.

The user approves phase advancement and material scope changes.

Juan must proactively inspect, implement, test, integrate and correct work inside each approved phase.

Do not interrupt the user for routine decisions.

Do not start a new phase until the user approves.

## Token and engineering economy

- Read the existing repository before proposing dependencies.
- Search only for code that solves a named requirement.
- Inspect focused modules, examples, tests, releases and licenses.
- Limit candidate libraries to three per concrete problem.
- Do not create agents for tasks that are not independently parallelizable.
- Do not duplicate research or architecture reports.
- Maintain one concise `TMO_STATUS.md`.
- Keep phase reports concise and link to detailed evidence.
- Do not repeat the full specification in agent prompts.
- Do not generate documentation that does not support implementation, testing or maintenance.
- Never add a dependency without a demonstrated advantage over the existing stack.

---

# 1. PHASE 0 — BASELINE AND FEASIBILITY AUDIT

**No production code changes.**

## Juan

Inspect the certified TMO v0.1.0 repository:

- Git status and commit history.
- Event Store.
- Scheduler.
- Clocks.
- Existing DAG.
- Playwright.
- Media storage.
- SHA-256.
- Reconciliation.
- Replay.
- SQLite.
- PySide6 GUI.
- Existing tests.
- Resource consumption.

Trace the current lifecycle from URL request to artifact creation and GUI display.

## Esteban

Determine:

1. What is already implemented.
2. What is certified and reusable.
3. What currently prevents filesystem-based navigation.
4. Whether the current event infrastructure can support a durable media pipeline.
5. Whether the existing DAG is actually necessary for this screenshot use case.
6. What information is required to reconstruct a complete target image immediately.
7. Which classes of URL/source can satisfy that requirement.
8. Which cases must be marked unreconstructable.

Do not assume that an arbitrary URL and future timestamp contain enough information to derive the future screenshot.

## Deliverables

- `BASELINE_AUDIT.md`
- `RECONSTRUCTION_FEASIBILITY.md`
- `MINIMUM_CHANGE_PLAN.md`
- `PHASE_0_GATE_REPORT.md`

## Gate

PASS requires verified baseline evidence and an honest reconstruction feasibility contract.

No production code changes are allowed.

Request user approval before Phase 1.

---

# 2. PHASE 1 — FREEZE THE MINIMUM ARCHITECTURE

Define the precise implementation contracts.

Esteban must specify:

- Filesystem layout.
- SQLite responsibilities.
- Event and job lifecycle.
- Reconstruction interface.
- Artifact commit protocol.
- State transitions.
- GUI interaction.
- Future observation.
- Reconciliation.
- Resource limits.

Juan must identify the smallest set of existing modules to reuse and the smallest set of files to change.

## Architecture decisions

- PySide6 filesystem model.
- Existing Event Store.
- Existing SQLite.
- Existing scheduler.
- Existing Playwright.
- Existing media storage.
- Existing SHA-256.
- Existing reconciliation.

Do not add any new framework in this phase.

## Deliverables

- `MINIMAL_ARCHITECTURE.md`
- `EVENT_AND_STATE_CONTRACT.md`
- `FILESYSTEM_ARTIFACT_CONTRACT.md`
- `RECONSTRUCTION_INPUT_CONTRACT.md`
- `PHASE_1_GATE_REPORT.md`

Esteban independently verifies the specification.

Request user approval before Phase 2.

---

# 3. PHASE 2 — FILESYSTEM UI AND DURABLE EVENT PIPELINE

**Objective:** Deliver the first working local product foundation.

## Implement

### Filesystem UI

- Capture workspace.
- Date-organized capture folders.
- Capture identity.
- File tree.
- Screenshot viewer.
- URL and target metadata.
- Reconstruction and observation status.
- Provenance details.

Use PySide6 model/view capabilities.

### Persistence

- Reuse existing SQLite.
- Reuse existing Event Store.
- Persist requests and events.
- Persist job status.
- Persist artifact locations.
- Recover state after restart.

### Event pipeline

Implement the minimal event transitions required by the Development Guide.

Use a single bounded worker for reconstruction tasks.

Use the existing scheduler for future observations.

The GUI must never block while a job executes.

## Mandatory tests

1. Create a capture request through the GUI.
2. Confirm its folder and metadata are created.
3. Confirm the event is persisted.
4. Restart the application.
5. Recover the same capture identity and target.
6. Confirm the filesystem view reflects actual files.
7. Confirm a duplicate request event does not duplicate the capture identity.
8. Verify the GUI remains responsive during worker activity.

## Deliverables

- Working filesystem UI.
- Durable request and event pipeline.
- `PHASE_2_TEST_REPORT.md`
- `PHASE_2_GATE_REPORT.md`

Esteban reviews the actual GUI and persistence behavior.

Request approval before Phase 3.

---

# 4. PHASE 3 — IMMEDIATE SCREENSHOT RECONSTRUCTION

**Objective:** Deliver the core product operation.

The user submits a URL and future target through the interface.

The engine immediately processes the reconstruction request.

## Implement

1. Validate request.
2. Resolve supported source inputs.
3. Verify all mandatory media dependencies.
4. Produce the deterministic rendering input.
5. Render the complete screenshot.
6. Validate image format and dimensions.
7. Calculate SHA-256.
8. Write the artifact atomically.
9. Persist provenance and manifest.
10. Commit the reconstruction event.
11. Display the actual image in the UI.

## Test fixture

Use a deterministic local test source with:

- Known source state.
- Known target representation.
- Complete visual resources.
- Expected screenshot output or deterministic visual assertions.

Do not use a random live website as the only acceptance fixture.

## Mandatory acceptance tests

**A. Immediate reconstruction**

A future target does not delay rendering.

**B. Real image**

The output is a valid complete rendered image, not a status card.

**C. Input completeness**

Every required resource is present and traceable.

**D. No fabrication**

An unresolved required resource blocks success. No fake PNG or incomplete success artifact is generated.

**E. Target integrity**

The original target remains unchanged.

**F. Persistence**

The actual image survives application restart.

**G. Determinism**

Identical inputs reproduce the same image or documented equivalent output.

**H. DAG relevance**

If the existing DAG is used, demonstrate that its actual media dependencies influence the rendered output. Do not create a graph merely to satisfy a test.

**I. Artifact verification**

The committed manifest references the actual artifact hash.

## Deliverables

- Working immediate reconstruction.
- `IMMEDIATE_RECONSTRUCTION_REPORT.md`
- `RENDERING_EVIDENCE.md`
- `PHASE_3_GATE_REPORT.md`

Esteban independently verifies the complete request-to-image path.

Request approval before Phase 4.

---

# 5. PHASE 4 — FUTURE OBSERVATION AND RECONCILIATION

**Objective:** Connect the actual target-time screenshot to the existing foundation.

Reuse the existing scheduler and Playwright engine.

## At request time

Persist:

- URL.
- Immutable target.
- Composition identity.
- Reconstruction artifact.
- Provenance.
- Scheduled observation identity.

## At target time

1. Dispatcher marks the observation due.
2. Validate the capture request.
3. Verify authorized access.
4. Execute the existing Playwright capture.
5. Preserve actual screenshot bytes.
6. Record physical observation timestamp.
7. Calculate SHA-256.
8. Persist observation.
9. Record capture provenance.
10. Trigger reconciliation.

## Reconciliation

- Load reconstructed image.
- Load verified observed image.
- Preserve both original artifacts.
- Record the relationship between them.
- Create a new reconciled version where applicable.
- Preserve historical state.
- Expose versions through the UI.

Do not run duplicate browser workers.

Do not treat a simulated clock as a physical observation.

## Mandatory tests

1. Future job survives restart.
2. Observation triggers at the correct target.
3. Duplicate event does not cause duplicate capture.
4. Actual screenshot bytes are preserved.
5. SHA-256 verifies correctly.
6. Original reconstruction remains unchanged.
7. Reconciliation produces a new version.
8. Replay recovers the previous state.

## Deliverables

- `OBSERVATION_REPORT.md`
- `RECONCILIATION_REPORT.md`
- `PHASE_4_GATE_REPORT.md`

Esteban independently reviews the results.

Request approval before Phase 5.

---

# 6. PHASE 5 — SEVEN-DAY VALIDATION AND LOW-RESOURCE HARDENING

**Objective:** Prove reliability and resource efficiency.

## Temporal tests

Use one immutable T0 per series.

Test:

- T0.
- T0 + 30 seconds.
- T0 + 150 seconds.
- T0 + 210 seconds.
- T0 + 1 hour.
- T0 + 12 hours.
- T0 + 24 hours.
- T0 + 3 days.
- T0 + 5 days.
- T0 + 7 days.

Every request must initiate reconstruction immediately, subject to the completeness contract.

Every future observation must remain independently scheduled.

## Resource tests

Measure:

- Idle RAM.
- Peak RAM.
- CPU during reconstruction.
- CPU during observation.
- Image rendering time.
- Persistence time.
- Restart recovery.
- Worker count.

Keep the default configuration at:

- One reconstruction worker.
- One Playwright worker.
- Local SQLite.
- Local files.
- Lazy image loading.

Compare against the Phase 0 baseline.

Do not introduce performance frameworks without measurements.

## Failure tests

- Application closes during rendering.
- Application closes during persistence.
- Duplicate event delivery.
- Missing required resource.
- Invalid PNG.
- Hash mismatch.
- Scheduler restart.
- Observation failure.
- Reconciliation failure.
- Orphaned temporary file.

## Deliverables

- `SEVEN_DAY_TEST_REPORT.md`
- `RESOURCE_REPORT.md`
- `RECOVERY_REPORT.md`
- `FULL_REGRESSION_REPORT.md`
- `PHASE_5_GATE_REPORT.md`

Esteban performs final independent review.

Juan presents the release recommendation.

Request user approval before release.

---

# 7. GLOBAL ACCEPTANCE TESTS

| ID | Acceptance requirement |
|---|---|
| T01 | URL and future target accepted by GUI |
| T02 | Stable capture identity |
| T03 | Filesystem folder created |
| T04 | Event persisted |
| T05 | Complete eligible reconstruction begins immediately |
| T06 | Actual image rendered |
| T07 | Missing mandatory input blocks reconstruction |
| T08 | No fabricated or incomplete image reported as successful |
| T09 | SHA-256 verified |
| T10 | Artifact survives restart |
| T11 | Original target remains immutable |
| T12 | Future observation remains scheduled |
| T13 | Actual screenshot captured at target |
| T14 | Observation integrity verified |
| T15 | Original reconstruction preserved |
| T16 | Reconciled version created |
| T17 | History recoverable |
| T18 | Seven-day horizon validated |
| T19 | UI remains responsive |
| T20 | Resource budget measured |
| T21 | Existing certified regression tests pass |

NOT_RUN is not PASS.

A screenshot of a UI card is not evidence of T06.

A successful event insertion is not evidence of T05.

An artifact without a verified hash is not committed.

---

# 8. PHASE GATE REPORT

Each gate report must be concise.

Required fields:

- Phase and objective.
- Overall status.
- Git commit.
- Completed deliverables.
- PASS / FAIL / NOT_RUN counts.
- Evidence paths.
- Esteban's independent verdict.
- Remaining defects.
- Resource impact.
- Recommendation.

Verdicts:

- PASS.
- PARTIAL.
- BLOCKED.
- NOT VERIFIED.

Juan must resolve review findings before requesting approval.

Only the user authorizes phase advancement.

---

# 9. CHANGE CONTROL

Preserve the certified TMO foundation.

Do not:

- Rewrite the scheduler without evidence.
- Replace the Event Store without evidence.
- Replace the capture engine without evidence.
- Introduce additional rendering frameworks without need.
- Add a second job queue when the existing one suffices.
- Add a second event system.
- Add distributed infrastructure.
- Delete historical artifacts.
- Weaken existing passing tests.

All production changes must be attributable to a requirement in this Harness.

Maintain small, reviewable Git checkpoints.

---

# 10. START COMMAND

Esteban:

Act as Principal Temporal Systems Architect.

Read the Development Guide v5.0 and this Harness.

Define the architecture only for the screenshot use case.

Do not expand TMO into a general multimedia or graph platform.

Juan:

Act as Team Lead and Engineering Orchestration Director.

Audit the existing certified repository and coordinate the work proactively.

Begin Phase 0.

No production code changes during Phase 0.

Determine exactly which existing components can be reused.

Most importantly, establish the physical feasibility and completeness conditions for immediate future screenshot reconstruction.

Do not claim that arbitrary future web content can be known from a URL and timestamp alone.

Prepare the Phase 0 evidence and submit it to Esteban for review.

Resolve findings and request user approval to advance.

Keep the implementation local, lightweight and token-efficient.

Begin Phase 0.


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

## Temporal composition acceptance

Phases 0–5 and the Phase 6 regression evidence are recorded under `docs/next/v5/temporal-composition-correction/`. Phase 6 is PASS for the documented known scope after independent technical approval and explicit Product Owner acceptance. The supplied Phase 6 test list ends at `### A`; omitted cases remain uncertified. Preserve the static-layer feasibility boundary and separate factual observation.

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

### Workspace model selection

The Capture Workspace defaults to preservation. For projection requests,
the operator can select horizontal reflection and supply an explicit rule
reference and offset-aware effective instant. The UI records the rule
entry time when the model is selected and displays the rule in confirmation.
The request and duplicate matching include the model specification.
Observation-only and draft workflows do not execute the model.
See docs/audits/WORKSPACE_MODEL_SELECTION.md for test scope.

Workspace technical review: APPROVED for scoped integration. See docs/audits/WORKSPACE_MODEL_SELECTION.md. Native visual acceptance remains NOT_RUN.

## Phase 12.10 closure

Use [the scoped gate record](phase-gates/PHASE_12_10_GATE.md) for the K-isolation contract and review evidence. New projections use knowledge-cutoff/1. Historical manifests retain their original replay contract. No release certification is implied.
