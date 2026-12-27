# Phase 9 — Windows desktop

Status IN_PROGRESS. Phase 8 PASS is recorded in the gate register.

## Desktop workspace

PySide6 workspace provides a dark visual system, teal accents, navigation rail, overview cards, capture request form, timeline and evidence views, diagnostics, recovery and system event views. Projection submission uses production admission and SQLite. Observation previews read stored PNG files. Displayed diagnostic payloads use an allowlist.

Install with `python -m pip install -e .[desktop]` and launch with `python scripts/run_tmo_desktop.py`. Data is stored in the user's LOCALAPPDATA/TMO directory.

## Verification

[Regression](PHASE_09_GUI_REGRESSION.json) passed 173/173 on Windows 10, Python 3.14.11 and SQLite 3.50.4. Qt offscreen smoke tests verified navigation and diagnostic redaction. Visual inspection of an offscreen render was limited by the environment's font rendering.

## Remaining work

Connect the desktop to an operational capture dispatcher and recovery controls, verify the image viewer with real stored evidence, add richer timeline and reconciliation comparison, and verify native Windows accessibility and display scaling. System monitor currently displays recorded scheduling and fence events. This design has no award certification. Independent review and owner approval are pending. Phase 10 remains gated.
