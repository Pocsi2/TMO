# Phase 12.11.2 — Implementation

semantic_evolution.diagnose_scene compares the source bindings and evaluated scene by stable element ID. Geometry, visibility, paint order and source identity are compared independently from classifications, timestamps and PNG encoding. Rules are counted from actual decisions, with validity-eligible rules distinguished from executions. Effective changes require supported operation provenance. Invalid plans are blocked, and absent plans are not evaluated.

The versioned diagnostic is included in new pixel composition evidence. Replay includes it only when the original manifest contained it. Non-causal model plans are explicitly NOT_EVALUATED because they lack the causal scene contract. The existing renderer, selection and scheduler are unchanged. Causal composition failures propagate a blocked diagnostic through the worker event and capture metadata without publishing an image.

The workspace adds preflight intent and post-evaluation explanations. The viewer reads the diagnostic from the persisted input-resolution event, not an unverified on-disk composition manifest. Legacy results display DIAGNOSTIC NOT AVAILABLE — LEGACY MANIFEST.

No new external capture, dependencies, model, scheduler behavior or historical rewrites were introduced.
