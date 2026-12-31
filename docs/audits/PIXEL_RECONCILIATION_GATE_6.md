# Pixel reconciliation — Gate 6

## Implementation

`pixel_reconciliation.py` extracts and persists factual pixel-region versions
bound to the observation identity. It compares the verified projection and
observation, reports region changes, bounding boxes, RGB deltas and alpha
coverage, and provides bounded exact-patch displacement hints where possible.
Different image dimensions are reported explicitly.

`v5_observation.py` preserves both original PNGs, writes a separate reconciled
artifact and difference map, and binds the region comparison to the event.
Replay rederives pixel metrics and the difference image from persisted files
and verifies region versions and observation identity. The legacy comparison
path remains available for older projections.

## Evidence

Seven focused tests passed, including local Chromium integration for changed
page pixels, full-page versus viewport dimensions, and CSS changes. Unit tests
cover region provenance, alpha coverage, color differences and a known patch
displacement. The integration test checks immutable source and projection
files, repeat reconciliation and difference-artifact corruption.

Commands used `PYTHONPATH=src` and `python -m unittest` with
`tests.unit.test_pixel_reconciliation`, `tests.unit.test_temporal_comparison`,
and the integration methods `test_reconcile_compares_real_browser_resource_versions`,
`test_reconciliation_preserves_factual_viewport_for_full_page_projection`, and
`test_factual_css_change_does_not_claim_resource_equivalence` in
`tests.integration.test_temporal_projection.TemporalProjectionTests`.

## Limits

Pixel regions do not identify semantic web objects. Added or removed alpha
coverage is measurable; new or removed content on an opaque background is
reported as changed pixels. A displacement hint is an exact match of a small
patch, not proof that an entire object moved. No external site was tested.

## Review

Esteban returned **APPROVED** for raster reconciliation after independently
running four tests, including two local Chromium cases. Product Owner
authorization is required before Phase 7.
