# Gate 12.9.3.4 — GUI and request integration

PHASE STATUS: PASS (automated local scope)
IMPLEMENTATION REVIEW: APPROVED (separate AI reviewer)
PRODUCT OWNER AUTHORIZATION: PENDING for 12.9.3.5

Base HEAD 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Changes remain uncommitted.

## Changes

src/tmo/gui/v5_workspace.py now explains each model in the selection form and confirmation. The verified projection viewer shows model version, execution, pixel state, classification, counts of preserved/transformed operations, generation time, source time, target T, cutoff K, source hash and artifact path/hash. The observation-only workflow explains that no projection is created. Existing authorization confirmation and scheduler ownership are unchanged.

tests/integration/test_temporal_projection.py adds a real GUI submission and local Chromium projection test for a selected transformation. It checks the persisted model, verified image, metadata, scheduled job identity and deduplication.

## Verification

Windows, Python 3.14, PySide6, Playwright Chromium, PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, QT_QPA_FONTDIR=C:\Windows\Fonts.

- python -m unittest tests.integration.test_temporal_projection.TemporalProjectionTests.test_gui_selected_model_displays_verified_projection_provenance -v: 1/1 passed.
- Focused submission, workspace, local GUI, cancellation and browser responsiveness tests: 24/24 passed. Includes consent rejection, restart, duplicate dispatch and GUI timer checks.
- python -m unittest discover -s tests: 396/396 passed in 495.652 s, exit 0.
- git diff --check passed.

GUI screenshot: work/phase1293_gui/workspace.png (local ignored artifact, synthetic loopback source). Captured from the offscreen Qt workspace with window.grab(); inspected visually. It shows the selected rule, actual projection and provenance. Regenerate using TMO_GUI_GATE_EVIDENCE=work/phase1293_gui with the focused GUI test above and QT_QPA_FONTDIR set as shown. The initial test invocation used an incorrect discovery package and was corrected. A test initially looked for the generation timestamp in the projection summary instead of the artifact record and was corrected.

## Review and limits

Separate AI reviewer approved the source and automated local evidence. No independent human certification. Offscreen Qt evidence does not establish manual native Windows visual acceptance or long-duration interactive performance. The responsiveness test checks timer progress during a real browser worker; it is not a comparative latency benchmark. Qt mirrored API deprecation warnings remain. No public website was captured and no scheduler changes were made.

Stop before 12.9.3.5 pending Product Owner authorization.
