# Scheduler registration evidence

The existing scheduler consumes V5CaptureScheduled events from the SQLite Event Store. The event ID is durable and the job_id payload is capture-ID:observation for new registrations. Its unique idempotency key is v5:observation:registered. The job is eligible only with effective consent, a matching target and no cancellation or terminal outcome.

Original incident 4081d826 has no V5CaptureScheduled event. Its two stored events are documented in SUBMISSION_FLOW_ROOT_CAUSE.md. The actual request was not authorized or changed during this work.

The local tests verify successful registration, the same job after reopening SQLite, duplicate submission, a failed registration followed by retry, and recovery after interruption between request persistence and registration. SCHEDULED is derived from a persisted registration. Legacy registration is recognized only after the applicable consent.

The local Chromium integration advances a test-only clock to the original target, dispatches through ObservationWorker, verifies the actual PNG dimensions and SHA-256 against observation.json and the manifest, and displays the verified image in the filesystem UI. No external El Universal capture was executed. Temporary fixture artifacts are removed after the test.

Target scheduling keeps the existing 10-second early / 30-second late window, with dispatch at or after the target. Actual capture time is stored separately.
