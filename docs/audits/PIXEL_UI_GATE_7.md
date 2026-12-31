# Pixel workspace and temporal navigation — Gate 7

## Implementation

`v5_workspace.py` prioritizes the persisted image viewer, keeps storage
actions beside the capture tree and exposes scrollable provenance and paths.
`temporal_navigator.py` presents the selected artifact, source, strategy,
region inventory, hashes and reconciliation evidence. The size toggle displays
the original pixel dimensions. Source and difference actions are enabled only
after reading and verifying the corresponding files.

Navigation reads the event history and verified files. It does not dispatch
browser capture. Legacy artifacts remain readable.

## Evidence

`python -m unittest tests.integration.test_pixel_workspace_native -v`
returned **1/1 PASS** using native Windows Qt and a local Chromium fixture.
The probe compared the displayed pixmap with the persisted projection, opened
the source and difference views, selected observed and reconciled versions,
tested original size and historical seek, and confirmed the event count did
not change during navigation.

With `TMO_UI_EVIDENCE` set, the probe saves widget renders, a proof JSON and
an archive of the fixture's persisted capture, pixel regions and versions.
The latest local evidence is in `work/pixel-ui-gate7/`:
`capture-workspace.png`, `temporal-projection.png`,
`temporal-navigator.png` and `probe.json`. The JSON identifies the archived
artifact folder and projection SHA-256. Evidence is excluded from Git.

## Limits

The probe uses the Windows Qt platform with `WA_DontShowOnScreen` and Qt
widget grabs. It exercises real widgets and local browser artifacts, but
does not establish human interaction with the physical desktop. The paths
shown in the widget captures refer to the temporary test workspace; the
separately archived files preserve the evidence bytes.

## Review

Esteban returned **APPROVED** for the tested scope after independently running
the native probe and inspecting the workspace render. Product Owner
authorization is required before Phase 8.
