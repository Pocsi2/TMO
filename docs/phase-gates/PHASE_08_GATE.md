# Phase 8 — Long-horizon scheduling

Status PENDING_REVIEW. Phase 7 PASS and separate AI Team Lead APPROVED are recorded in the Phase 7 gate.

## Initial implementation

The daily series uses the production CaptureRequest horizon validation and ProjectionService. A caller supplies a stable series UUID and original UTC anchor. Each day receives a deterministic child ID and an immutable projection. Repeating the same series and anchor reuses the existing projections.

[Initial regression](PHASE_08_INITIAL_REGRESSION.json) passed 171/171 on Windows 10, Python 3.14.11 and SQLite 3.50.4. The new local test reopens SQLite, checks all seven targets, idempotent scheduling and DUE/MISSED boundaries using a test-only clock.

## Review status

The original seven-day elapsed-time certification requirement was superseded by the Project Owner's revised scope below. Independent technical review and the gate decision remain pending. Phase 9 remains gated.

## Revised acceptance scope

The Project Owner requested a shorter validation at T0+10 and T0+15 minutes. Product scheduling remains +1 through +7 days. The short-horizon interface is integration-only and does not change production admission. Test the seven-day boundary with automated tests and distinguish physical elapsed time from simulated clock tests. Run `python scripts/run_phase08_validation.py --execute --output <new-directory>` for a new physical run. Review actual PNG hashes, timestamps, reconciliation and replay before closing the gate.

## Physical validation results

[Live evidence](PHASE_08_LIVE_EVIDENCE.json) records two actual Chromium observations of httpbin.org/html at +10 and +15 minutes from one physical T0. Both returned HTTP 200, stored PNGs, passed SHA-256 readback, reconciled and replayed after reopening SQLite. The local evidence directory is recorded in the JSON. The two images have identical hashes for this static page.

[Full regression](PHASE_08_REDESIGN_REGRESSION.json) passed 172/172 with zero failures, errors or skips. The automated boundary test retains the seven-day maximum and production minimum. These results establish the revised 15-minute physical test and seven-day scheduling design boundaries. They do not establish seven days of actual elapsed operation.

Next action is independent technical review of the revised gate and evidence. The Phase 7 recovery tests remain available for fence, interruption and provenance coverage.

## Project Owner decision

Recorded 2026-12-27T23:22:46.126500+00:00. Project Owner APPROVED checkpoint cba9337 and the revised +10/+15 minute validation scope. Independent technical review remains PENDING_REVIEW. Phase 9 stays gated until the technical gate closes.

## Reported Team Lead decision

Recorded 2026-12-27T23:23:17.594292+00:00. Project Owner reported Team Lead APPROVED for Phase 8 checkpoint cba9337. Reviewer identity, findings and review evidence were not supplied. Independent technical review remains unverified and the gate remains PENDING_REVIEW.

## Final gate decision

Phase 8 PASS. Project Owner APPROVED; separate AI Team Lead APPROVED checkpoint 88bd7c1. [Independent review](PHASE_08_INDEPENDENT_REVIEW.md) records 172/172 regression and the scope limitations. Phase 9 is eligible to start.
