# Pixel composition architecture audit

## Scope and baseline

Phase 1 only. Repository HEAD `c3bced8710eee40f94e3f92b6421ea063f0abffa`.
The prior root-cause report and diagnostic test are untracked working-tree
changes from the preceding investigation and have been preserved. No production
code, scheduler or historical artifact was changed for this audit.

## Findings

1. **Source capture.** `src/tmo/application/capture.py:260–278` calls
   `take_vertical`, records the physical timestamp and stores PNG bytes through
   the media store. `v5_reconstruction.py:89–185` authorizes the source,
   acquires the browser lock, captures now, and verifies dimensions and digest.
2. **Copying.** Historical commit `4576db4` writes the same content to both
   source and projection. The local `e7297e01-a2df-4cdf-8a47-19238f692521`
   manifest records `carry-forward/1`; the files have identical SHA-256.
   Current HEAD retains `verify_carry_forward` for historical reads.
   The installed executable's exact build provenance has not been attested.
3. **Existing raster operations.** `src/tmo/application/temporal_compositor.py:38–132`
   validates PNG hashes, resolves layer dependencies and fallbacks, paints
   positioned images with opacity and rectangular clipping using QPainter,
   and encodes a new PNG. It supports order and overlap. General masks,
   transformations, region extraction and a version selector are absent.
4. **Current composition.** `v5_reconstruction.py:186–234` calls
   `composition_layout.render_layout` and persists the returned image and
   composition manifest. `browser_layer_adapter.py:24–43,70–150` extracts
   only a restricted static image-only DOM layout and same-session PNG
   responses. It cannot describe a general rendered page. The adapter is
   currently coupled to both projection and observation capture.
5. **Equality constraint.** `composition_layout.py:12–59` checks that the
   reproduced RGBA pixels equal the observed source. This validates the
   restricted layout extraction. It rejects legitimate changed target
   compositions, so that check belongs in a reconstruction test rather than
   in all temporal renders.
6. **Target propagation.** The request's immutable `target_utc` reaches
   `render_layout` and `compose`. The compositor rejects resources observed
   at or after target and records the target, but it has no production
   version selection by validity interval. Current fixture-side selection
   does not establish that capability.
7. **Provenance and UI.** `src/tmo/domain/temporal_resources.py` describes
   browser diagnostic resources, including optional pixel-region coordinates,
   without versioned pixel assets. `v5_reconstruction.py:212–234,312–372`
   writes manifests and verifies/replays composition. `v5_workspace.py:458–560`
   verifies committed PNG bytes before display. `capture_timeline.py:read_version`
   reads verified historical artifacts; `temporal_navigator.py:99–182`
   displays them without capture.

## Reconciliation

`temporal_comparison.py:compare_pixels` compares normalized RGBA and emits a
red changed-pixel mask, or reports differing dimensions. Resource comparison
currently depends on the static layout inventory. `v5_observation.py:314–439`
persists separate reconciliation and difference artifacts. Region-level
changes and displacement need pixel-region evidence; do not infer semantic
object identities from crops.

## Minimal correction proposed for approval

Reuse QImage/QPainter and the existing compositor. Extract deterministic
rectangular regions from verified source pixels into separately hashed assets,
with stable IDs, coordinates, provenance and explicit observed/derived status.
Preserve full-frame fallback without claiming recovered browser layers. Add
version records and a production resolver using the requested target and
known observation/validity bounds. Carry forward only observed versions where
the policy permits; expose unknown or missing data. Validity claims must have
provenance and future versions cannot be fabricated.

Render the resolved layers independently with deterministic order, placement,
mask/opacity and bounded transformations. Bind source, decisions, selected
versions and output to the existing event and manifest verification path.
Require pixel equality only for reconstruction checks. Keep source,
projection and observation immutable. Preserve legacy read support without
upgrading copied artifacts to verified composition.

Integrate pixel-region evidence into existing reconciliation and workspace
metadata. Chromium remains an authorized image source and pixel composition
must not require the DOM adapter. Preserve the scheduler and its authorization
and one-shot capture behavior.

## Risks and acceptance

Region identity across captures is not guaranteed by coordinates. Overlap,
alpha, clipping, bounds, image size, missing assets and changed dimensions
need explicit handling. Avoid storing secrets or private media in Git.
Existing static-layout records and legacy `carry-forward/1` must replay safely.
Tests must exercise production selection at distinct target times, verify
pixel output and provenance, reject a copy implementation, and preserve
restart, reconciliation and UI behavior. Real-site support requires separate
authorized evidence; synthetic fixtures do not establish semantic recovery.

## Gate 1

Esteban, separate AI architectural reviewer, returned **APPROVED** for the
audit only. The reviewer confirmed the cited capture, compositor, equality,
adapter, provenance and UI paths. The review does not attest a signed build
or general web composition. Product Owner authorization is required before
Phase 2. No implementation or overall verification is claimed by this audit.

Baseline: `python -m unittest tests.unit.test_temporal_compositor
tests.unit.test_temporal_composition_diagnostic tests.unit.test_temporal_comparison
tests.unit.test_browser_layer_adapter -v` ran 10 tests, all PASS on Windows
with Python 3.14. This is a focused baseline, not a full regression run.
