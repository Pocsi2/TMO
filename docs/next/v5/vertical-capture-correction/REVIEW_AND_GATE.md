# Extended vertical projection capture

## Decision

Initial implementation commit 16c1a115f199a0664151b745cbcbf830e358ea5b was independently APPROVED by Esteban for the projection scope. Follow-up adds bounded detection of disappearing editorial content and a visible UI scope label. Esteban independently APPROVED follow-up commit c82c5a20d7361cdb9dc56d0a23cc211076b406b8. Technical gate PASS for projection scope. Owner acceptance remains a separate decision.

## Evidence

Real Chromium navigated a controlled local HTTP fixture with a lazy editorial image. The test opened each PNG through Qt, checked the displayed pixmap, dimensions and SHA-256, and confirmed the future job remained SCHEDULED. Extended and full-page PNGs were also opened and visually inspected. The local proof and UI grabs are in work/vertical-evidence-cfa6758d7e4c40f3ac46390eeb2a603c/ (ignored, not committed). The proof lists exact artifact paths.

| Mode | PNG dimensions | SHA-256 |
|---|---|---|
| VIEWPORT | 1280 Ã— 800 | 56527f63b570a026913c1a038ded836185d626fc1f49ad5a2dbfb0ff5216ec6b |
| EXTENDED_VIEWPORT | 1280 Ã— 2400 | 950f90ce7f8e1a91bd7417e75ea3521b7f8d8c1144ca74e191290d25796e38ba |
| FULL_PAGE | 1280 Ã— 3500 | f3c7fb75249e0568f3443fe2f349eda4c3c4edf42784a373e65902ffc323b28e |

Viewport is 1280 Ã— 800 at scale 1. Extended defaults to 2400 px and clamps to document height, with the viewport as the minimum rendered document height. Full page uses rendered document dimensions. No image is stretched. The viewer scales down proportionally when needed and scrolls vertically.

Expanded captures scroll both axes within a bounded budget to activate lazy resources. A separate real-browser test checks an 1800 Ã— 900 document with an off-viewport editorial image, and another checks that a broken editorial image blocks projection while preserving the observation schedule. Large or slow documents can be blocked by the size, scroll or time limits. Full page checks whether visible editorial headings and images disappear during scrolling and blocks when detected. Arbitrary dynamic layouts and content beyond the bounded marker scan cannot be guaranteed.

## Initial regression

Command: `python scripts/run_phase06_1_http_tests.py work/vertical-final-regression.json` with `PYTHONPATH=src;tests` and `QT_QPA_PLATFORM=offscreen`.

2026-12-28T23:33:33.581126+00:00 to 2026-12-28T23:38:36.635954+00:00. 289 tests, 0 failures, 0 errors, 0 skipped. Windows 10, Python 3.14.11, SQLite 3.50.4. The log also contains Qt timer callback tracebacks from legacy workspace access to removed temporary databases; unittest reported success. These callbacks warrant test teardown investigation. Local logs remain under work/.

## Scope

Capture mode applies to immediate projection. Future factual observation retains the existing viewport and scheduling behavior. Reconciliation can therefore report differing dimensions for expanded projections. No external website was tested in this correction. No historical artifacts or requests were changed.


## Final regression and independent review

Commit c82c5a20d7361cdb9dc56d0a23cc211076b406b8 passed 290/290 tests, with 0 failures, 0 errors and 0 skipped. The command was python scripts/run_phase06_1_http_tests.py work/vertical-final-v2-regression.json. Execution ran from 2026-12-28T23:41:12.934173+00:00 to 2026-12-28T23:46:55.044358+00:00 on Windows 10, Python 3.14.11, SQLite 3.50.4. The log contains six legacy Qt timer tracebacks accessing removed temporary SQLite databases despite unittest success. Logs remain local under work/.

Esteban reviewed the final visibility checks, bounded diagnostic identifiers and visibility:hidden fixture. APPROVED for projection scope. Editorial markers use a bounded heuristic of 2500 nodes and diagnostic hashes; arbitrary virtualization can escape detection.

The offscreen Qt UI test verifies image loading and metadata. Its screenshot shows missing font glyphs in the offscreen environment, so visual text legibility on a normal desktop remains unverified. The actual PNGs were opened and inspected separately.
