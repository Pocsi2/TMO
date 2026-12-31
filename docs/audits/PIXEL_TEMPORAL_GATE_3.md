# Pixel temporal version resolution — Gate 3

## Scope

`src/tmo/domain/pixel_versions.py` binds observed region records, validity
intervals, recording time and validity provenance to a content-derived version
ID. `src/tmo/application/pixel_temporal_resolver.py` persists and reloads
immutable version records, verifies their assets and selects versions using
the target and knowledge cutoff. Intervals are half-open. An open-ended last
observation can be carried forward. Expired, unobserved, unrecorded or
ambiguous versions are not silently substituted.

The resolver is production code. The test supplies observed pixel assets and
explicit fixture validity evidence, then passes the selected versions to the
existing raster compositor. Two targets select different versions and produce
different pixels. The fixture does not implement the selection algorithm.

## Evidence

`python -m unittest tests.unit.test_pixel_temporal_resolver tests.unit.test_pixel_decomposition tests.unit.test_temporal_compositor -v`
returned **16/16 PASS** on Windows with Python 3.14. Tests cover selection,
half-open boundaries, knowledge cutoffs, later observations, carry-forward,
conflicts, tampering, persistence and invalid timestamps.

## Limits and next gate

The version store and resolver are not yet connected to the production
projection dispatch. Phase 4 must bind the selected versions to the actual
renderer and persisted artifact. A validity claim requires real provenance;
the fixture's scheduled validity is test evidence only. No future pixels
are inferred. Existing scheduler and UI behavior are unchanged.

## Independent review

Esteban returned **APPROVED** for temporal selection. His boundary finding
was applied by requiring observation strictly before target, matching the
existing compositor. The 16 tests passed again with the boundary assertion.
Product Owner authorization is required before Phase 4.
