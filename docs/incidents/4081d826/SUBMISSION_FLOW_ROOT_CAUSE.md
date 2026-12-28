# Submission flow root cause

Capture 4081d826-33e9-43c2-95a8-d678966f2c0c

Read-only inspection of the local TMO SQLite event schema and records on 2026-12-28. Baseline ca0d9cc. No user request or event was changed.

| Event | Recorded UTC | Type | Evidence |
|---|---|---|---|
| bec6bae8-ae4b-4c9f-ab9c-bf8cd03c8799 | 19:39:17.970273 | V5CaptureRequested | URL https://www.eluniversal.com.mx/, target 2026-12-30T19:38:57+00:00, authorization false, reconstruction false |
| 0c55dad4-4874-4af6-80b3-ed3538398d4d | 19:39:17.970273 | V5ObservationAwaitingAuthorization | Caused by the request, target unchanged |

Both correlation and aggregate IDs match the capture ID. The window is 19:38:47–19:39:27 UTC on December 30. No scheduled job, claim, or observed artifact exists for this request at inspection.

At baseline, src/tmo/gui/v5_workspace.py used Create capture, passed the unchecked capture_optin value and the unchecked reconstruction value to CapturePipeline.submit. The service validated the URL and target and persisted both flags unchanged. The event store contains no GUI click or dialog audit, so the exact physical click cannot be proven from these records. The baseline control did not require consent or explain that Create capture would only save an unauthorized request.

The first missing transition was explicit consent before submission. The scheduler correctly declined to dispatch an unauthorized request. The corrected primary action requires confirmation and records durable registration after request persistence.
