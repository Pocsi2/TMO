# Phase 12.9.2.2.1 — Durable observation worker specification

## Status and basis

Architecture proposal for independent review. No application changes.
Based on RUNTIME_FORENSICS_12922_0.md and source fc5fe96.
Rodrigo's integration proposal is incorporated below. Product Owner authorized
this specification gate only. Implementation requires a subsequent authorization.

## Minimum architecture

Reuse SQLite events, CapturePipeline.poll_schedule, ObservationWorker,
ObservationService, CaptureFence and the existing Playwright and media stores.
Add a headless Python entry point owning the observation poll loop. GUI submits
and queries durable requests and owns projection work only. A worker process
runs independently of the GUI parent and holds a per-workspace worker lock.
Start or discover it on GUI startup and after a confirmed scheduling command;
a failed launch is visible and does not invalidate the durable registration.
Never infer execution from a running PID. Worker exit releases its OS lock.

The current GUI holds v5-workspace.lock for its entire lifetime and starts
both workers in v5_workspace.main. Do not launch a second instance against
this lock. Separate GUI single-instance ownership from observation-worker
ownership. Coordinate the migration so legacy GUI and new worker cannot
both dispatch. Retain SQLite claim fencing as the final guard. Browser
serialization currently uses a process-local lock. Introduce a shared
per-workspace OS lock for projection and observation browser use, acquired
with a bounded wait and recheck authorization and window before navigation.
Do not hold a SQLite write transaction during browser or filesystem I/O.

Windows reboot recovery requires an authorized startup mechanism. Prefer an
optional per-user Task Scheduler logon task launching the same headless entry
point, with single-instance enforcement and bounded restart policy. Installation,
removal and startup configuration require explicit owner consent. No service,
admin privileges or automatic installation by default. A logged-out, powered-off
or sleeping computer cannot guarantee capture. Without startup registration,
recover on next application launch and mark missed windows expired. A real
Windows logon/reboot test is required before claiming automatic reboot recovery.

## Durable state and transitions

T is the immutable target with its original window. K and projection artifacts
remain immutable. Authorization must precede registration. Store transitions
in the existing event stream with capture ID, causal ID, UTC timestamp,
idempotency key and applicable attempt/owner identity. Map existing events
where equivalent. Do not rewrite historical events.

| State | Transition and conditions |
|---|---|
| SCHEDULED | Authorized request and durable registration with matching T. |
| DUE | Clock reaches T within the immutable window. Before T wait. |
| CLAIMED | One transaction verifies authorization, registration, due, window, no cancellation or prior physical claim; assigns owner and attempt. |
| RUNNING | Owner records start before navigation; recheck consent and window before browser. |
| OBSERVED | Physical image and provenance exist; timestamp is actual capture time. |
| VERIFIED | Check PNG readability, dimensions, hash, identity and window against durable manifest. |
| COMPLETED | Commit verified evidence and completion idempotently. No further physical execution. |
| FAILED | Record definite failure and evidence without deleting prior artifacts. |
| RECOVERABLE | Storage or staging repair is possible without a second physical capture. |
| EXPIRED | Window ended before a safe unclaimed dispatch; never mark observed. |
| CANCELLED | Explicit authorized cancellation before claim, with reason. |

A crash after claim is potentially physical execution. Recovery may verify and
commit matching staged evidence without a browser. Otherwise record uncertainty
as V5ObservationUncertain and require an explicit recovery decision. Never
silently retry physical capture. A retry requires a dedicated audited policy
and must retain T, window and prior attempt; no retries after window expiry.
Storage errors use bounded backoff, surface failure and never synthesize state.

## Atomicity and ownership

Use BEGIN IMMEDIATE on the same SQLite connection for history validation
and claim insertion. Validate consent ordering, registration, target, window,
cancellation and existing fence inside that transaction. Persist owner UUID,
attempt UUID, target, window and causal predecessor. Unique idempotency keys
protect concurrent writers. Cancellation uses the same transaction boundary.
If cancellation wins, no claim can follow. If claim wins, report already
claimed and do not promise interruption of a physical browser operation.
A process-local metadata lock alone cannot provide this guarantee. A worker
rechecks authorization before navigation. Lost ownership or uncertain state
never authorizes a second claim.

On startup acquire the worker lock, inspect durable events and staged files,
verify evidence before completion, and resume only unclaimed jobs still eligible.
An interrupted worker cannot claim ownership based on a stale PID or lease.
Projection and export remain independent of observation; reading or copying
files cannot cancel jobs. Reconciliation requires both verified artifacts and
preserves their original identities.

## Acceptance for the implementation gate

- Isolated subprocess test closes GUI and proves the worker executes a local
  fixture at T; restart recovers the same request and target.
- Competing processes and repeated polling produce one physical claim.
- Race cancellation against claim in separate processes and verify the
  transactional outcome in each ordering.
- Kill a test worker after claim, during staging and after verification.
  Recover durable evidence or mark uncertainty without a new physical capture.
- Simulate SQLite unavailability, bounded retries and recovery. Test expired
  windows, corrupted PNGs and immutable projection hashes.
- Export, display and reopen do not cancel or recapture.
- Verify Windows startup behavior separately if claiming logon/reboot recovery.
  Record actual execution and limitations, never infer from task registration.
- Run focused and full regression suites and obtain distinct source review.

## Gate boundary

This is a specification. No production process, capture or scheduler is
modified. The next gate is claim ownership and idempotency implementation
only after Product Owner authorization and independent review of this contract.

## Windows packaging

The current scripts/tmo_next_windows_entry.py exposes smoke and GUI modes;
scripts/build_tmo_windows.py builds a windowed onedir bundle. The proposed
worker mode must use the same packaged executable with an absolute workspace
argument and existing bundled Playwright browser configuration. It must log
to bounded local files because a windowed executable has no console.
Test the packaged worker on Windows before asserting deployment support.

## Review correction — supervision and migration

A detached per-workspace supervisor owns the worker subprocess independently
of the GUI. It restarts an unexpectedly exited worker with bounded backoff
while durable work remains and reports repeated failure. Normal GUI exit or
forced GUI termination must not terminate the supervisor or worker. If the
supervisor itself dies, no restart is guaranteed without the authorized
Windows task; configure that task to restart on failure and enforce one
supervisor instance. Without it, recovery waits for the next application
launch. Test GUI kill, worker kill and supervisor kill separately. No process
can capture while Windows is off or outside the original window.

Use the existing v5-workspace.lock as the exclusive legacy exclusion lock
held by the new observation worker for its entire execution lifetime.
A new GUI uses a separate GUI-instance lock and never dispatches observations.
If the worker cannot acquire the legacy lock, do not start a competing worker
or permit new GUI browser work; expose the conflict. The old GUI or runner
must release its lock voluntarily. Do not terminate it. New GUI projection
browser work requires a verified worker ownership handshake and the shared
browser lock; if ownership is lost, fail closed. Legacy GUI cannot acquire
the legacy lock while the new worker holds it. Supervisor ownership has its
own OS lock. Test both startup orders and worker lock loss.

Claim insertion must atomically append both FactualCaptureFenceClaimed and
V5CaptureClaimed on the same SQLite connection and transaction, after
validating authorization and cancellation. If compatibility requires a
historical fence-only record, recovery treats it as potentially executed:
verify staged evidence or record uncertainty, never issue a fresh claim.
Cancellation uses the same write transaction and rejects already-claimed
work. Add crash injection at the transaction boundary and legacy split-gap
recovery tests.

## Independent review outcome

Esteban: APPROVED for the architecture specification only after the
supervision, migration and atomicity corrections above. The optional Windows
task must target supervisor mode, not the bare worker. The separate AI review
did not execute Windows startup tests. Implementation remains NOT_RUN.
Product Owner authorization for 12.9.2.2.2 remains PENDING.
