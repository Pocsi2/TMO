# Phase 10 — Consultant acceptance plan

Status IN_PROGRESS. This plan consolidates the recovery and Windows packaging consultant recommendations. The consultants performed a code and evidence assessment. No new runtime acceptance or human signoff is implied.

## 1. Production recovery

Owner Engineering. Use isolated local fixtures, with test-only loopback guards as in tests/integration/test_playwright_capture.py. Keep production public-address and authorization checks intact. Exercise the real capture workflow, observation orchestration, SQLite event store, artifact storage and src/tmo/application/reconciliation.py.

| Case | Procedure | Required evidence |
|---|---|---|
| R1 | Capture a local page through the production workflow, reconcile and reopen the store. | Request, target, observation, PNG hash and reconciliation survive restart; event lineage matches. |
| R2 | Return main-document 403, delay response beyond timeout, and refuse a connection in separate cases. | Distinct persisted classifications and sanitized diagnostics; no successful observation or reconciliation. |
| R3 | Interrupt after claim before durable evidence, then reopen and dispatch again. | EXECUTION_UNCERTAIN; duplicate claim rejected and browser launch count unchanged. |
| R4 | Interrupt media publication, reopen and attempt recovery. | Incomplete evidence stays unresolved; complete staged evidence is hash-verified without a second physical capture. |
| R5 | Corrupt a stored artifact, reopen and reconcile. | Integrity failure; no successful reconciliation or silent replacement. |
| R6 | Exercise authorized retry after a failed attempt and after the original window closes. | Explicit causally linked authorization and unchanged provider/window; bounded retry inside window, rejection outside. |
| R7 | Restart after completed capture and replay history. | Original target and projection digest unchanged, one completed observation, reconciliation linked to original request, replay makes no network calls. |

Use tests/unit/test_capture_fence.py, tests/unit/test_phase07_recovery.py, tests/integration/test_playwright_capture.py, tests/integration/test_observation_orchestrator.py and tests/integration/test_reconciliation.py as starting points. Add missing end-to-end assertions and run the full regression. The packaged --verify-recovery probe covers controlled document staging and duplicate rejection only.

## 2. Clean Windows acceptance

Owner Windows validation. Use a fresh Windows 10/11 VM with a standard user, no Python, Playwright or browser cache. Record OS build, RAM, installed prerequisites, UTC time, source commit and executable SHA-256. Copy all of dist/TMO including _internal. Compare the hash with the build host. Launch TMO.exe, create a projection, close and reopen. Verify target, projection and writable LOCALAPPDATA/TMO data. Confirm bundled Chromium exits with the app.

From PowerShell in the distribution directory, create a fresh temporary test directory. Run the following commands with distinct output files and check each ExitCode. Use separate fresh data directories for persistence and recovery.

    $test = Join-Path $env:TEMP ("tmo-acceptance-" + [guid]::NewGuid())
    New-Item -ItemType Directory $test
    Get-FileHash .\TMO.exe -Algorithm SHA256
    $p = Start-Process .\TMO.exe -ArgumentList '--smoke',"$test\smoke.json" -Wait -PassThru
    $p.ExitCode
    $p = Start-Process .\TMO.exe -ArgumentList '--verify-persistence',"$test\persist","$test\p1.json" -Wait -PassThru
    $p.ExitCode
    $p = Start-Process .\TMO.exe -ArgumentList '--verify-persistence',"$test\persist","$test\p2.json" -Wait -PassThru
    $p.ExitCode
    $p = Start-Process .\TMO.exe -ArgumentList '--verify-failures',"$test\failures.json" -Wait -PassThru
    $p.ExitCode
    $p = Start-Process .\TMO.exe -ArgumentList '--verify-recovery',"$test\recover","$test\r1.json" -Wait -PassThru
    $p.ExitCode
    $p = Start-Process .\TMO.exe -ArgumentList '--verify-recovery',"$test\recover","$test\r2.json" -Wait -PassThru
    $p.ExitCode

Inspect JSON status and compare digest, target and hash across paired runs. Keep only sanitized outputs. A missing VM is NOT_RUN. Local probes cannot establish full production capture.

## 3. Resources and privacy

Owner Windows and security validation. Measure cold startup, idle working set, capture peak working set and CPU for the process tree, disk growth and shutdown duration. Record sampling interval, hardware and limitations against the approximately 4 GB target. scripts/measure_tmo_packaged.py measures local smoke on the build host and requires psutil; use PowerShell process snapshots on the clean VM without installing Python. Check process counts before and after success and failure.

Exercise canary credentials and query values in controlled diagnostics tests. Inspect persisted diagnostics and exports for redaction, verify user data ACLs and protected credential handling. tests/unit/test_forensic_privacy.py and tests/integration/test_access_resilience.py provide existing checks. Record exact results and retain raw logs outside Git.

## 4. Closure

Run python scripts/run_phase06_1_http_tests.py with a report path and the packaged smoke against the exact committed build. Record commands, UTC timestamps, source SHA, executable hash, test environment and limitations. Submit the evidence to a distinct technical reviewer. Record APPROVED or RETURN_FOR_CORRECTION and the reasons. Record Project Owner approval separately. Keep Phase 10 IN_PROGRESS until all mandatory evidence and approval exist. Phase 9 native acceptance remains deferred to release under the recorded owner exception.

### Production entry points and recovery constraints

Exercise DesktopDispatcher.capture in src/tmo/gui/dispatcher.py through BrowserObservationProvider.observe and FactualCaptureWorkflow. Verify the reconciliation result with the artifact store where required. Dispatcher polling should schedule only opted-in, unclaimed projections. Verify explicit authorize_recovery separately, including causal authorization and unchanged original window. An interrupted legacy attempt requires confirmed worker stop, an opaque reference and the applicable elapsed window/reservation conditions before recover_interrupted_attempt records interruption. It must not trigger a new browser execution. Compare PENDING_OBSERVATION, OBSERVATION_UNAVAILABLE and INTEGRITY_FAILURE outcomes against actual persisted evidence. Test provider and legacy paths separately when applicable.

## Specialist review of 9fa755b

Three independent AI consultative reviews covered recovery, Windows packaging and privacy/resources. Verdict RETURN_FOR_CORRECTION for closure. Phase 10 remains IN_PROGRESS. No human signoff is implied.

### Recovery — engineering

- R1/R2/R5 passed locally through DesktopDispatcher.capture with real Chromium. The tests bypass poll and authorize_recovery. Verify opt-in polling and durable scheduling without launching an unclaimed future capture.
- R3: interrupt after a durable claim and before evidence, reopen SQLite and attempt dispatch. Assert EXECUTION_UNCERTAIN, unchanged target and zero additional browser launches.
- R4: interrupt media publication before and after durable staging. Reopen and verify incomplete evidence stays unresolved and complete evidence can be verified without recapture.
- R6: exercise authorize_recovery following classified failure. Assert causal authorization, same provider and original window, bounded retry inside the window and rejection after expiry or uncertain execution.
- R7: reopen after completion, verify original projection digest, one observation and reconciliation lineage. Replay with network/browser launch prohibited and assert no new capture. Assert persisted diagnostics redact canary credentials and query values.
- Run tests/integration/test_phase10_dispatcher.py, tests/unit/test_capture_fence.py and tests/unit/test_phase07_recovery.py plus full regression. Add direct dispatcher assertions for the uncovered cases.

### Windows — packaging

- Copy the entire dist/TMO onedir to a fresh Windows 10/11 VM with a standard user and no Python, Playwright or browser cache. Record OS/RAM, source commit and TMO.exe SHA-256.
- Launch UI, create projection, close and reopen, compare target and projection under LOCALAPPDATA/TMO. Run smoke, failure, persistence and recovery probes using the commands in section 2. Verify paired outputs and zero orphan bundled browser processes after success and failure.
- Record timestamped sanitized outputs. Developer-host smoke does not certify a clean VM. Packaged probes do not exercise full production capture.

### Privacy and resources — security and performance

- Run tests/unit/test_forensic_privacy.py and tests/integration/test_access_resilience.py. Add canary checks for persisted diagnostics and exported reports after real failure/recovery. Inspect user-data ACLs with Get-Acl and verify any credentials use protected storage.
- On approximately 4 GB target hardware or VM measure cold UI startup, idle working set, peak capture process-tree memory and CPU, disk growth and shutdown duration. Record sampling interval and hardware. Check process cleanup after success and failure with Get-CimInstance Win32_Process. Define and record observed results against target constraints; smoke-only sampling is insufficient.
- Current sample is 2.548 s, 380874752 bytes sampled tree RSS and 2.516 CPU seconds on developer host. It is a local smoke sample with 100 ms sampling and may miss peaks or double-count shared memory.

### Final sequence

Complete local R3/R4/R6/R7 and privacy assertions, then clean VM and target resource measurements. Run frozen smoke and full regression for the exact committed source and executable hash. Submit evidence to a distinct technical reviewer and record the decision. Record Project Owner approval separately. Phase 9 native acceptance remains deferred to release under the owner exception.

### Recovery reviewer implementation findings

DesktopDispatcher.authorize_recovery uses FactualCaptureWorkflow directly and reconciles without artifact_store. Verify the post-retry artifact and lineage end to end. The provider fence marks non-status AccessFailure UNCERTAIN, including DNS, while capture.py's own fence can classify DNS as FAILED. Verify both paths and preserve conservative handling for uncertain execution. R2 assertions should inspect persisted AccessFailureClassified category, status and sanitized endpoint after reopening, alongside forensic redaction. Current timeout/reset tests only assert failure state and forensic event presence.

The privacy reviewer ran `PYTHONPATH=src;tests python -m unittest unit.test_forensic_privacy integration.test_access_resilience` with 5/5 passing. This covers source tests only. Packaged ACL and target-machine privacy acceptance remain open.

## Phase 10 scope exception

The Project Owner elected to skip clean Windows validation. The clean-VM procedure above is historical and waived for this phase. Record NOT_RUN for the technical test and WAIVED for the acceptance requirement. Clean-VM-specific privacy checks are waived. Local privacy, approximately 4 GB target resource evidence and independent technical review remain required. No clean Windows compatibility claim is made.

## Resource scope revision

Owner accepted the 4 GiB application process-tree commit budget for Phase 10 in response to the scope proposal. This supersedes the approximately 4 GB total-system requirement for this gate. Measure contained smoke and source capture, CPU, peak commit, temporary disk growth and cleanup. Record independent review and owner closure separately.
