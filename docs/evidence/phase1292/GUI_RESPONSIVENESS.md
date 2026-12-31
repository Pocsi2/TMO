# Gate 12.9.2.1 — GUI responsiveness investigation

Status: PASS for diagnostic scope and measured query correction. Independent review pending.

Starting commit e6082c609eae296fa5f3071d83845b9f704f767d. Working tree changes: v5_pipeline.py, benchmark_gui_poll.py and this evidence report. No new commit yet.

The GUI timer synchronously calls poll_schedule, worker polls and selection refresh. CapturePipeline.events previously loaded the entire SQLite event stream even for a single capture. poll_schedule repeatedly queried authorization and registration for each request. This caused repeated full-history deserialization on the GUI thread. The correction uses the existing aggregate SQLite query and groups the already-loaded schedule snapshot by capture. No scheduler timing or capture ownership policy is changed.

Five polls against an isolated SQLite backup and copied 1280x4000 projection with Qt offscreen and tracemalloc measured 9309 ms mean / 10566 ms maximum poll_schedule before, 218 ms mean / 255 ms maximum after. Maximum heartbeat delay fell from 11621 ms to 789 ms. Selection still took up to 555 ms, including synchronous verification and PNG decoding. Python traced peak was about 37 MB; native Qt memory is excluded. Instrumentation affects timings. Browser lock wait and real browser execution were not measured in this no-network GUI benchmark. SQLite read timings are in after.json. Separate write latency and native Windows event-loop measurements remain unmeasured.

Reproduce with python scripts/benchmark_gui_poll.py --workspace <workspace> --capture-id <id>. The benchmark reads a backup and copies the capture to a temporary workspace; it never starts browser workers. Run with PYTHONPATH=src.

Focused tests: python -m unittest unit.test_v5_submission unit.test_v5_observation unit.test_v5_temporal_horizons integration.test_v5_submission integration.test_v5_observation integration.test_runtime_execution with PYTHONPATH=src;tests and QT_QPA_PLATFORM=offscreen. 31 passed in 32.530s.

Live PID 19680 was left untouched. It runs the earlier loaded code and holds the workspace lock. No external capture was launched. This change does not fix the running process in memory. Gate 12.9.2.2 has not started.

## Measurement revisions and event ordering

Three sequential measurements used the same workload and benchmark:
1. Original code, 9309/10566 ms mean/max poll_schedule.
2. Scoped events(capture_id) only, 1786/4479 ms.
3. Scoped events plus grouped schedule snapshot, 218/255 ms.

before.json labels revision 2 as after_scoped_query_only; after.json is revision 3. These are distinct revisions, not competing measurements of one revision. All used isolated backups, offscreen Qt and tracemalloc.

The snapshot authorization check preserves the original policy: cancellation is checked first, then initial authorization or an authorization event. Registration must follow the latest authorization event, and target must match. The new test test_poll_respects_consent_order_and_cancelled_requests covers multiple requests, stale registration before consent, cancellation, re-registration and duplicate due prevention. It passed in 0.456s. Existing focused suite: 31 passed. The scheduler still reads the full event stream once per poll. GUI image decoding remains synchronous and merits further measurement.

## Review

Separate AI evidence review APPROVED the diagnostic scope and query correction. No independent command execution or native visual inspection was performed by the reviewer. See esteban-review.txt. The running worker remains on its original loaded code.
