# Incident trace df9843ef-192c-4821-84fe-c1afa0adc888

Read-only inspection of `%LOCALAPPDATA%/TMO/tmo.sqlite3` and its capture directory on 2026-12-28. SQLite schema discovered via sqlite_master and PRAGMA table_info. The events table contains append_sequence, event_id, event_type, aggregate_id, occurred_at_utc, recorded_at_utc, payload_json, causation_id, correlation_id and idempotency_key. There is no separate event-status column. All eight records have the capture ID as aggregate and correlation ID. Status below is the event's meaning.

| Event ID | Type / status | Recorded UTC on Dec 28 | Causation | Payload summary |
|---|---|---|---|---|
| cc772937-1815-4200-be29-46bcbca30727 | V5CaptureRequested / accepted | 17:49:28.410327 | none | URL, target Dec 30 17:48:43, authorization false |
| 7dff5f1b-6500-407c-986e-171c9d2e639c | V5CaptureScheduled / recorded | 17:49:28.410327 | cc772937 | target only |
| 4f9c5633-c0ab-4b27-b295-2c37bb95fdb4 | V5ReconstructionRequested / queued | 17:49:28.410327 | cc772937 | generation 1 job, attempt 0 |
| 75abd138-71c2-473e-9938-59e66d853703 | V5ReconstructionResolving / resolving | 17:49:28.926707 | 4f9c5633 | attempt 1, generation 1 |
| 05376d9e-24ec-4c7e-96cf-1e13b5cb1c3f | V5ReconstructionBlocked / blocked | 17:49:28.988258 | 75abd138 | No trusted snapshot registered for this URL and exact target |
| 1569088c-febc-4495-a470-4b67d45bda01 | V5ReconstructionRequested / queued | 17:49:51.274827 | 05376d9e | generation 2, attempt 0 |
| 1deffaa1-c809-4398-882d-4dab09a24e3d | V5ReconstructionResolving / resolving | 17:49:51.806370 | 1569088c | attempt 1, generation 2 |
| cc065f78-08d4-4118-a204-52295bccbb74 | V5ReconstructionBlocked / blocked | 17:49:51.870216 | 1deffaa1 | same reason |

Causation IDs are abbreviated in the table; full IDs appear in the corresponding rows. The causal_edges table agrees. No exception stack or renderer error was recorded.

The first unmet executable postcondition is V5CaptureScheduled: authorization was false. The event records a target, and no browser claim or execution occurred. The first reconstruction blocker is expected: the registry has zero matches for the exact URL and target. Revalidation repeated the same lookup. No rendering stage was reached.

The capture folder under `captures/2026/12/28/df9843ef-192c-4821-84fe-c1afa0adc888/` contains only request.json and manifest.json. No PNG, reconstruction.json, observation.json or reconciled version exists. No image dimensions or hashes can be verified. The manifest has an empty artifacts object. The UI displays its metadata and can only display verified image files.
