# Phase 6 — Regression and acceptance

Product Owner authorized Phase 6 after Phase 5 approval. Baseline `5856244`.

## Executed evidence

Windows, Python 3.14, PySide6 and Playwright Chromium. `PYTHONPATH=src`, `QT_QPA_PLATFORM=offscreen`, `QT_QPA_FONTDIR=C:\Windows\Fonts`, `python -m unittest discover -s tests -v` passed **319/319** in 329.545 seconds. Local log `work/phase6-final-regression.log`. The native Windows Qt subprocess explicitly selects the `windows` platform and closes a hidden native dialog without a capture.

| Known requirement | Executed evidence |
| --- | --- |
| Immediate composition and separate future job | `test_gui_tomorrow_projection_materializes_and_schedules`, `test_seven_day_projection_is_immediate_and_job_is_immutable` |
| Resource-level rendering and reproducibility | `test_real_layers_and_order_change_pixels`, `test_static_browser_layers_publish_and_recover` |
| PNG provenance and tampering | `test_static_browser_layers_publish_and_recover`, `test_source_provenance_tampering_is_rejected` |
| Missing inputs and independent scheduling | `test_missing_resource_blocks_projection_without_cancelling_job`, `test_layer_extraction_timeout_preserves_scheduled_job` |
| Vertical capture and target independence | `test_static_vertical_composition_preserves_document_coordinates`, `test_reconciliation_preserves_factual_viewport_for_full_page_projection` |
| Factual capture and reconciliation | `test_reconcile_compares_real_browser_resource_versions`, `test_factual_css_change_does_not_claim_resource_equivalence` |
| Read-only navigation and native dialog lifecycle | `test_reconcile_compares_real_browser_resource_versions`, `test_native_dialog_close_without_capture` |

The seven-day test schedules a future coordinate and materializes immediately using a local fixture. It does not establish a physical observation after seven elapsed days. Real Chromium tests use loopback fixtures. Static absolute-positioned PNG layers on white are the supported composition class. Complex pages remain blocked.

## Acceptance boundary

The supplied Phase 6 specification ends at `### A` after “Add tests for”. The remainder of that list was never supplied. Known requirements have test evidence above. Complete Phase 6 acceptance requires the missing list or an explicit Product Owner decision to adopt the documented known scope. No unknown tests are represented as passed.

Esteban independently returned **APPROVED for known Phase 6 technical coverage only**. The missing test list remains uncertified.

## Product Owner decision

The Product Owner explicitly approved closing Phase 6 with the documented known scope. **PASS — accepted scope**. The omitted test list remains outside this acceptance. This decision does not expand support to complex web layouts or establish a seven-day elapsed physical observation.
