# Event and state contract

Persist requested_at_utc, target_at_utc, original timezone/offset, reconstruction_started_at_utc, reconstructed_at_utc, observed_at_utc and reconciled_at_utc independently. Null means not yet known. Target is immutable. Normalize aware input to UTC and retain the submitted offset or zone for display. Accept T0 through T0+7 days inclusive in v5; reject past and later targets. T0 requests become due immediately. Existing v0.1 admission remains unchanged for legacy requests.

Request identity is a UUID. A job key is (capture_id, kind, version); duplicate delivery returns the existing job. Persist event and job transition in one SQLite transaction. Event payloads include capture ID, job key, attempt, causation and reason where applicable. Record retry eligibility and cap attempts. Claim work durably before side effects. On restart recover verified staged output, or mark execution uncertain; never repeat an uncertain physical capture automatically.

Reconstruction transitions REQUESTED → RESOLVING → RENDERING → VERIFYING → RECONSTRUCTED. RESOLVING may enter BLOCKED for missing or unverifiable inputs. Active stages may enter FAILED for execution errors. Only explicit revalidation may requeue BLOCKED; bounded retry policy governs transient failures. No success before committed verified artifact.

Observation transitions SCHEDULED → DUE → CAPTURING → OBSERVED, with FAILED, MISSED or UNCERTAIN terminal outcomes. Reuse the capture fence and access policy. Reconciliation transitions OBSERVED → RECONCILING → RECONCILED or FAILED. A blocked reconstruction does not prevent observation; record that no reconstructed counterpart exists and do not claim a comparison.

Logical events follow the Harness sequence. Commit reconstruction only after ArtifactWritten and ArtifactVerified. Reconciliation links verified original and observed artifacts, appends a new version and never changes either original. Read-only replay never launches a browser.

## Admission and handoff

Capture acceptance uses one physical T0. Require an aware timestamp with 0 <= target - T0 <= 7 days. Persist the original offset/zone and canonical UTC. A v5 request has its own validated admission contract; do not relax legacy CaptureRequest. Its scheduler coordinates use the existing target-10s to target+30s window. For T0, the window opens immediately on acceptance. The v5 handoff persists the same immutable target and window for existing scheduler/fence execution. Dispatch only within the window, never backdate an observation. A closed window is MISSED.

## Retry bounds

Reconstruction uses at most three attempts per job, with 1s and 4s delays after transient local I/O failures. Persist attempt and next eligible UTC. Invalid input, unsupported source and hash mismatch are BLOCKED with no automatic retry. Explicit input revalidation creates a new job generation. Capture follows the existing access policy and fence; uncertain physical execution is never automatically retried. Exhausted retries enter FAILED. A single worker claims eligible jobs transactionally.
