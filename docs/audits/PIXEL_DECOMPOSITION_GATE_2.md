# Pixel decomposition — Gate 2

## Scope

Phase 2 adds deterministic extraction and reconstruction of pixel regions.
It does not alter the scheduler, UI, browser capture or production projection
dispatch. Temporal version selection and integration are reserved for later gates.

## Implementation

- `src/tmo/domain/pixel_regions.py` defines region geometry, identity, layer
  order, provenance, observation time, pixel and artifact digests, optional
  alpha masks, and observed/derived/composed/unknown classifications.
- `src/tmo/application/pixel_decomposition.py` extracts bounded rectangular
  crops from verified PNGs, publishes content-addressed assets without
  overwriting them, verifies files on read, and reassembles regions in order.
  A full frame, explicit overlapping rectangles and alpha masks are supported.
  Unmasked crops copy RGBA scanlines to preserve RGB even at zero alpha.
  Masked
  crops use source-over composition. Coordinates do not imply semantic identity.

## Evidence

`python -m unittest tests.unit.test_pixel_decomposition tests.unit.test_temporal_compositor tests.unit.test_temporal_comparison -v`
returned 13/13 PASS on Windows with Python 3.14. Seven tests cover two-region
extraction, stable IDs, pixel equality, full frame, overlaps, masks, translucent
pixels across all 256 alpha levels, invalid bounds and digests, and corrupt assets. The test source is a
deterministic local image, not a live web observation.

## Limits

No automatic semantic segmentation or recovered browser layers are claimed.
Region records are returned to the caller; durable version manifests and the
production target-time resolver remain future gated work. Existing compositor
and reconciliation tests passed. Full regression is reserved for Phase 8.

## Independent review

Esteban identified premultiplication loss at low alpha during review. The
unmasked path now copies normalized RGBA scanlines and a regression test covers
all alpha levels. Esteban returned **APPROVED** for extraction and
reconstruction only. Product Owner authorization is required before Phase 3.
