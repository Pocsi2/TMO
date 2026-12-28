# Phase 10 — Windows executable

Status PASS. Independent AI technical approval and separate Project Owner closure approval are recorded below. The subsequent owner decision waives the four Phase 9 interactive checks. Phase 10 does not certify the release.

## Packaging

Run `python -m pip install -e .[desktop,packaging]`, then `python -m playwright install chromium` and `python scripts/build_tmo_windows.py` on Windows. The onedir distribution is dist/TMO/TMO.exe with its companion _internal directory. Keep the entire folder together. The build bundles the matching Chromium headless shell and Playwright driver. Runtime data stays in LOCALAPPDATA/TMO.

## Initial verification

[Packaged smoke](PHASE_10_PACKAGED_SMOKE.json) ran the frozen executable with --smoke and verified Qt navigation, SQLite and an actual local Chromium PNG. No external request was made. The build is local and binaries are excluded from Git.

## Remaining validation

Verify startup on a clean Windows machine without Python, persistent data and restart, browser cleanup, capture failure/recovery and resource usage. Verify the deferred Phase 9 accessibility checks before release certification. Independent review and owner approval remain pending.

## Independent review

Reviewer /root/phase10_reviewer returned RETURN_FOR_CORRECTION at 74695fe. Frozen smoke passed with external browser cache disabled. Clean-machine, persistence, cleanup, recovery and resource evidence remain pending. The Harness and DevGuide define the verification sequence.

## Packaged validation follow-up — 2026-12-28

Environment: Windows 10 build 19045, Python 3.14.11 for build and test tooling, SQLite 3.50.4. Baseline commit f8f7397241c982caf70a6fcd31a1eee2dd98d64b with working-tree changes to the packaged validation entry point. Executable SHA-256 d751dd13de32295011b55a9986335ea3adc386c677d44ea0e1c09ae53ba6fc86.

- Built with `python scripts/build_tmo_windows.py`. [Packaged validation](PHASE_10_PACKAGED_VALIDATION.json) records frozen Qt, SQLite and Chromium local PNG smoke, and two separate executable invocations reopening the same database. Projection digest and target matched. The second invocation rejected a duplicate claim and retained EXECUTION_UNCERTAIN. This is a controlled claim test, without a physical capture.
- [Portable smoke](PHASE_10_PORTABLE_SMOKE.json) passed from a copied distribution with the external Playwright browser cache path disabled. The developer machine still supplied Windows dependencies.
- [Resource measurement](PHASE_10_RESOURCE_MEASUREMENT.json) ran `python scripts/measure_tmo_packaged.py dist/TMO/TMO.exe docs/phase-gates/PHASE_10_RESOURCE_MEASUREMENT.json`. Local smoke took 2.82 seconds, sampled tree RSS peaked at 360873984 bytes, sampled CPU 2.58 seconds. RSS may double-count shared memory and sampling may miss peaks. [Smoke output](PHASE_10_RESOURCE_MEASUREMENT.smoke.json). Bundled processes remaining after the separate packaged validation run were zero.
- [Regression](PHASE_10_REGRESSION.json) ran `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_10_REGRESSION.json` with 178/178 passing, no skips. The report records the working tree and baseline commit.
- Clean Windows VM without Python, packaged capture failure and full recovery lifecycle, idle/disk/shutdown measurements, and a new independent review remain NOT_RUN or pending. No external capture was used. Phase 10 remains IN_PROGRESS. Phase 9 native accessibility acceptance remains deferred under the recorded owner exception.

Next action: validate the complete distribution on a clean Windows VM, exercise controlled packaged failure/recovery and record remaining measurements, then request independent technical review. Release certification also requires the deferred native accessibility checks.

## Corrective validation

The frozen --verify-failures probe passed against a loopback fixture: main-document 403, navigation timeout, local PNG, browser close and corrupt artifact rejection. See [probe](PHASE_10_FAILURE_PROBE.json). This probes browser and media primitives; it does not exercise the entire production recovery workflow. Build command: python scripts/build_tmo_windows.py. Executable SHA-256 D8383C27D8B33AC2EE0B25CC89DC60CDE0D814BC5DC8B118951264B85622C898. Environment Windows 10 Pro build 19045, 17,049,018,368 bytes physical RAM. No clean VM tooling was available on this host. Clean Windows acceptance remains NOT_RUN. Full production packaged recovery, idle/disk/shutdown measurements and independent approval remain open. See [fresh regression](PHASE_10_FINAL_REGRESSION.json). Phase 10 remains IN_PROGRESS.

## Independent AI technical re-review

Reviewed commit 71d53745ae432eae738fff3c35b3b05b19dfad16. Decision RETURN_FOR_CORRECTION. The reviewer confirmed the local probe uses Playwright and MediaStore directly, bypassing the production dispatcher and recovery workflow. Clean Windows VM acceptance, production recovery, network-failure diagnostics persistence and privacy/resource checks remain open. Earlier evidence used a different executable. No human approval was supplied.

[Exact-build rerun](PHASE_10_EXACT_BUILD.json) records the current executable hash, timestamps, commands and passing smoke, claim persistence and local failure probes. [Regression rerun](PHASE_10_REVIEW_REGRESSION.json) passed 178/178 against source commit 71d5374 with no tracked modifications; the only untracked file was the exact-build evidence JSON. These reruns address the build identification finding. Remaining gate status stays IN_PROGRESS. Next action is clean VM acceptance and a production-path recovery exercise, followed by another independent review.

## Packaged recovery follow-up

The new --verify-recovery probe passed in two separate frozen processes using a controlled HTTP document. It stages evidence through the real fence and artifact store, recovers it after reopening SQLite, and rejects a second claim. Projection digest, target and artifact hash matched. See [packaged recovery](PHASE_10_PACKAGED_RECOVERY.json). This does not exercise a physical browser capture or final reconciliation. The executable hash in that report identifies this newer build; prior build evidence is historical.

[Current build resource sample](PHASE_10_CURRENT_RESOURCES.json) covers local smoke only. Clean Windows VM, full browser workflow recovery, target idle/disk/shutdown measurements and privacy acceptance remain open. Follow the DevGuide checklist. Phase 10 remains IN_PROGRESS. Request another independent review after the mandatory checks pass.

Fresh regression passed 178/178 with the packaging probe changes in the working tree. [Regression report](PHASE_10_FOLLOWUP_REGRESSION.json). This run used the current source working tree based on 351298b. The packaged recovery result records a separate executable hash. Independent re-review is deferred until mandatory acceptance is complete.

## Independent technical re-review of 8bb3fd4

Verdict RETURN_FOR_CORRECTION. The independent AI reviewer verified the current executable hash against the recovery/resource evidence. The probe exercises the fence and artifact store with controlled bytes. Production browser dispatch, completed capture and reconciliation remain unverified in the packaged application.

Priority closure steps

1. Run production-path success, denial, timeout and network-failure scenarios with isolated fixtures. Verify durable sanitized diagnostics, interruption before durable media, corruption, completed restart, reconciliation, original targets and lineage, and no duplicate execution. Verify authorized retries remain inside the original window.
2. Measure cold startup, idle and capture peak memory/CPU, disk growth and shutdown. Verify writable user data and credential protection. Record the approximately 4 GB target context.
3. Run the full onedir application as a standard user on a clean Windows 10/11 VM without Python, Playwright or browser cache. Verify UI projection and restart under LOCALAPPDATA, packaged probes and process cleanup. Record OS, timestamps and executable hash.
4. Run smoke and full regression on the exact committed source and build. Submit the evidence and limitations for distinct technical review. Record owner approval separately.

Phase 9 native keyboard, display and Narrator acceptance remains deferred to release under the owner exception. Phase 10 remains IN_PROGRESS.

The [consultant acceptance plan](PHASE_10_CONSULTANT_ACCEPTANCE.md) consolidates the recovery and Windows consultant recommendations into cases and executable VM instructions. No new runtime results or approval were supplied by this consultation.

## Production dispatcher follow-up

Source commit 2aa10039436dab52be2375140ee43d36d7a349a1 adds local real-Chromium dispatcher integration tests and verifies staged provider screenshot integrity alongside the original screenshot in reconciliation. A corrupt staged copy now yields INTEGRITY_FAILURE. The tests use a loopback-only test guard without altering production network policy.

R1, R2, R5 and parts of R7 passed locally through DesktopDispatcher.capture. Tests cover success, persisted reconciliation on reopen, duplicate claim rejection, 403, timeout, connection reset and corruption of either screenshot copy. The tests call the source implementation, and do not establish packaged production capture or full interruption/retry coverage. The existing fence and recovery suite covers additional controlled states.

[Exact-commit regression](PHASE_10_DISPATCHER_REGRESSION.json) passed 183/183. [Frozen build](PHASE_10_DISPATCHER_BUILD.json) passed smoke, failure, persistence and staged-document recovery probes on the developer host. [Resource sample](PHASE_10_DISPATCHER_RESOURCES.json) measures local smoke only. Clean Windows VM, remaining production interruption/authorization cases, target resource and privacy acceptance remain open. Phase 10 remains IN_PROGRESS.

Specialist review at 9fa755b returned RETURN_FOR_CORRECTION. The consultant acceptance plan records the three reviews and prioritized closure criteria. No new runtime acceptance was executed in this consultation.

## Recovery corrections and verification

Source 5bcc9694db8455d89a42fba562d22549c8eae768 routes authorized browser retries through provider staging and verified reconciliation. Reconciliation refuses success when a capture fence remains uncertain after interrupted staging. Local Chromium tests cover explicit retry with original window and causal authorization, expiry rejection, interruption before and after staging, offline replay, opt-in polling and persisted denial diagnostic redaction including export canaries.

[Regression](PHASE_10_RECOVERY_REGRESSION.json) passed 189/189 on the clean source commit. [Frozen build](PHASE_10_RECOVERY_BUILD.json) passed smoke and primitive probes on the developer host. [Resource sample](PHASE_10_RECOVERY_RESOURCES.json) covers local smoke. Full production dispatcher tests ran from source. Clean Windows VM, target hardware resource and packaged privacy acceptance, and independent approval remain open. Phase 10 remains IN_PROGRESS.

## Local lifecycle and resource follow-up

[GUI lifecycle](PHASE_10_GUI_LIFECYCLE.json) measured the frozen executable identified by SHA-256 on the Windows 10 developer host with an isolated LOCALAPPDATA. Visible-window startup was 0.73 s, five-second idle sampled peak RSS 82,964,480 bytes, shutdown 0.086 s, and zero observed processes remained. The isolated database was created. Its directory and database ACL summaries showed zero broad allow/write rules for Everyone, Users and Authenticated Users. Inheritance was enabled. This is a limited ACL observation and does not certify credential storage or a clean installation.

[Capture resources](PHASE_10_CAPTURE_RESOURCES.json) sampled the source dispatcher test with real local Chromium at 50 ms. Peak process-tree RSS was 333,320,192 bytes, sampled CPU 2.84 s, and zero observed processes remained. RSS may double-count shared memory and sampling may miss peaks. These measurements used a 17 GB developer host. They do not establish performance on the approximately 4 GB target or packaged capture performance.

Reproduce with `python scripts/measure_tmo_windows_lifecycle.py dist/TMO/TMO.exe <report.json>` and `python scripts/measure_tmo_capture_test.py <report.json>` on the build host with psutil and PowerShell. The first launches the GUI in an isolated temporary data directory. The second runs the source integration fixture.

Remaining closure evidence: clean Windows standard-user VM, target hardware capture and resource measurements, packaged privacy acceptance and distinct technical review. No clean VM tooling was found on the developer host. Record reviewer and owner decisions separately. Phase 10 remains IN_PROGRESS.

## Phase 10 scope decision — Project Owner

The Project Owner explicitly elected to skip clean Windows validation in this session. Clean Windows VM compatibility is WAIVED for Phase 10 acceptance and remains NOT_RUN as a technical test. No clean-machine or 4 GB compatibility is claimed. This scope decision also waives checks specifically dependent on a clean VM, including clean-VM ACL and installation checks. Local privacy and integrity checks remain required. Target approximately 4 GB resource measurements remain open on suitable hardware or a resource-constrained environment. Independent technical review and separate owner closure remain required. Phase 10 remains IN_PROGRESS until the revised criteria are met.

## Revised scope verification

Source 0a1e9de4fce9b3470121f627666c5d2f37621150 passed 189/189 regression. The rebuilt executable SHA-256 is 6a9e0d9381b16cff83a8122d85b833c551e2939b514555010c274cdfa8bc0eec. [Packaged acceptance probes](PHASE_10_ACCEPTANCE_BUILD.json) passed smoke, synthetic privacy export, failures, persistence and staged-document recovery.

- Local privacy: PASS for synthetic redaction/export and the isolated ACL observations in [GUI lifecycle](PHASE_10_CURRENT_GUI.json). The product does not persist credentials; authorized integrations receive a caller-provided secure-state loader. The probe does not certify arbitrary external credential providers.
- Memory budget: [packaged smoke](PHASE_10_JOB_BUDGET.json) and [source Chromium capture](PHASE_10_JOB_CAPTURE.json) passed under a Windows Job Object 4 GiB committed-memory limit. Job CPU and active process counts are recorded. Both jobs ended with zero active processes. This constrains application commit, not total machine RAM or OS memory pressure. The capture test runs from source.
- Target hardware performance: still unverified on a 4 GB machine. The job measurements are supplementary constrained-environment evidence. Clean Windows remains WAIVED / NOT_RUN under the owner decision.
- Next action: independent technical review of the revised scope and evidence, including whether the constrained measurements suffice for the target resource requirement. Record the technical decision and owner closure separately. Phase 10 remains IN_PROGRESS.

## Independent closure review of c781012

Decision RETURN_FOR_CORRECTION (independent AI technical review). The clean Windows waiver is valid and limited to clean-machine acceptance. The reviewer verified the current executable hash, 189/189 regression, local privacy canaries and recovery evidence. No human owner closure is implied.

Remaining actions

1. Obtain representative approximately 4 GB total-system resource evidence including capture disk growth, or obtain an explicit Project Owner scope revision. The 4 GiB job commit limit excludes Windows and other processes. Source capture and packaged smoke cannot establish total-system behavior.
2. Strengthen scripts/measure_tmo_job_budget.py by launching suspended, assigning the process to the job, then resuming. Require positive peak accounting and zero active processes for PASS. Record failure if assignment fails.
3. Record build provenance with the source SHA and executable hash. Current hash identifies the artifact; it does not independently attest its build origin.
4. Re-run the relevant tests and request distinct technical review. Record Project Owner closure separately.

Phase 10 remains IN_PROGRESS. Clean Windows remains WAIVED / NOT_RUN.

## Phase 10 resource scope revision — Project Owner

The Project Owner responded “Vale, avancemos” to the proposal to accept a 4 GiB Windows Job Object process-tree commit budget for Phase 10. Record this as authorization of the revised resource criterion. The budget applies to application processes, including descendants, and does not establish performance on a machine with 4 GB total physical RAM. Actual low-memory machine compatibility remains unverified and may be considered during release planning. Clean Windows validation remains waived. Require contained smoke and source capture tests, CPU, peak commit, temporary disk growth and process cleanup evidence, a build manifest, fresh regression and independent technical review. Owner closure is recorded separately.

## Revised criterion verification

[Build manifest](PHASE_10_BUILD_MANIFEST.json) records clean source df75f6d6b168d2e8859f36ac7935d2396d643e8e before and after build, tool versions, UTC timestamps and executable SHA-256 1f11aca0e40509f271dda4f1c6f7951e83eb3afdac287cc2bb74624aabf50fff. This is a local reproducibility record, not a signed attestation.

[Contained smoke](PHASE_10_FINAL_CONTAINED_SMOKE.json) and [contained source capture](PHASE_10_FINAL_CONTAINED_CAPTURE.json) passed. The process is created suspended, assigned to the 4 GiB job, then resumed. Positive peak commit and zero active processes are required for PASS. Capture peak committed memory was 242393088 bytes, CPU 3.0 s and sampled temporary disk peak 307135 bytes at 100 ms. The disk figure is a sampled temporary-directory peak, including test overhead. The capture runs from source on the developer host. The scope does not establish 4 GB total-system compatibility.

[Regression](PHASE_10_SCOPE_REGRESSION.json) passed 189/189 at the clean source commit. Packaged privacy probe passed on the rebuilt executable. Clean Windows remains waived and untested. Submit the revised gate to the distinct technical reviewer, then record owner closure separately. Phase 10 remains IN_PROGRESS pending approval.

## Independent technical approval

Reviewed commit fa974a8648a8552bb2364cd3c2e54966d7b29ffb. Independent AI technical reviewer returned APPROVED for the revised Phase 10 scope. The reviewer verified suspended assignment, positive job peak, zero active processes, CPU and disk accounting, clean-source build manifest and hash, and 189/189 regression. The reviewer independently ran the packaged privacy probe successfully. This is a distinct AI technical review, with no human technical signoff claimed.

Phase 10 is PENDING_REVIEW for separate Project Owner closure. Clean Windows is WAIVED / NOT_RUN. Total-system 4 GB compatibility remains unverified. Do not advance to Phase 11 until the owner closure decision is recorded.

## Project Owner closure approval

Decision APPROVED. The Project Owner replied “aprovado” to the Phase 10 closure request at 2026-12-28T02:01:08.8372247Z UTC. The distinct AI technical reviewer approved the revised scope at fa974a8. Phase 10 is PASS. Clean Windows remains WAIVED / NOT_RUN. The accepted 4 GiB application process-tree budget does not certify 4 GB total-system compatibility. Phase 11 release certification is eligible to start. Phase 9 native accessibility acceptance remains deferred to release under the recorded owner exception.

## Subsequent Phase 9 scope decision

The Project Owner waived the four interactive Phase 9 checks. Historical references to deferral above describe the scope at the time of Phase 10 approval. See the Phase 9 gate for the current scope.
