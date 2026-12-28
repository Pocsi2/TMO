# Phase 11 — Release certification

Current status PASS. Release decision CERTIFIED under the documented scope. Earlier blocked assessments below are historical.

## Verification

Source/build checkpoint `7f54d7a4d7a7135f9d4d283ac3a8912fc5594844`. Windows 10, Python 3.14.11, SQLite 3.50.4, PyInstaller 6.22.3 and Playwright 1.58.0. Build started 2026-12-28 02:09:07 UTC and finished 02:10:31 UTC. [Build manifest](PHASE_11_BUILD_MANIFEST.json) records a clean tree before and after. Executable `dist/TMO/TMO.exe` SHA-256 `f47ad8eb8ece6b84cdc44ae54a994f6099a5871ca7812814c8344d384cb50484`.

- `python scripts/run_phase06_1_http_tests.py work/phase11-regression.json` — 189/189, zero failures, errors or skips. [Regression](PHASE_11_REGRESSION.json).
- `python scripts/check_phase_6_2_harness.py` and `python scripts/check_phase_6_3_docs.py` passed.
- `python scripts/measure_tmo_windows_lifecycle.py dist/TMO/TMO.exe work/phase11-gui.json` passed startup, shutdown and isolated database/ACL checks. [GUI](PHASE_11_GUI.json).
- `python scripts/measure_tmo_job_budget.py dist/TMO/TMO.exe work/phase11-job-smoke.json` and the same command with `work/phase11-job-capture.json --capture-test` passed. [Packaged smoke](PHASE_11_JOB_SMOKE.json), [source capture](PHASE_11_JOB_CAPTURE.json). Peak job commit 260214784 and 235614208 bytes respectively, zero remaining processes.
- Packaged privacy, failure, persistence and staged recovery probes passed in separate processes. Digests and original targets matched across reopen. [Probe and historical image readback](PHASE_11_PROBES.json). These probes use controlled local data.
- Rehashed four locally retained PNGs from the [Phase 7](PHASE_07_DUAL_LIVE_EVIDENCE.json) and [Phase 8](PHASE_08_LIVE_EVIDENCE.json) records; dimensions, hashes, distinct capture IDs and target offsets match. This is historical readback, not a new live navigation.

## Architecture inspection

ProjectionService commits the request and projection using SystemPhysicalClock and SQLite. CaptureFence guards one-shot execution and uncertain recovery. Browser and HTTP providers retain distinct evidence types. ReconciliationService checks evidence integrity and appends comparison records. HistoryReader replays stored events without invoking providers. These boundaries match the approved separation in [architecture](../ARCHITECTURE.md); the regression exercises their controlled integration paths.

## Release blockers

1. The phase register still lists Phase 6.1 HTTP as PENDING_REVIEW. Owner authorization to advance exists; distinct technical approval of that gate is unrecorded. Later regression coverage does not itself supply that approval. Obtain a distinct review or an explicit owner scope decision under the governing process.
2. The configured GitHub origin did not contain the source checkpoint on any advertised branch when checked. Publish an authorized non-force checkpoint and verify the exact final commit remotely.
3. A distinct reviewer must independently launch and validate the packaged executable and review the release evidence. The automated launches above were initiated by the implementation agent. Record the decision separately.

## Scope

Phase 8 physically covered +10/+15 minutes; seven-day boundaries were tested with test clocks. Seven elapsed days are not physically certified. Phase 9 manual keyboard traversal, Narrator, actual display scaling and dialog focus checks were waived and remain NOT_RUN. Clean Windows VM was waived and remains NOT_RUN. The 4 GiB job limit is process-tree commit on the developer host, with capture from source; 4 GB total-system compatibility is unverified. No new external capture was made in this phase.

Next action is to resolve the three blockers and update the release decision after independent review. No release approval is asserted.

## Corrective verification and independent review

Corrected source `746a9260afa329704faf88bdebd3adf847e4d1ce` was published to `origin/feature/phase-07-live-verification` and verified with `git ls-remote --heads origin refs/heads/feature/phase-07-live-verification`. The distinct Phase 6.1 HTTP reviewer APPROVED the corrected authorization separation. See the [HTTP gate](PHASE_06_1_HTTP_ACCESS_RESILIENCE_GATE.md).

[Fresh regression](PHASE_11_CORRECTIVE_REGRESSION.json) passed 190/190, zero failures, errors or skips. [Clean build manifest](PHASE_11_CORRECTIVE_BUILD.json) records executable SHA-256 `39b30e7551720c46e26f1abde9f2ab63bd02ba1e73e541d92fe8e336acc3de66`. [GUI](PHASE_11_CORRECTIVE_GUI.json), [contained smoke](PHASE_11_CORRECTIVE_SMOKE.json) and [source capture](PHASE_11_CORRECTIVE_CAPTURE.json) passed on the corrected build. The distinct [release reviewer](PHASE_11_INDEPENDENT_REVIEW.md) independently launched the packaged executable and APPROVED technical scope.

The earlier blockers for technical review and the published source are resolved. Publish this documentation checkpoint and verify it remotely. Record a separate Project Owner release decision before changing the final decision to CERTIFIED. Prior waivers and unverified physical limits remain in force.

## Project Owner release closure

Decision APPROVED. The Project Owner replied “aprovado” to the explicit request to close Phase 11 and certify the release under the documented scope. Recorded 2026-12-28T02:39:44.100213+00:00. Phase 11 PASS and release CERTIFIED for corrected source `746a9260afa329704faf88bdebd3adf847e4d1ce` and the executable identified in the corrective build manifest. The independent AI technical approval is recorded separately. This certification retains all documented waivers and limitations.
