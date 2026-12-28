# Phase 11 — Release certification

Status BLOCKED. Release decision NOT_CERTIFIED.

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
