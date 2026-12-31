# Scheduler persistence evidence

Read-only local SQLite inspection on 2026-12-28 found one V5CaptureScheduled for ae47d723-14ae-4b53-8fdd-f5854dbe6e39 and zero V5CaptureClaimed events.

Job ID ae47d723-14ae-4b53-8fdd-f5854dbe6e39:observation
Registration event 9f2b52f8-6942-4fb9-88ef-5366e88d1701
Target 2026-12-29T19:53:33+00:00
Window 2026-12-29T19:53:23+00:00 through 2026-12-29T19:54:03+00:00
Authorization true, reconstruction false. The job target matches the original request. Effective authorization and the persisted registration are checked by ObservationService before dispatch and again before the capture fence.

The existing event store is the scheduler registration store. Reopening a local fixture database recovers the same registration, and repeated delivery does not create a second job or capture claim. The real incident was not rescheduled. Its target is still future at inspection; no actual external observation has been performed.

Test E is unit.test_v5_conditional.ConditionalTests.test_E_legacy_events_do_not_reactivate_disabled_pipeline. Test D also checks a real local browser capture after reopening the database.
