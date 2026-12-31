# Pixel composition integration — Gate 4

## Implementation

`v5_reconstruction.py` now obtains the authorized Chromium source PNG without
requiring the DOM layer adapter. `pixel_projection.py` extracts pixel regions,
persists versions, resolves them at T1 and calls the existing
`temporal_compositor.py`. The projection and source are published separately.
Replay verifies region provenance against the source and rerenders the selected
versions. Legacy verification paths remain available.

The compositor supports masks, quarter-turn rotations, flips and source
replacement. Exact untransformed replacement copies RGBA scanlines to preserve
hidden RGB. PNG resolution metadata is fixed for this path because Qt's default
screen DPI changed between headless rendering and a running QApplication,
causing byte-level replay failures.

The normal request produces carry-forward versions of the observed source
strips. The production rendering API also resolves multiple observed versions
when explicitly supplied. The application does not invent future versions or
automatically discover alternate versions across captures.

## Evidence

The targeted unit suite passed 19/19 tests covering extraction, temporal
selection, compositor operations, integrity, replay and Qt DPI independence.
Two local Chromium integration tests passed. They cover a text page without the
DOM adapter and persisted replay with tamper rejection. The standalone
seven-day scheduling test also passed.

Commands use `PYTHONPATH=src` and `python -m unittest`. Relevant modules are
`tests.unit.test_pixel_projection`, `tests.unit.test_pixel_temporal_resolver`,
`tests.unit.test_pixel_decomposition` and `tests.unit.test_temporal_compositor`.
Integration tests are
`test_pixel_projection_on_text_page_replays_without_dom_adapter` and
`test_static_browser_layers_publish_and_recover` in
`tests.integration.test_temporal_projection`.

## Limits and review

Esteban independently returned **APPROVED** for raster integration and
verified the DPI correction. A combined UI/observation test reached an
offscreen Windows dialog close hang; it is not counted as passing. UI,
reconciliation and complete regression remain gated for later phases.
No live external site or general semantic reconstruction is certified here.
No scheduler behavior was changed.

Product Owner authorization is required before Phase 5.
