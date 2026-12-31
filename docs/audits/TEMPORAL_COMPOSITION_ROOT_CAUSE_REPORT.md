# Temporal composition root cause

## Verdict

Esteban independent AI review: **APPROVED** for the diagnosis only. General web
scene composition remains **BLOCKED**. No production code or scheduler changed
in this investigation. Corrective implementation requires Product Owner approval.

Classification **G**. The investigated artifact used a preservation path (A/E
for that execution). Current HEAD `c3bced8710eee40f94e3f92b6421ea063f0abffa`
contains a real but narrowly supported layer renderer (D). It is not accurate
to say no compositor exists in HEAD. No evidence establishes UI substitution (F).

## Production evidence

Capture `e7297e01-a2df-4cdf-8a47-19238f692521` in the local TMO store:
`reconstruction.json` declares `carry-forward/1`, 1280 × 2400, and both
`projection/source.png` and `projection/projection.png` have SHA-256
`edfb5a405f20f7cac052ca56d6bf130c58c5f3b58acebabb9e025f29fcd50ebb`.
No `composition_manifest.json` exists in that capture folder. Target is
2027-01-01 20:00 UTC. Capture media and local database remain outside Git.

The running application was located under the `temporal-navigation-4576db4`
distribution. The exact executable build provenance was not independently
verified. The observed manifest matches the historical code at commit
`4576db49864df5b5dcb70e440a47d4b37534683b` when resolved by Git
(use the full hash returned by `git rev-parse 4576db4` if recording a build).
The short commit and the observed renderer version establish the code match;
the directory name alone is not a signed build attestation.

## Call path

1. `src/tmo/gui/v5_workspace.py:196` submits through the workspace request
   handler; `src/tmo/application/v5_pipeline.py:32` persists the request and
   observation registration. `v5_worker.py:37` polls reconstruction work.
2. `src/tmo/application/v5_reconstruction.py:35,89` dispatches
   `CARRY_FORWARD_LAST_OBSERVATION` to `carry_forward`. It checks source
   authorization, obtains a browser slot and navigates via the observation
   browser service. `src/tmo/application/capture.py:260–282` screenshots and
   stores the source. Target is checked against the source timestamp.
3. In the historical `4576db4` implementation, `carry_forward` writes the
   same `content` to both source and projection, labels it `carry-forward/1`,
   and verifies equal digests. This explains the actual artifact without
   inferring composition from the hash alone.
4. `v5_reconstruction.py:281–288` retains historical verification for that
   format. `v5_pipeline.py:383–391` emits written, verified and completed
   events. The historical success proves file integrity and binding, not
   resource-level composition.
5. `v5_workspace.py:458–560` selects the committed artifact, checks the
   digest and PNG, decodes it and sets a QPixmap. Display scaling is for
   the viewer; no source-file substitution was found.

## Current HEAD

`v5_reconstruction.py:186–195,229–234` invokes `composition_layout.render_layout`
and persists its output separately; `:312–372` verifies composition on replay.
`src/tmo/infrastructure/browser_layer_adapter.py:24–43,70–150` accepts only
restricted static layouts of absolutely positioned images and same-session
PNG responses. Ordinary editorial pages with scripts, stylesheets, text or
other unsupported elements cannot pass this adapter. It does not extract a
general web scene. `src/tmo/application/composition_layout.py:12–59` verifies
layout and asset bindings and requires exact source-pixel reproduction.
`src/tmo/application/temporal_compositor.py:38–132` resolves dependencies and
paints layers with QPainter. Target time is recorded and guards source
timestamps; it does not select time-varying resource versions.

Carry-forward can legitimately reproduce the same pixels. Identical hashes
alone cannot prove copying; the historical write path does. Nor does a
different hash prove composition. Current layout validation requires source
pixel equality, so it cannot demonstrate a changed target scene through the
production layout path.

## Status semantics

Historical `RECONSTRUCTED` means a valid published PNG and manifest under the
legacy contract. It does not attest to a compositor invocation. Current
composition manifests bind renderer version, layout, resource hashes, target,
and output. `verify_composition` rerenders. Do not upgrade historical records
to composition-verified. A missing supported layout blocks new HEAD
composition while leaving future observation scheduling independent.

## Reproduction

From repository root with `PYTHONPATH=src` and project dependencies installed:

- `python -m unittest discover -s tests/unit -p test_temporal_composition_diagnostic.py -v` — 1/1 PASS.
- `python -m unittest discover -s tests/unit -p test_temporal_compositor.py -v` — 4/4 PASS.
- `python -m unittest discover -s tests/unit -p test_browser_layer_adapter.py -v` — 3/3 PASS.
- `python -m unittest tests.integration.test_temporal_projection -k test_static_browser_layers_publish_and_recover -v` — 1/1 PASS, local Chromium fixture.

The new diagnostic fixture supplies two observed resource versions and an
explicit test-only switch at a temporal coordinate. It checks red source,
blue target, persisted output, provenance and determinism. A negative control
patched the fixture's compositor to return its first output on every call;
the test failed as expected (1 failure, 0 errors). This tests the compositor
with fixture-side selection, not production temporal version selection.
No live El Universal composition was demonstrated.

## Minimal corrective design for approval

Retain legacy read compatibility and label legacy preservation separately from
verified composition. For new requests, require compositor evidence before
reporting composition verified. Extend the existing layer adapter only for
supported real dependencies, record resource versions and validity intervals,
and resolve them deterministically at the target before rendering. Keep
unsupported layouts explicitly blocked; do not crop the whole screenshot
into fake resources. Bind the selected versions, rule, target, output and
renderer to the existing manifest and event lineage. Do not change the scheduler.

Likely files: `v5_reconstruction.py`, `composition_layout.py`,
`temporal_compositor.py`, `browser_layer_adapter.py`, resource model and
workspace status presentation. Regression risks include legacy replay,
unsupported CSS/layout, resource size limits, browser timing and status
compatibility. Acceptance needs an end-to-end supported browser fixture with
target-based selection, a copy-negative control, immutable artifacts,
restart/replay and unchanged scheduling. Real-site support requires separate
evidence; no general web reconstruction claim is made.

## Review boundary

Esteban reviewed the diagnosis separately from the implementation investigator
and approved the diagnosis only. The review did not certify general web
composition or authorize implementation. No production correction was made.
