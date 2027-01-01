# Rodrigo — Phase 12.11 temporal assessment

Independent AI consultation, Stage A only. No implementation or external capture.

The existing pixel resolver already selects evidence at K and T. Pixel identity is capture-scoped, so logical scene and element identity must be explicitly maintained. A versioned rule adapter should resolve eligible rules and causal inputs before passing a layer plan to the existing compositor. Do not reuse raster paint order as causal order.

Use half-open validity, recorded_at <= K, deterministic dependency ordering, atomic cycle/missing-required-input rejection and per-element provenance. A declared motion is SIMULATED under that model, not an observed future event. Preservation is PRESERVED, and unsupported external changes remain UNKNOWN.

The existing temporal-media domain has topological ordering and dependency resolution, but its composition identity and product constraints differ from the active pixel workflow. Reuse its proven patterns where compatible. The optional-layer cycle reproduction in the audit shows why compositor fallback cannot validate causal rules.

Recommendation: proceed to explicit Stage B/C contracts only after owner authorization. Preserve historical replay and the independent observation scheduler. Timestamp authenticity remains outside hash integrity.

## Stage B/C assessment

Decision: APPROVED for design direction after clarification. The contracts now distinguish source validity from output validity, element expiry from rule expiry, and known coverage from uncovered pixels. They exclude post-K rule content and require explicit handling of unknowns. No implementation or tests were performed by this consultant.

## Implementation re-review
AI review: APPROVED for the bounded causal scene scope. The reviewer independently ran 14 scene tests. The initial review rejected trigger semantics and incomplete rule provenance. The revised code records content hashes, versions, event sequence and Qt version, selects by persisted sequence and binds replay to original events. Clock rollback replay is covered. Limitations include opaque horizontal source tiles, the supported rule subset and wall-clock cutoff limitations for new queries. This is an AI technical review, not human certification.
