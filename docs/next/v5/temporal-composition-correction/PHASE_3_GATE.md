# Phase 3 — Independent rendering and provenance

Product Owner authorized Phase 3 after technical approval of Phase 2. Base commit `39e985b`.

The renderer creates projection pixels from independently verified PNG layers. The source screenshot and projection are separately persisted. The versioned composition manifest binds artifact identities, paths, creation and target timestamps, dimensions, hashes, source operation, browser and viewport, resource origins and locator digests, decisions, assumptions and renderer version. Local target timezone is retained when supplied. Resource origins omit paths and queries; the locator digest identifies the observed URL without publishing it.

Verification regenerates the composition, compares normalized RGBA pixels against the source, checks the complete event and manifest binding, and verifies the persisted files. The existing legacy verification path remains available. Tampered format, artifact identity and resource provenance are rejected.

## Evidence

Real Chromium local fixture: `tests.integration.test_temporal_projection.TemporalProjectionTests.test_static_browser_layers_publish_and_recover` passed after the format correction. The focused compositor, browser adapter and vertical tests passed 9/9 before the final format check; the format tamper test passed afterward. The compositor test `test_real_layers_and_order_change_pixels` verifies different layer order changes actual pixels.

Local evidence under `work/phase3-evidence-20261228/captures/2026/12/29/ff2ce55f-194e-44cc-b2e9-16b072c2f17f/` contains `projection/source.png`, `projection/projection.png` and `composition_manifest.json`. Both PNGs are 1280 × 800. Source SHA-256 `760bdf122c11485388a3574eff5a012706f8f4214fc10938b166853e367ad714`; projection SHA-256 `57b71f0a3cf0b2ffb212720261ba9b51a6ef63d98b47f92e7e697314a1daa48e`. Both images were opened and inspected. Their normalized pixels match for carry-forward; different file hashes alone do not demonstrate composition. Evidence media and databases remain local and excluded from Git.

Esteban independently returned **APPROVED — Phase 3 technical correction** after rejecting a missing format check. The adapter remains limited to static absolute-positioned PNG layers on white. Complex pages remain blocked. Phase 4 requires Product Owner authorization.

Full regression `PYTHONPATH=src`, `QT_QPA_PLATFORM=offscreen`, `python -m unittest discover -s tests -v` passed 312/312 in 340.384 seconds. The format check was added after the suite started and was verified separately by the real Chromium tamper test. Local log `work/phase3-regression.log`.
