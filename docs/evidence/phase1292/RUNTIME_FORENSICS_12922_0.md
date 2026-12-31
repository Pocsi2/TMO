# Phase 12.9.2.2.0 — Read-only runtime forensics

## Scope and decision

Gate: PASS for diagnostic inspection. Independent AI review: APPROVED for the
findings only. Product Owner authorization for 12.9.2.2.1: PENDING.
Autonomous execution after GUI closure or reboot is NOT VERIFIED.
No application code, production capture, worker or scheduler was changed.

## Baseline and process

Repository branch feature/phase-07-live-verification at
5571a6d7cff6518ed141bbb902a9a1850418efbb, initially clean and synchronized.
The preceding source revision is fc5fe960caff207f15da80d874be4e10850d617b.
PID 19680 is pythonw.exe, running universal-observation-runner.py, started
2026-12-31 06:41:07 UTC. The runner acquires a QLockFile, starts recovery,
polls the pipeline and worker, and sleeps three seconds per loop. The lock
file names PID 19680. A read-only psutil handle inspection found the database,
WAL, SHM and lock open. No child processes or network connections were
observed at the sample instant. The startup log contained only the start
record. A three-second CPU sample increased from 2815.77 to 2817.08 seconds;
working set was 39,206,912 bytes and private bytes 35,516,416. This indicates
CPU activity during the sample, not proof of browser execution. No debugger
or injection was used. Exact loaded source commit cannot be established from
the process command line, current checkout or file timestamps. In particular,
the process started before the latest source commits.

## SQLite and capture lineage

Capture 72870b9e-a43e-485f-a337-4c30889efa9e was queried using SQLite URI
mode=ro and PRAGMA query_only=ON. Events were read in append_sequence order.
Snapshot at 2026-12-31 08:16 UTC:

| Sequence | Event |
|---:|---|
|216|V5CaptureRequested|
|217|V5ReconstructionRequested|
|218|V5CaptureScheduled|
|219|V5ReconstructionResolving|
|220|AccessAttemptReserved|
|221|V5ReconstructionSourceStarted|
|222|AccessAttemptReleased|
|223|V5ReconstructionSourceCompleted|
|224|V5ReconstructionRendering|
|225|V5ReconstructionInputsResolved|
|226|V5ReconstructionVerifying|
|227|V5ArtifactWritten|
|228|V5ArtifactVerified|
|229|V5ReconstructionCompleted|

Request recorded 06:37:38.869116 UTC, scheduled target
2027-01-01 20:00:00 UTC, window 19:59:50–20:00:30 UTC on that date.
Observation authorization is true. No due, claim, started, completed,
failed or reconciliation event exists for this capture at inspection.
The observation_artifacts table has zero rows. This is expected before T;
projection completion is not factual observation completion.

## Artifact integrity and ownership

Under %LOCALAPPDATA%/TMO/captures/2026/12/31/<capture-id>/:
- projection/source.png, 1280 x 4000, 2,015,066 bytes,
  SHA-256 dcbc6a57bd7278c1a569e1204c7423e88c51c74b40d94b47fa06a31aec2f40b2
- projection/projection.png, 1280 x 4000, 2,284,285 bytes,
  SHA-256 9e382e37975cb478947e8b23bac3504ae611711276600fc7cb049cb59e6d54e1

Hashes were computed from the physical PNG files and match the manifest.
The composition manifest records source observation 06:39:10.426598 UTC,
knowledge cutoff 06:39:11.818614 UTC and target 2027-01-01 20:00 UTC.
Request, manifest and reconstruction files remain untouched. No factual PNG
was found for this request. The active runner holds the workspace lock;
the lock file and open handles support ownership, not a future success claim.

## Architecture and recovery feasibility

src/tmo/gui/v5_workspace.py constructs and polls workers with Qt timers.
Closing the GUI stops polling and closes workers; a pending durable request
can be recovered on application startup but the GUI alone does not provide
autonomous execution while closed. The separate observed runner is a
specific process, not evidence of an installed Windows service or reboot
startup. Its survival across reboot was not tested.

src/tmo/application/v5_pipeline.py poll_schedule checks authorization,
registration and the target window. src/tmo/application/v5_observation.py
contains dispatch, authorization checks, artifact verification and recovery.
src/tmo/infrastructure/capture_fence.py uses SQLite transaction-based claims.
Process-local worker executors and retry state do not survive termination.
An uncertain claim must not cause automatic recapture. Cross-process
cancellation-versus-claim atomicity and actual reboot recovery remain risks.

## Next gate

Specify minimum durable worker ownership and startup/recovery semantics
before modifying source. Test GUI closure, crash, competing claims, storage
failure and expired windows on isolated fixtures. Confirm Windows startup
ownership separately. Never change T, K or the existing capture. No external
capture, process restart or production scheduler mutation was performed.

## Review

Rodrigo's separate read-only architecture review identified GUI lifecycle
coupling and durable fence boundaries. Esteban's separate AI review APPROVED
the diagnostic findings only, using read-only database and artifact checks.
Neither review proves future execution or certifies a new implementation.
STOP at 12.9.2.2.0 pending Product Owner authorization.
