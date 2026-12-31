# Phase 4 — Temporal reconciliation

Product Owner authorized Phase 4 after Phase 3 approval. Base commit `754c052`.

Reconciliation verifies the original projection and factual observation, compares normalized RGBA pixels, and records changed pixel counts and a separate transparent difference PNG with changed pixels highlighted in red. The reconciled PNG remains the verified factual image, with that output policy recorded explicitly. Original artifacts remain immutable. Different dimensions produce a dimensional comparison without an invented pixel map.

For supported static layers, the factual browser records resource evidence bound to the capture event. Resource comparison uses opaque locator identity and content hashes, with added, removed, changed and moved states. The factual layers must reproduce the observed pixels before resource comparisons are reported. Missing or unsupported inventories remain UNKNOWN. Browser and viewport differences are recorded as configuration differences without asserting causation. The factual capture keeps its configured viewport.

Repeated reconciliation verifies the committed manifest, original images and difference artifact. Legacy records retain their previous behavior. No new external capture is initiated by reconciliation or replay.

## Evidence

`PYTHONPATH=src`, `QT_QPA_PLATFORM=offscreen`, `python -m unittest discover -s tests -v` passed **317/317** in 334.118 seconds. Local log `work/phase4-regression-final.log`. Focused Chromium tests cover changed resources, factual CSS mismatch, viewport differences and corrupted difference files. Unit tests cover pixel dimensions and resource changes. A final test-only change restores the deliberately corrupted file after checking it.

Local Chromium fixture evidence: `work/phase4-evidence-20261228/captures/2026/12/29/9005f896-cd1e-483d-a951-acb10c3a5d18/reconciliation/`. The manifest records 28,800 changed pixels of 1,024,000 and one changed resource. The inspected `difference.png` SHA-256 is `d70b19b6ab57090532103b464f69f5f81bdf8203095f38ac323e7d1d594f5ecf`. Media and databases remain local and excluded from Git.

Esteban independently returned **APPROVED — Phase 4 correction** after requiring factual pixel fidelity, preserved viewport behavior and correct resource position matching. Complex layouts remain outside resource comparison support. Phase 5 requires Product Owner authorization.
