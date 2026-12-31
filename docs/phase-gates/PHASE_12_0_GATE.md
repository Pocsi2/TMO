# Phase 12.0 — Baseline and certification boundary

## Decision

PHASE STATUS: PASS

IMPLEMENTATION REVIEW: PENDING

PRODUCT OWNER AUTHORIZATION: PENDING

PASS applies to the baseline audit only. Phase 12.1 has not started. No application code, dependencies, binaries or tests were modified.

## Git baseline

- Repository: Pocsi2/TMO, local checkout.
- Requested target branch: main. Actual checked out branch: feature/phase-07-live-verification.
- HEAD: 98c29a5166550c12fe0f244997de7fd0060634ab.
- Local tracking branch matched origin/feature/phase-07-live-verification at inspection. This is the local remote-tracking reference, not a fresh remote query.
- Local main and origin/main: 7c3e940e2dec997b19fe9ae0597aba180b5848bc. No branch switch or merge was performed.
- Initial working tree: one untracked file, docs/audits/TMO_CYBERNETIC_CIRCUIT_MAP_V1.md. It was preserved. Tracked files were clean before this report.
- The certified source is an ancestor of HEAD, with 102 subsequent commits.

## Historical Phase 11 boundary

The Phase 11 gate, release certification, corrective build manifest and independent review identify source 746a9260afa329704faf88bdebd3adf847e4d1ce. The recorded release decision is CERTIFIED under its documented scope. The corrective regression was 190/190. The distinct AI reviewer approved technical scope and the Product Owner approved release closure separately.

The local dist/TMO/TMO.exe SHA-256 is 39b30e7551720c46e26f1abde9f2ab63bd02ba1e73e541d92fe8e336acc3de66, matching PHASE_11_CORRECTIVE_BUILD.json. This identifies the historical binary. It does not certify the current source or demonstrate a build of HEAD.

Historical waivers include clean Windows VM and manual accessibility/display checks. Physical seven-day endurance and 4 GB total-system hardware remain unverified.

## Comparison

Commands used

    git status -sb
    git rev-parse HEAD
    git rev-parse main
    git rev-parse origin/main
    git merge-base --is-ancestor 746a9260afa329704faf88bdebd3adf847e4d1ce HEAD
    git rev-list --count 746a9260afa329704faf88bdebd3adf847e4d1ce..HEAD
    git diff --name-status 746a9260afa329704faf88bdebd3adf847e4d1ce HEAD -- src tests scripts
    git diff --stat 746a9260afa329704faf88bdebd3adf847e4d1ce HEAD
    Get-FileHash dist/TMO/TMO.exe -Algorithm SHA256

The comparison reports 35 changed paths under src and 36 under tests. Across the repository it reports 227 changed files, 15,546 insertions and 2,603 deletions. The source changes include the V5 workspace, reconstruction and observation workers, pixel extraction, version resolution, raster composition, temporal models, reconciliation, export, SQLite changes and Windows build entry points.

The existing Phase 11 executable predates these changes. Current source behavior and the current executable have not been jointly recertified. The 35 source paths include additions and modifications; the comparison is cumulative across all intervening commits.

## Current baseline regression

    PYTHONPATH=src
    QT_QPA_PLATFORM=offscreen
    python -m unittest discover -s tests

Windows, Python 3.14. Exit 0. 354 tests passed in 368.317 seconds. Log retained locally at TEMP/tmo-phase12-baseline.log. Qt mirrored() deprecation warnings were emitted. This is a source regression result at HEAD with the untracked documentation file present. It does not establish packaged executable acceptance.

## Documentation discrepancies

- README.md:7 describes Phase 7 as blocked; later sections record its approval.
- README.md:24 describes Phase 6.3 as awaiting review; its subsequent section records PASS.
- TMO_STATUS.md:3 describes V5 Phase 5 closure and 245/245 tests. It omits the later temporal model work and Phase 11 certification.
- docs/PHASE_GATE_REGISTER.md records Phase 11 PASS at the historical source. It does not certify HEAD.
- The Phase 11 gate and release certification retain earlier blocker text before their corrective closure. Read the final closure sections for the historical decision.
- The latest model correction and Workspace reviews cover scoped source behavior. Native visual acceptance for the Workspace increment remains NOT_RUN.

## Evidence and limits

- phase-gates/PHASE_11_GATE.md
- phase-gates/PHASE_11_CORRECTIVE_BUILD.json
- phase-gates/PHASE_11_CORRECTIVE_REGRESSION.json
- phase-gates/PHASE_11_INDEPENDENT_REVIEW.md
- RELEASE_CERTIFICATION.md
- audits/TEMPORAL_MODEL_CORRECTION_GATE.md
- audits/WORKSPACE_MODEL_SELECTION.md

All paths above are relative to docs. No new build or external capture was performed. No independent review of this audit has been recorded. The next permitted action is independent review of this report followed by Product Owner authorization for Phase 12.1.

## Subsequent review

A separate Codex session issued APPROVED for consistency of the supplied report and Phase 11 manifest. Its earlier repository inspection was BLOCKED by execution policy. The evidence review did not independently reproduce Git or tests. Product Owner authorized advancement with "dale, avanza". Phase 12.1 audit is recorded in PHASE_12_1_GATE.md.
