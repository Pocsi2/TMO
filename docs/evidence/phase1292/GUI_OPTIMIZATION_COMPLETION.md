# Phase 12.9.2.1 — Completion evidence

PHASE STATUS: PASS (scoped source optimization and regression)
IMPLEMENTATION REVIEW: APPROVED (separate AI review sessions)
PRODUCT OWNER AUTHORIZATION: GRANTED for this gate only

## Revisions and scope

Reference a0ade8084164e71c3bb0664991243fd2fbaec8a2. Original optimization
6a36d62 was historically committed alongside evidence. Its history was preserved.
Source-only follow-ups are 8f20c7cf5ee7222b57700f48491c068cb2f05729,
ba1550dc1026e0f7da711910b9e3e635f944f015 and
fc5fe960caff207f15da80d874be4e10850d617b, all in
src/tmo/application/v5_pipeline.py. Separate test commits include 0754dcc and
1cb53ad23c1fcaa174004fe25831796651f6d3fa in tests/unit/test_v5_submission.py.
The original optimization also added scripts/benchmark_gui_poll.py.

The scoped event query preserves append order. Shared history predicates preserve
cancellation precedence and consent-before-registration validation. The scheduler
snapshot is grouped by capture; workers recheck authorization and registration.
Concurrent equivalent due/registration conflicts are accepted only after
checking the committed causal record and job or target payload. Conflicting
records remain errors. No target or T/K policy changed.

## Tests

Full command: python -m unittest discover -s tests
Environment: Windows, Python 3.14, PYTHONPATH=src, QT_QPA_PLATFORM=offscreen.
369 tests passed in 469.116 seconds at source fc5fe96 and test revision 1cb53ad.
Focused command: python -m unittest unit.test_v5_submission unit.test_v5_observation unit.test_v5_temporal_horizons integration.test_v5_submission integration.test_v5_observation integration.test_runtime_execution
with PYTHONPATH=src;tests and QT_QPA_PLATFORM=offscreen. 36 passed in 37.646 seconds.
Tests cover consent ordering, cancellation, stale registration, duplicate due
and concurrent registration. Existing worker checks remain in place.

## Benchmark

Same benchmark script and same isolated input snapshot for baseline e6082c6
and source fc5fe96. Baseline imports came from a detached worktree, final
imports from the current checkout. Each invocation makes a fresh SQLite
backup and copies the capture. No browser capture is started. Input snapshot
was the earlier isolated tmo-gui-audit-2txi1o1p workspace, capture
72870b9e-a43e-485f-a337-4c30889efa9e. Snapshot is local and not distributed.
Measured five polls each with offscreen Qt and tracemalloc.
Baseline mean/max poll_schedule 8295.17/8771.33 ms; final 189.14/201.62 ms.
Maximum heartbeat delay 9903.48/748.4 ms. Raw results are in
benchmark-12921-baseline.json and benchmark-12921-final.json.
Reproduce with PYTHONPATH set to each revision's src and
python scripts/benchmark_gui_poll.py --workspace <isolated-workspace> --capture-id <id>.
Timings depend on hardware and instrumentation; this is not a native GUI
responsiveness certification. One full event scan remains per poll; PNG
decoding is synchronous. Native Qt memory is not included.

## Reviews

Rodrigo: APPROVED for the scoped temporal integration diff. Consent, target,
eligibility, ordering and lifecycle ownership are preserved. Esteban: APPROVED
for the source diff after the concurrency correction. Both reviews inspected
source and related store/worker code. These were separate AI review sessions,
not human certification or independent execution of the test suite.
Cross-process cancellation-versus-claim atomicity remains unverified; the
worker rechecks authorization before browser execution. A snapshot can become
stale after polling.

The live El Universal capture and PID 19680 were not modified or restarted.
The running process does not automatically load these source changes.
Stop at 12.9.2.1. Phase 12.9.2.2 has not been started.

