# Pixel provenance and artifact verification — Gate 5

## Implementation

`pixel_projection.describe_pixel_artifacts` records UTC and local target
coordinates, timezone, source time, composition rules, encoded byte sizes and
normalized RGBA hashes and comparison. The existing manifest includes source
and projection identities, paths, dimensions, SHA-256, selected version IDs,
region records, validity and provenance, renderer version and status.

`v5_reconstruction.py` binds the manifest to the source and input-resolution
events. After publication, verification reads the persisted PNGs and region
versions, checks the source crops, rerenders and compares the saved manifest
and output. Replay rejects changed provenance, artifact identity, format,
hashes, target or pixel evidence. Legacy read paths remain available.

## Evidence

The focused suite returned **22/22 PASS**, including two Chromium integration
tests. It covered pixel comparison with equal and different images, source and
projection hashes and sizes, target coordinates, replay and tamper rejection.
The local timezone metadata assertion and all four pixel-projection unit tests
also passed after the final timezone fallback adjustment.

Commands used `PYTHONPATH=src` and `python -m unittest` with
`tests.unit.test_pixel_projection`, `tests.unit.test_pixel_temporal_resolver`,
`tests.unit.test_pixel_decomposition`, `tests.unit.test_temporal_compositor`,
and the integration cases `test_pixel_projection_on_text_page_replays_without_dom_adapter`
and `test_static_browser_layers_publish_and_recover` from
`tests.integration.test_temporal_projection.TemporalProjectionTests`.

## Limits

The source is an authorized observed raster. The carry-forward result may
legitimately have identical pixels. Hashes and pixel equality do not by
themselves prove rendering; replay also checks the selected versions and
renderer evidence. No live external website was certified by these tests.
UI and future reconciliation acceptance remain separate gates.

## Review

Esteban returned **APPROVED** for raster provenance, independently checking
21 focused tests including local Chromium and replay. The review does not
certify UI, reconciliation or external sites. Product Owner authorization is
required before Phase 6.
