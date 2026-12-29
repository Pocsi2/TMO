# Phase 5 — UI and temporal navigation

Product Owner authorized Phase 5 after Phase 4 approval. Base commit `31d8930`.

Capture Workspace shows the projection source time, target, strategy and hash, and reconciliation differences when available. The temporal navigator opens the committed source, selected version or verified difference image. Its read-only evidence panel exposes composition decisions, resource layers, pixel comparisons and reconciliation provenance. Historical seek restricts available versions to the selected recorded time. Missing auxiliary artifacts remain unavailable.

Auxiliary image reads bind the selected role, event and hash and verify the PNG before display. Navigation does not invoke a browser capture.

## Evidence

Real Chromium and Qt offscreen integration test `test_reconcile_compares_real_browser_resource_versions` exercised source, difference, version selection, historical seek and no-network navigation. Full regression `PYTHONPATH=src`, `QT_QPA_PLATFORM=offscreen`, `QT_QPA_FONTDIR=C:\Windows\Fonts`, `python -m unittest discover -s tests -v` passed **317/317** in 357.344 seconds. Local log `work/phase5-regression.log`.

Inspected Qt screenshot `work/phase5-evidence-fonts-20261228/phase5-navigator.png`, SHA-256 `744a991b4bbb819b844d2c208052ffaabd51028e2fcc620b27816515a27d898c`. Media and databases remain local. Qt offscreen on Windows blocked on dialog close, so the automated test hides and schedules deletion of the dialog. Native Windows dialog closing remains unverified.

Esteban independently returned **APPROVED — Phase 5 technical gate** with the native-close limitation recorded. Phase 6 requires Product Owner authorization.
