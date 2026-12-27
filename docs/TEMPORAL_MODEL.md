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

Normal UI policy permits targets from +1 to +7 days from the acceptance anchor. The live Time.is test is a dedicated explicit integration path using a real `T0` and targets `T0+150s`, `T0+210s`; it does not activate a production simulation mode.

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

The scheduler launches capture only when physical time lies inside the immutable window. If an application is offline and restarts after the window end, append `CaptureWindowMissed`; never create an on-time observation after the fact. A retry requires explicit policy and creates a new attempt linked by causation and retry provenance; the original target remains unchanged. Each attempt can succeed once, keyed by idempotency key.

System clock jumps are observable operational risks. Record the physical timestamps and monotonic durations available at each boundary; do not silently rewrite events. A future clock correction creates a new event and preserves the earlier fact.

## Timeline and causality

Timeline display sorts event occurrences by UTC, with stable event ID tie-break. The causal DAG records only real dependency links (request → schedule → projection → attempt → media verification → reconciliation). The DAG is not inferred from timestamp order and must reject cycles.
