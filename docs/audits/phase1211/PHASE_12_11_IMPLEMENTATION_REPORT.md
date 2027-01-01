# Phase 12.11 implementation
Source commit a7b07d28fbb62db13867c0413af2ddf3e3ea4f7b on feature/phase-07-live-verification.
Implementation commits 400458c, c7ff6bb and a7b07d2.

The existing pixel resolver and compositor remain in use. scene_evolution.py adds a bounded causal scene planner over opaque horizontal source tiles. The planner supports PRESERVE_STATE, SET_VISIBILITY and MOVE_REGION, validates dependency order and conflicts, and reports uncovered pixels as partial or blocks. A visibility rule emits its boolean as a trigger signal. Other supported operations signal successful execution. Required dependencies require execution even when their signal is false.

v5_pipeline.py persists explicit rule revisions as append-only events. Selection uses the latest eligible append sequence per referenced rule ID. The store recording timestamp is the K eligibility boundary. Inline rules are bound to the immutable request event. pixel_projection.py renders and replays the scene through the existing compositor. Replay binds the original rule event, revision, sequence and content hash. v5_reconstruction.py provides the production bindings. pixel_reconciliation.py compares the separately observed image in canvas coordinates. The scheduler is unchanged.

The workspace offers an explicit causal JSON model and shows its partial status, classifications, T, K and provenance. Packaged smoke covers causal raster rendering and replay with local synthetic pixels. No external site was accessed.

Scope limits include two horizontal source tiles in the current capture path, opaque source tiles, and the three supported operations. There is no inferred hidden background or general scene segmentation. Movement is an explicitly declared model and does not predict external changes. Unknown uncovered areas are transparent only in an explicitly permitted partial output.
