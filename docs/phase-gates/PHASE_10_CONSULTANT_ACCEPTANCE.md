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
