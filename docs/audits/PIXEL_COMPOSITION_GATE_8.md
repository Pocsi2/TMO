# Pixel temporal composition — Phase 8 acceptance

## Decision

PASS for the controlled Windows test scope. Esteban independently returned
APPROVED for this scope. Product Owner explicitly approved Phase 8 closure
in the conversation after reviewing the Gate 8 summary.
No claim of predicting future web content or universal website support is made.

## Regression

Base commit: c3bced8710eee40f94e3f92b6421ea063f0abffa.
Implementation and reports are working-tree changes, not a new commit.

From the repository root, with PYTHONPATH=src and QT_QPA_PLATFORM=offscreen:

    python -c "import unittest; s=unittest.defaultTestLoader.discover('tests'); r=unittest.TextTestRunner(verbosity=2).run(s); raise SystemExit(not r.wasSuccessful())"

Windows, Python 3.14.11, 341 tests passed in 409.600 seconds.
Output: work/pixel-gate8-regression-verified.log (local, ignored by Git).

The preceding run had four failures in vertical-capture tests expecting
the former DOM adapter to block. Those expectations were updated to verify
the actual browser frame, dimensions, lazy loading, persisted hash, UI
and independent scheduled job. Missing browser resources remain recorded
in diagnostics; no replacement pixels are invented. The final added
normalized-pixel equality assertion was separately executed successfully
with:

    python -m unittest integration.test_vertical_capture.VerticalCaptureTests.test_broken_horizontal_resource_preserves_browser_pixels_and_diagnostics -v

For this command PYTHONPATH also includes tests. Result 1/1 PASS.
An earlier diagnostic run emitted a 240-second faulthandler stack dump
during a long integration test and subsequently completed. It was not
a successful regression run. The final run above completed without that
diagnostic instrumentation. A prior discovery command used an incorrect
import root and was stopped before the corrected run.

## Acceptance evidence

- Extraction, reconstruction, overlapping layers and alpha
  composition are exercised in tests/unit/test_pixel_decomposition.py
  and tests/unit/test_pixel_projection.py.
- tests/unit/test_pixel_temporal_resolver.py exercises production
  target-based selection, knowledge cutoffs, immutable versions and a
  direct-copy mutation that fails the target pixel assertion.
- Production source capture and pixel rendering, independent scheduling,
  persistence, restart and tamper checks are exercised in
  tests/integration/test_temporal_projection.py with loopback Chromium.
- tests/unit/test_pixel_reconciliation.py and the browser integration
  cases verify independent comparison artifacts and preserved originals.
- tests/integration/test_pixel_workspace_native.py exercises native
  Windows Qt widgets with a real local Chromium fixture. The probe
  compares the displayed pixmap to the persisted PNG and verifies
  read-only navigation. Evidence is in work/pixel-ui-gate7/probe.json,
  capture-workspace.png, temporal-projection.png and temporal-navigator.png.
  The archived projection SHA-256 is
  b257d7b553341a03ec5502988fa08d46cc51ba49170b1b7ff5115253a97018c0.
  These files are local and excluded from Git.

## Limits

The native probe uses WA_DontShowOnScreen and widget grabs. It does not
establish human interaction with the physical desktop. Browser integration
uses controlled local sources, and the temporal version-change test uses
observed fixture versions. The production carry-forward workflow does not
automatically discover future versions. Pixel regions do not recover DOM
layers. No live public site or packaged Windows executable was validated
in this gate.

## Independent review

Esteban reviewed the production selection path, direct-copy negative
control, vertical test changes, native pixmap evidence and full regression.
Verdict APPROVED for the tested scope. Product Owner subsequently approved
closure in the conversation. See the separate phase reports for earlier review limits.
