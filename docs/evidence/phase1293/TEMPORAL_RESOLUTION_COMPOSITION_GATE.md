# Gate 12.9.3.2 — Temporal resolution and pixel composition

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED (separate AI source review)
PRODUCT OWNER AUTHORIZATION: PENDING for 12.9.3.3

Base HEAD: 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Gate 1 and 2 changes remain uncommitted.

## Findings and correction

The production resolver uses half-open validity intervals and rejects evidence recorded after K. The model evaluates the effective time inclusively. Swap requires equal adjacent unmasked regions; reflection requires opaque unmasked pixels. The model accepts one declared rule per request and rejects extra rule fields; there is no multi-rule arbitration.

render_pixel_versions previously allowed the generic compositor to clip out-of-canvas regions. It now rejects out-of-bounds geometry and duplicate layer order before rasterization. Source pixels are read and hash-verified, never overwritten by this operation. Missing or corrupt assets fail. Transformations are deterministic declared operations and do not establish future website behavior.

## Evidence

Windows, Python 3.14, PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, QT_QPA_FONTDIR=C:\Windows\Fonts.

- python -m unittest discover -s tests/unit -p test_temporal_composition_boundaries.py -v: 6 passed. Covers effective boundary, late/missing/invalid/conflicting rules, invalid geometry, masked regions, missing/corrupt assets and cutoff.
- python -m unittest discover -s tests/unit -p test_pixel_temporal_resolver.py -v: 8 passed, including conflicting versions and direct-copy negative control.
- python -m unittest discover -s tests/unit -p test_temporal_execution_contract.py -v: 3 passed.
- python -m unittest discover -s tests: 394 passed in 513.464 s, exit 0. Qt emits mirrored API deprecation warnings.

## Review and limitations

Separate AI reviewer approved the source and tests after bounds correction. This is not independent human certification. Generic raster decisions still use REUSED for loaded resources even when transformed; flip flags and temporal_model.region_states record the actual operation. The legacy field was preserved for replay compatibility. No live external capture or native GUI acceptance was performed. No scheduler changes or new dependencies.

## Next gate

Stop. Product Owner authorization required for 12.9.3.3, controlled visual differentiation tests.
