# TMO NEXT — Phase 12.9.3 final report

PHASE STATUS: PASS (automated local and one-shot public endpoint scope)
IMPLEMENTATION REVIEW: APPROVED (separate AI reviewers Rodrigo and Esteban)
PRODUCT OWNER AUTHORIZATION: GRANTED for Gate 12.9.3.6

## Source boundary

Source, tests and scripts committed at 811f094deac48624beddda322d15fd9f72cd7de7, parent 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Documentation is committed separately. No push was requested or performed.

Changed production files: src/tmo/application/pixel_projection.py, src/tmo/application/temporal_models.py, src/tmo/gui/v5_workspace.py.

Changed tests: tests/integration/test_temporal_projection.py, tests/unit/test_phase1293_visual_fixture.py, tests/unit/test_temporal_composition_boundaries.py, tests/unit/test_temporal_execution_contract.py.

Added verification scripts: scripts/verify_phase1293_visual.py, scripts/validate_phase1293_live.py, scripts/inspect_phase1293_live.py. Gate-specific reports in this directory describe the changes and evidence.

## Verified behavior

Model execution records explicit preserved/transformed region states, rules, assumptions and K/T. Legacy replay retains its historical evidence shape. The projection path rejects out-of-canvas regions and duplicate layer order. The GUI explains selected rules and displays verified artifact provenance. Scheduler behavior was unchanged.

Controlled fixture run3 produced exact expected pixels for preservation, before/at/after swap and reflection, with deterministic replay. The normalized PNG hashes establish preservation equivalence; raw PNG encoding metadata may differ. See CONTROLLED_VISUAL_DIFFERENTIATION.md.

Live capture 9bc1700e-9875-4f10-a14d-44d4bda3e67b used https://httpbin.org/html. Source 2027-01-01T02:29:24.103803Z, K 02:29:24.713487Z, T 02:31:50.763143Z, factual capture 02:31:53.551041Z. An explicitly authored horizontal reflection executed before T. The independent factual observation was 2.787898 s after T. Reconciliation measured 167976 changed pixels of 1024000. The model is a deterministic transformation, not a prediction of the external website. See REAL_WORLD_URL_VALIDATION.md for all five artifact hashes and the initial unsuitable example.com candidate.

## Evidence and tests

Environment: Windows, Python 3.14, PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, QT_QPA_FONTDIR=C:\Windows\Fonts.

- python -m unittest discover -s tests: first final run 396 tests, 1 failure, supervisor readiness timeout in test_gui_close_does_not_stop_local_factual_capture. Log work/phase1293_final_regression.log SHA-256 3190b68cb897fe04e69585fd624d0c1084a505db7f9a032de762c7f5de5ca1d8.
- The two GUI-close supervisor tests passed on isolated rerun.
- Full repeat: 396/396 passed in 487.670 s. Log work/phase1293_final_regression_retry.log SHA-256 f0cde43c92841b3b0b37c8e093670e1e6d2bfa6a11b449f98240269ebee05580. No source changes were made between runs. The cause of the intermittent timeout is not established.
- python scripts/verify_phase1293_visual.py --output <empty-directory>: five model cases and two rejection cases passed.
- python scripts/inspect_phase1293_live.py --workspace work/phase1293_live_httpbin: five PNG hashes and required lifecycle events verified.
- GUI local Chromium integration passed. Offscreen screenshot work/phase1293_gui/workspace.png SHA-256 6c0358d84d6a370b2676df929cebe7b24293dd08544be9fb52eb725cbcd156dc.

## Independent reviews

Rodrigo — APPROVED, AI temporal review. Inspected source and persisted evidence, independently reproduced RGBA reflection and pixel difference, verified K/T and lifecycle.

Esteban — APPROVED, AI technical review. Inspected actual diff, ran 33 focused local tests, rehashed five PNGs and checked GUI provenance, authorization, cancellation, duplicate protection and legacy replay.

These are separate AI reviews, not independent human certification. Both reviewers qualify the scope. The full-suite retry and timeout are implementer evidence.

## Limitations and next action

Native manual Windows visual acceptance and long-run interactive latency remain unverified. Qt mirrored API deprecation warnings remain. One public endpoint does not establish general external foresight. The original timed-out regression and first unsuitable candidate remain documented. No new external capture is needed to review the stored evidence.

Phase 12.9.3.6 closes the requested automated scope. Product Owner decides any release or further scope. Do not infer a packaged binary certification from this source-level gate.
