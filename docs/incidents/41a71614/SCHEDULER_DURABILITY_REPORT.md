# Scheduler durability report

Capture 41a71614-7742-47c4-b8de-e5434634ed28

Read-only inspection of %LOCALAPPDATA%/TMO/tmo.sqlite3 on 2026-12-28. SQLite integrity_check returned ok. Schema discovery identified events and causal_edges. There is no separate scheduler jobs table for this pipeline. The durable V5CaptureScheduled event is the scheduler registration consumed by CapturePipeline.poll_schedule.

| Event | Type | Recorded UTC |
|---|---|---|
| 7cf3282d-38eb-4607-84a8-b8920508f900 | V5CaptureRequested | 2026-12-28T21:00:34.448121+00:00 |
| d7c72301-46c5-43e6-be8c-6ce99fa0c690 | V5CaptureScheduled | 2026-12-28T21:00:34.483090+00:00 |

Both aggregate and correlation IDs equal the capture ID. The scheduled event causation_id and causal_edges predecessor reference the request. Its payload is job_id=41a71614-7742-47c4-b8de-e5434634ed28:observation and target_utc=2026-12-29T20:56:00+00:00. The request has the same target, observation_authorized=true, request_reconstruction=false, and URL https://www.eluniversal.com.mx/. Exactly one scheduled event and zero claims were present before and after restart.

Temporal rules

- Frozen window start 2026-12-29T20:55:50+00:00 and end 2026-12-29T20:56:30+00:00.
- TemporalScheduler.evaluate returns DUE from window start through end inclusive. V5 poll_schedule additionally waits until target, so it emits V5CaptureDue no earlier than 20:56:00 UTC.
- ObservationService._dispatch checks effective authorization, durable registration, due event, target and window. It checks authorization again under the metadata lock before CaptureFence.claim. Host admission and resource availability can delay or prevent execution.
- The v5 dispatcher may claim at or after target through the inclusive window end. The next poll after the end records a missed window if not claimed. Browser capture must also satisfy the window checks. No exact-instant guarantee is made.

Source references src/tmo/application/v5_pipeline.py registered_job and poll_schedule, src/tmo/application/scheduler.py TemporalScheduler, src/tmo/application/v5_observation.py _dispatch, src/tmo/infrastructure/capture_fence.py claim, src/tmo/domain/temporal.py CaptureWindow.

The production capture has no physical capture timestamp yet. It remains scheduled and eligible for future dispatch subject to the checks above.
