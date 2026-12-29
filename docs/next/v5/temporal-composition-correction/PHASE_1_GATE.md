# Phase 1 — Resource model

Esteban: APPROVED after correction of identity handling. Product Owner authorization for Phase 2 remains pending.

The v5 source manifest now includes an inventory derived from browser diagnostics. Resource identity is scoped to the capture and type, with an opaque URL digest computed before URL sanitization. Observation identity is separate. URL digests identify locators, not content, and may be vulnerable to guessing. Legacy diagnostics without opaque keys have ambiguous identity.

No resource content, layout, dependencies or verified local files are inferred from request metadata. Those fields remain unknown until captured and verified. This phase does not implement a composition renderer; existing projection behavior remains in place.

Verification: `python -m unittest tests.unit.test_temporal_resources -v` passed 3/3. `python -m unittest tests.integration.test_temporal_projection.TemporalProjectionTests.test_immediate_projection_then_factual_observation_and_replay -v` passed 1/1 with real Chromium and a local fixture. Initial independent review rejected unstable identity; the re-review approved the correction.
