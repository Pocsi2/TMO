# Esteban — Phase 12.11 independent design review

Decision: APPROVED for the Stage A design direction only. Independent AI review, not human certification or implementation approval.

The source review confirms the existing K-scoped resolver, raster layers, separate observation lifecycle, source-bound replay and legacy media dependency graph. A thin versioned scene-rule planning adapter is justified. Do not introduce a second resolver or renderer.

The reviewer independently ran 26 focused tests successfully and reproduced an optional resource cycle that the generic compositor downgrades to MISSING while materializing another layer. The active pixel path supplies no dependencies. A scene rule evaluator must validate all causal cycles before rendering and reject them atomically.

Before implementation, define stable logical IDs, immutable rule versions, [valid_from, valid_until) and recorded_at <= K, deterministic dependency ordering, conflict policy, exact movement rounding, per-element provenance, and versioned replay. Keep causal order separate from paint order. Exclude post-K contents and IDs from the projection manifest. Missing metadata can still block cutoff determination.

Source-bound historical replay must retain its validation. Any evolved-scene replay needs its own versioned binding to the original evidence and rules. The scheduler and factual capture lifecycle remain independent. Product Owner authorization is required to advance.

## Stage B/C independent AI review

Initial verdict: REJECTED for implementation readiness pending clarification of causal inputs and outputs, trigger cycles and movement endpoints.

Re-review verdict: APPROVED for the revised design contracts only. Point-in-time evaluation, trigger edges, half-open endpoints, all-hidden behavior, deferred resize, underlay coverage and controlled renderer replay address the blockers. Test false triggers separately from missing required trigger evidence, and verify coverage after moving or hiding elements. The final trigger paragraph records this distinction.

This review covers design documents. No implementation, new runtime tests or release certification were performed in Stage B/C.

## Implementation re-review
AI review: APPROVED for source a7b07d2 within the bounded causal scene scope. The initial rejection identified missing version selection and replay binding. The reviewer inspected the fixes and ran 26 focused tests, then inspected the final UI text changes and ran one focused UI test. Replay binds event ID, revision, sequence and content hash. A durable cutoff watermark would strengthen new historical queries after a system clock rollback. Native human UI acceptance and release certification remain pending. No production files were edited by the reviewer.
