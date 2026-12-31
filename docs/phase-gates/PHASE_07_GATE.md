# Phase 7 — Timeanddate live integration

Current dependency: Phase 6.2 must receive PASS and recorded APPROVED before Phase 7 execution. Timeanddate remains blocked pending documented permission for automated access and retention. Phase 8 remains gated.

Status `BLOCKED`. Base checkpoint `9884b0fd4815f6a7308987ce0278f679a279f0bc`. See [ADR](../decisions/ADR_PHASE_07_TIME_REFERENCE.md), [forensics](PHASE_07_FORENSIC_REPORT.md) and [Phase 6.1 audit](PHASE_06_1_AUDIT.md).

The [copyright policy](https://www.timeanddate.com/information/copyright.html) restricts extraction and permanent storage. Robots were retrieved successfully and the generic crawler check allowed the path, which supplies no retention permission. The [terms](https://www.timeanddate.com/information/terms-conditions.html) and [linking policy](https://www.timeanddate.com/worldclock/linking.html) were inspected. No authorization for automated screenshot retention was supplied. Live execution was not performed.

Browser initialization, external connectivity, UTC extraction, captures A/B, hashes, reconciliation and restart recovery for the new destination are `NOT_RUN`. No new screenshot paths or hashes exist. The fresh local regression passed 77/77 via `python scripts/run_phase06_1_http_tests.py`; see [audit evidence](PHASE_06_1_AUDIT_TESTS.json). Environment and timestamps are recorded there. No independent Phase 7 review has occurred. Phase 8 remains gated.

The post-configuration regression also passed 77/77 at 2026-12-27 08:39:22–08:39:47 UTC on Windows 10, Python 3.14.11 and SQLite 3.50.4. [Fresh regression evidence](PHASE_07_CORRECTIVE_REGRESSION.json). The new live command and UTC extractor remain unimplemented pending authorization. No live media artifacts exist for this destination.

## Current checkpoint

Phase 6.2 user-supplied final approval is recorded in its gate. Phase 7 remains BLOCKED for external permission. The [offline plan](PHASE_07_OFFLINE_PLAN.json) records two persisted projections using one physical anchor. Its SQLite database is in the corresponding local work directory and is excluded from Git. No browser, screenshots, UTC extraction or reconciliation were executed. The plan digests are projection digests, not screenshot hashes. Independent Phase 7 review is NOT_RUN. Historical Time.is evidence remains unchanged.

### Offline verification evidence

Base commit `c9adaa0c4271c3fc5354a3a3539e8f7ef48536fe`. On Windows 10 / Python 3.14.11 / SQLite 3.50.4, `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_07_PREFLIGHT_REGRESSION.json` passed 105/105 at 18:55:43–18:56:54 UTC on 2026-12-27. The harness check exited 0. The offline plan used `python scripts/prepare_phase07_reference.py --plan-local <new-directory>`; its database is in `work/phase07-preflight-2033f992-b697-4924-8cc9-095abf325b8b/tmo.sqlite3`. The [plan](PHASE_07_OFFLINE_PLAN.json) records projection digests. Screenshot paths and screenshot SHA-256 values are unavailable because live capture was NOT_RUN. Next action is documented site permission or an authorized alternative, followed by live execution and independent review. Phase 8 remains gated.

## Current dual-time assessment

Status PENDING_REVIEW. The historical Timeanddate gate above is preserved. The active candidate is httpbin.org/html under the revised ordinary-public-capture policy. Phase 6.3 has separate AI technical approval and Project Owner approval.

[Live evidence](PHASE_07_DUAL_LIVE_EVIDENCE.json) records one physical anchor, two independent capture IDs, HTTP 200, Chromium 145, two 1280x800 PNGs, distinct attempts and observations, verified SHA-256 and successful reconciliation. Both PNG hashes match because the page was static. Capture deviations were +1.941 s and +1.643 s. Both projections retain their original targets. The rendered page was visually inspected.

Local evidence is in the directory recorded in the JSON. Media and SQLite remain outside Git. Reopening the store verified replay and reconciliation without network access. [Full regression](PHASE_07_DUAL_FINAL_REGRESSION.json) passed 165/165 on Windows 10, Python 3.14.11 and SQLite 3.50.4. The regression ran with working-tree changes.

| Area | Status |
|---|---|
| URL policy | PASS |
| External connectivity | PASS |
| Browser navigation | PASS |
| Immediate projection | PASS |
| T0+150 scheduling | PASS |
| T0+210 scheduling | PASS |
| Observation A | PASS |
| Observation B | PASS |
| Artifact persistence | PASS |
| SHA-256 verification | PASS |
| Duplicate protection | PASS |
| Restart recovery | PENDING_REVIEW |
| Reconciliation | PASS |
| Read-only replay | PASS |
| Regression | PASS |
| Team Lead review | PENDING_REVIEW |

The runner uses two child request identities linked by a shared group reference. It does not yet provide an autonomous restart-resume command for a partially completed dual run. Store reopening passed; a process interruption between A and B and after staging still needs dedicated dual-run verification. Existing capture-fence and staging regression tests cover uncertainty and corruption at component level. Do not claim a full gate PASS until these gaps and independent review are resolved.

Run `python scripts/run_phase07_dual.py --execute --output <new-directory>` for a new physical run. Never reuse an existing output directory. Phase 8 remains gated.

## Project Owner decision

Recorded 2026-12-27T22:45:00.947558+00:00. Project Owner APPROVED the Phase 7 checkpoint 9ca6a00. Independent technical review remains PENDING_REVIEW. Interrupted dual-run recovery verification remains outstanding. Overall gate stays PENDING_REVIEW and Phase 8 remains gated.

## Final gate decision

Phase 7 PASS. Project Owner APPROVED at 01fc82c. Separate AI Team Lead APPROVED checkpoint 1a520fd after corrections and 170/170 independent regression. [Review](PHASE_07_INDEPENDENT_REVIEW.md). Human technical signoff was not supplied. Phase 8 is eligible to start.
