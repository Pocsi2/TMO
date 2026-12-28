# TMO NEXT
## Non-Linear Temporal Media Engine
### Master Architecture & Development Harness

**Project:** TMO Next  
**Platform:** Local Windows PC  
**Primary language:** Python  
**Initial storage:** SQLite + local media files  
**Primary objective:** Immediate temporal media composition, future physical observation, and retroactive media reconciliation.

---

# 1. PROJECT MISSION

Develop a local-first temporal media engine capable of representing, rendering, observing, and reconciling multimedia states across time.

TMO Next must not be limited to scheduling future screenshots.

The engine must create a visualizable media representation immediately when a temporal request is submitted, even when some of the requested media will only become available through future physical observation.

The system must support:

1. Immediate creation of a temporal media object.
2. Immediate rendering of its current projected composition.
3. A directed graph of media dependencies and temporal relationships.
4. Scheduled physical observations.
5. Future incorporation of actual media evidence.
6. Retroactive reconciliation of projected and observed media.
7. Historical reconstruction of every previous composition.
8. Local interactive exploration of the resulting media timeline.

# 2. CORE DEFINITION

TMO Next is a Temporal Media Composition Engine.

Its primary object is not a scheduled screenshot.

Its primary object is a Temporal Media Composition (TMC).

A TMC represents:
- A temporal identity.
- One or more media sources.
- A target time or time interval.
- A set of media dependencies.
- A current composition state.
- A history of projected and observed versions.
- A causal relationship between its components.

A TMC must be renderable before all its dependencies are physically observed.

# 3. NON-NEGOTIABLE SEMANTICS

## 3.1 Projected Media

A projected composition is a real, immediately renderable artifact constructed from currently available information and deterministic composition rules.

It may include:
- Existing media.
- Previously captured media.
- Known source metadata.
- Temporal placeholders.
- Missing-media references.
- Layout and composition instructions.
- Explicitly identified pending dependencies.

It must not claim to contain unknown future factual website content.

The projection must have:
- Composition ID.
- Version.
- Creation timestamp.
- Target time.
- Source references.
- Dependency state.
- Rendered preview.
- Provenance.
- Projection status.

## 3.2 Observed Media

An observed artifact contains actual media obtained from a physical observation or another explicitly identified source.

It must preserve:
- Original bytes.
- Observation timestamp.
- Source identity.
- Capture method.
- Integrity hash.
- Provenance.

## 3.3 Temporal Collapse

Temporal collapse is the engine operation that resolves pending media dependencies using newly available evidence and produces a new composition version.

The original projection must remain immutable.

The observed media must remain independently accessible.

The reconciled composition must preserve links to both.

Do not use the term to imply that future factual information is physically available before observation.

# 4. ARCHITECTURAL REFERENCES

Study and selectively adopt concepts from:

1. StoryTangl:
   Possibility graphs, dependency resolution, state and journal.

2. OpenTimelineIO:
   Timeline, tracks, clips, gaps, transitions and media references.

3. Remotion:
   Declarative compositions and immediate programmatic rendering.

4. XTDB:
   Valid time and transaction time.

5. Python eventsourcing:
   Event-driven state reconstruction.

6. NetworkX:
   DAG validation, traversal and topological ordering.

7. Temporal Python SDK:
   Durable execution patterns, only where useful.

8. GStreamer Editing Services:
   Future advanced media processing.

9. Qt Quick:
   Native Windows presentation.

10. React Flow:
    Optional DAG visualization reference.

These are architectural references, not mandatory dependencies.

Do not install all projects.

Prefer a small Python implementation and add dependencies only when a concrete requirement justifies them.

# 5. TARGET ARCHITECTURE

## A. Temporal Domain

Responsible for:
- Temporal Media Composition.
- Immutable temporal intent.
- Time ranges.
- Valid time.
- Transaction time.
- Temporal references.
- Version identity.

## B. Possibility Graph

Responsible for:
- Media nodes.
- Dependency edges.
- Alternative media references.
- Pending dependencies.
- Dependency resolution.
- Graph validation.
- Causal lineage.

Use a DAG where dependency relationships require acyclic ordering.

Do not force all temporal relationships into a DAG if a different representation is necessary.

## C. Composition Engine

Responsible for:
- Declarative media composition.
- Layer and track arrangement.
- Media references.
- Placeholder rendering.
- Projection version generation.
- Composition serialization.

The engine must produce an actual visual preview immediately.

## D. Observation Engine

Responsible for:
- Authorized physical observation.
- Existing HTTP and Playwright functionality.
- Capture scheduling.
- Capture execution.
- Artifact staging.
- SHA-256 verification.

Reuse TMO v0.1.0 capabilities wherever appropriate.

## E. Temporal Collapse and Reconciliation

Responsible for:
- Resolving pending dependencies.
- Incorporating actual observations.
- Creating new composition versions.
- Preserving prior versions.
- Detecting changed media.
- Maintaining causal history.

## F. Media Timeline and Presentation

Responsible for:
- Timeline navigation.
- Composition preview.
- Media inspection.
- Version comparison.
- Pending dependency visualization.
- Historical replay.

# 6. PHASE PLAN

## PHASE 0 — TMO v0.1.0 AUDIT

Inspect the certified TMO codebase.

Do not discard the existing implementation.

Inventory:
- Event Store.
- DAG.
- Scheduler.
- PhysicalClock.
- Playwright capture.
- HTTP resilience.
- Access forensics.
- SHA-256 and media storage.
- Reconciliation.
- Replay.
- GUI.
- Existing tests.

Identify which capabilities can be reused unchanged.

Produce:
- docs/next/BASELINE_AUDIT.md
- docs/next/ARCHITECTURAL_GAP.md
- docs/next/REFERENCE_STUDY.md

Do not implement before the audit is complete.

## PHASE 1 — TEMPORAL MEDIA DOMAIN

Implement the minimal domain model:

- TemporalMediaComposition
- MediaNode
- MediaDependency
- TemporalReference
- CompositionVersion
- MediaReference
- ProjectionState
- ObservationReference
- ReconciliationRecord

Define:
- Stable IDs.
- Version identity.
- Target time.
- Creation time.
- Valid time.
- Transaction time.
- Provenance.
- Dependency states.

Required tests:
- Immutable original intent.
- Version identity.
- Temporal ordering.
- Dependency validation.
- Persistence and reload.

Gate: The engine can represent a temporal composition without requiring a physical screenshot.

## PHASE 2 — IMMEDIATE COMPOSITION AND RENDERING

Implement a minimal declarative composition engine.

It must:
- Accept a temporal media request.
- Build its media dependency graph.
- Generate an initial composition.
- Render a preview immediately.
- Mark unavailable future dependencies explicitly.
- Preserve the original projection.
- Open the preview in the existing Windows application.

Required tests:

A. Submit a request targeting three days in the future.

B. Confirm that a composition ID is generated immediately.

C. Confirm that a preview image is produced immediately.

D. Confirm that the preview does not require browser execution.

E. Confirm that pending media dependencies are visible.

F. Confirm that the preview is not labeled as an observed future screenshot.

G. Close and reopen the application and recover the same composition.

Gate: A future-targeted media composition is immediately viewable and durable.

This is the first decisive product acceptance gate.

## PHASE 3 — NON-LINEAR TEMPORAL MEDIA GRAPH

Implement:
- Media dependency traversal.
- Alternative media references.
- Multiple composition versions.
- Temporal relationships.
- Graph validation.
- Dependency resolution.
- Causal lineage.

Support:
- Multiple sources.
- Multiple media artifacts.
- Nested compositions where needed.
- Multiple possible composition states.
- Branching and version history.

The graph must distinguish:
- Known dependencies.
- Pending dependencies.
- Observed dependencies.
- Resolved dependencies.
- Unavailable dependencies.

Required tests:
- DAG acyclicity.
- Dependency resolution.
- Alternative media selection.
- Version branching.
- Deterministic reconstruction.
- Graph persistence.

Do not implement a general-purpose narrative language or arbitrary simulation engine.

Gate: One temporal request can produce multiple linked and historically preserved composition versions.

## PHASE 4 — PHYSICAL OBSERVATION AND TEMPORAL COLLAPSE

Integrate the existing TMO observation engine.

For a three-day test request:

1. Create the TMC.
2. Render the initial preview immediately.
3. Schedule the physical observation.
4. Preserve the original target.
5. Execute the actual capture at its target.
6. Stage and verify the captured media.
7. Resolve the corresponding pending dependency.
8. Produce a new composition version.
9. Preserve the original projection.
10. Record the reconciliation event.

The result must expose:
- Initial projected composition.
- Actual observed media.
- Reconciled composition.
- Previous versions.
- Causal relationships.

Required tests:
- Projection before observation.
- Observation after target.
- Media dependency resolution.
- New composition version.
- Original version preservation.
- Duplicate observation prevention.
- Restart recovery.
- SHA-256 verification.

Gate: A future media dependency can be physically observed and incorporated without destroying the composition that existed before observation.

## PHASE 5 — LOCAL TEMPORAL MEDIA WORKSPACE

Implement a usable local presentation.

Minimum functionality:

- Create a temporal composition.
- Enter a URL or media source.
- Set a future target.
- Immediately view the composition.
- Inspect its dependency graph.
- Navigate its timeline.
- Compare projected and observed versions.
- Inspect media provenance.
- Inspect pending and resolved dependencies.
- Reconstruct previous versions.

Use the existing Windows GUI unless the audit demonstrates that it cannot support the requirements.

Avoid a complete UI rewrite without evidence.

Gate: The user can interactively create, inspect and reconstruct temporal compositions.

# 7. STORAGE AND TIME MODEL

Preserve SQLite as the initial persistence layer unless measured evidence requires another solution.

Store:
- Temporal composition records.
- Graph nodes and edges.
- Composition versions.
- Event history.
- Media manifests.
- Media references.
- Reconciliation records.

Keep large media artifacts outside the event database.

Use SHA-256 and immutable artifact references.

Represent both:
- Transaction time: when TMO recorded the information.
- Valid time: when the information applies to the modeled timeline.

Use UTC for persisted timestamps.

PhysicalClock is authoritative for real observations.

MonotonicClock is used for elapsed-time measurement.

TestClock is restricted to automated tests.

# 8. RESOURCE CONSTRAINTS

Target: Local Windows PC, approximately 4 GB available application memory.

Prioritize:
- Small Python core.
- SQLite.
- Incremental rendering.
- Reusable image assets.
- One browser worker.
- Lazy media loading.
- Bounded memory.
- Local media storage.

Do not introduce cloud infrastructure.

Do not introduce a video-rendering framework until the initial image composition and temporal reconciliation functionality has been demonstrated.

# 9. ACCEPTANCE TESTS

The most important test is:

User requests a URL capture for three days in the future.

Expected immediate result:
- Composition ID.
- Future target timestamp.
- Visible rendered preview.
- Media dependency graph.
- Pending observation state.
- Persistent composition record.

Expected future result:
- Actual browser capture.
- Actual screenshot bytes.
- SHA-256 verification.
- New composition version.
- Successful dependency resolution.
- Reconciliation record.
- Historical replay.

The test fails if TMO merely returns:
"Future screenshot not available until the scheduled time."

It also fails if TMO fabricates an image and presents it as a factual future observation.

The engine must satisfy both immediate visualization and later factual integrity.

# 10. FINAL RELEASE GATE

TMO Next is not certified by passing the previous TMO v0.1.0 suite alone.

It must independently demonstrate:

1. Immediate composition creation.
2. Immediate preview rendering.
3. Persistent temporal media graph.
4. Multiple composition versions.
5. Future physical observation.
6. Media integrity.
7. Temporal collapse and reconciliation.
8. Historical reconstruction.
9. Windows application usability.
10. Resource compliance.
11. Regression compatibility.
12. Independent review.

Every criterion must have evidence.

Allowed statuses:
- NOT_STARTED
- IN_PROGRESS
- PASS
- FAIL
- BLOCKED
- PENDING_REVIEW

Only PASS plus APPROVED unlocks the next phase.

# 11. FINAL ENGINEERING PRINCIPLE

Do not optimize TMO Next around scheduling screenshots.

Optimize it around the lifecycle of temporal media compositions.

The system must be able to create and display a temporal media representation immediately, preserve its possibilities, receive actual media observations later, resolve dependencies, and reconstruct every previous state.

**Create now. Render now. Observe later. Collapse and reconcile. Preserve the entire history.**