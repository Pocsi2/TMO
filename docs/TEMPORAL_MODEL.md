# TMO Temporal Model

## Clock ownership

| Clock | Source / use | Persisted? | Allowed scope |
|---|---|---:|---|
| `PhysicalClock` | OS UTC wall clock; request anchor, event timestamps, target-window checks, factual capture timestamps | Yes, as UTC instants | Production and tests that explicitly need real physical time |
| `MonotonicClock` | Timeout, elapsed duration, bounded waits | No wall-clock value persisted | Production and tests |
| `TestClock` | Deterministic progression through temporal boundaries, restart, retry, and multi-day scheduling | Test fixture state only | Automated tests only; not user-selectable or packaged as a product clock |

All persisted instants use timezone-aware UTC. Local timezone is retained only as request-input/display context. Naive timestamps are rejected. Ambiguous DST input requires the user to specify the intended offset/fold. Formatting in the UI never changes stored values.

## Request coordinates

At request commit, record a single `accepted_at_utc` anchor from `PhysicalClock`. Normalize the target to `target_utc`; calculate and freeze `window_start_utc = target_utc - 10 seconds` and `window_end_utc = target_utc + 30 seconds` under a versioned capture-window policy. Store original input timezone/offset for display. Request ID, target, and window are immutable after commit.

Normal UI policy permits targets from +1 to +7 days from the acceptance anchor. The planned live time-reference test is a dedicated explicit integration path using a real `T0` and targets `T0+150s`, `T0+210s`; it does not activate a production simulation mode.

## Distinct timestamps

| Field | Meaning |
|---|---|
| `accepted_at_utc` | Physical time when request is committed and its anchor is obtained |
| `target_utc` | Immutable intended capture instant |
| `scheduled_at_utc` | Physical time a schedule event is persisted |
| `attempt_started_at_utc` | Physical time immediately before browser work begins |
| `capture_at_utc` | Physical time sampled immediately after screenshot bytes are returned |
| `attempt_finished_at_utc` | Physical time browser attempt/cleanup finishes |
| `event_recorded_at_utc` | Physical UTC time event is durably appended |
| `website_displayed_time` | Optional value actually read from the external page, stored separately as untrusted page content |

Use monotonic measurements for navigation duration, browser timeout, queue wait, and total execution duration. Do not subtract monotonic values across process restarts or present them as dates.

## Capture window and recovery

The scheduler may start an attempt only while physical time lies inside the immutable window. If the application is offline and restarts after the window end, append `CaptureWindowMissed`; do not start a retry. A retry is allowed only while the original frozen window remains open and creates a new attempt ID linked by causation and retry provenance; the original request, target, and window remain unchanged. If an attempt started within the window returns screenshot bytes after the window closes, retain the factual observation and classify it as late/`RECONCILED_WITH_DIFFERENCES`; never label it on-time. If a retry cannot start before window close, the request ends as missed/unavailable. A retry outside that window is not attached to the original request. A user who still wants a capture must create a new linked request with a new target/window, and any observation is classified against that new request. Late recovery may record that an attempt or miss was discovered late, but it cannot convert a late capture into an on-time observation. Each attempt can succeed once, keyed by idempotency key.

System clock jumps are observable operational risks. Record the physical timestamps and monotonic durations available at each boundary; do not silently rewrite events. A future clock correction creates a new event and preserves the earlier fact.

## Timeline, replay, and causality

Replay requires a `recorded_at_utc` knowledge cutoff and folds eligible events by durable append sequence, preserving causal order. An event recorded after the cutoff is absent even if its occurrence time is earlier; a late recovery event therefore cannot rewrite what the application knew at a prior cutoff. Timeline display can sort the events in a chosen snapshot by occurrence UTC with stable event ID tie-break, and shows recorded UTC separately. The causal DAG records only real dependency links (request → schedule → projection → attempt → media verification → reconciliation). A dependent event is applied only when its causal predecessors exist in the snapshot. The DAG is not inferred from timestamp order and must reject cycles.
