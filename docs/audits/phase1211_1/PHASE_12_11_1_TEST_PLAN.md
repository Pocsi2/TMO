# Validation and test plan

No source or test files were changed. Existing test command with PYTHONPATH=src and QT_QPA_PLATFORM=offscreen: python -m unittest tests.unit.test_scene_evolution -q. Result 14 tests passed in 3.972 seconds. This includes preservation, movement, visibility, cycles, K filtering, replay and independent factual fixture reconciliation. No external browser capture was run.

Additional read-only in-memory checks used the actual request's persisted pixel versions and plan_scene with copied specifications. Assertions passed for two-region preservation, empty rules, zero displacement, declared swap, visibility change and missing dependency rejection. These altered only in-memory specifications. No synthetic specification was persisted as an actual observation.

Required tests after authorization

- Two preserve rules: PRESERVATION_ONLY, 2 executed, 0 effective changes, 0 pixel mismatches.
- Empty and inapplicable rules: NO_RULES_APPLIED with evaluation and exclusion reasons.
- Move and visibility changes: STATE_EVOLVED or PARTIAL_EVOLUTION according to coverage.
- Zero movement and unchanged visibility: RULES_EXECUTED_NO_STATE_CHANGE.
- Missing dependencies and cycles: BLOCKED with no successful output.
- Unspecified external change: UNKNOWN; no invented content.
- Semantic change with equal pixels, and encoding-only hash difference: report independent semantic and pixel metrics.
- Existing factual fixture: projection immutable, observation independently recorded, reconciliation preserves both.
- Legacy manifests remain readable; UI summary and persisted diagnostic agree.
