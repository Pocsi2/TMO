# TMO Next — architectural gap

## Required behavior

Submitting a URL with a target three days ahead creates an immutable intent and a stable composition identity. Resolve currently known references, persist a typed dependency graph and version, render a labeled pending slot immediately, and show it in the existing GUI. Schedule observation through the existing dispatcher with explicit opt-in. Physical capture later verifies the artifact and appends a linked composition version. Preserve the initial preview and observed media independently.

## Gaps

- ProjectionArtifact is structured-data-v1 with URL, target and digest. It has no visual scene, media slots or composition version history.
- The event DAG records causal predecessors. Typed media nodes, dependency resolution and alternatives require a separate domain representation linked to event lineage.
- Target time and recorded time exist in parts of the system. Introduce explicit valid-time and transaction-time semantics for composition queries without backdating observations.
- Workspace shows event tables and request controls. Add a lightweight Qt preview of the persisted scene and labeled pending dependencies.
- Reconciliation records comparisons, but does not create a new renderable composition version. Add an idempotent binding from verified observation to a successor version.

## Smallest implementation sequence

Phase 1 defines immutable TMC, nodes, references and version records with SQLite round-trip and validation. Phase 2 renders a pending slot in the existing Qt application, with restart and no-browser tests. Phase 3 extends graph resolution and branching. Phase 4 binds real observation and reconciliation. Phase 5 completes the workspace. No dependency additions are justified by this audit.

## Risks and acceptance

Prevent stale or unverified media from being presented as observed. Use deterministic ordering, bounded traversal and explicit missing references. Preserve original targets, hashes and versions. Separate read-only resolution from physical dispatch. Measure preview latency and memory in Phase 2. Existing GUI dispatch requires a running application and a physical capture window; missed windows remain missed.
