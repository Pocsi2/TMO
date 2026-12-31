# Phase 7 — Live Time.is integration

## Latest execution

`FAIL` — [Fresh live evidence](PHASE_07_TIME_IS_LIVE_391a9744-4b9b-4fa2-ac6e-599c5bc595fc.json). T0 was 2026-12-27 08:22:27.150775 UTC. Targets were +150 and +210 seconds. Both projections persisted without a browser launch. The first browser navigation returned HTTP 403. The second request was stopped by the persisted host access restriction, without a second browser launch. The cause of the 403 is unknown.

No factual screenshots or hashes were produced. Reopening SQLite found two projections, zero observations and zero duplicate completed captures. Reconciliation remained unavailable or pending. Recovery verification failed because observations were absent. Phase 8 remains gated. Obtain authorized access before another attempt. Previous evidence is retained below.

**Status:** `FAIL` — external navigation returned HTTP 403 for both captures.

The explicit run of `python scripts/run_time_is_reconciliation_e2e.py` used a single physical UTC anchor at 2026-12-27 07:21:56.293037 UTC. Targets were 07:24:26.293037 and 07:25:26.293037 UTC. See [live evidence](PHASE_07_TIME_IS_LIVE_EVIDENCE.json) for request IDs, outcomes and recovery counts.

Both projections were persisted. No factual screenshots, capture timestamps, hashes or displayed page times were obtained. Reconciliation did not succeed. Reopening the database found two projections, zero observations and zero duplicate completed captures. The reported no-browser check inspects event history; it does not independently instrument browser launches.

The product request admission policy requires a one-to-seven-day horizon. The live integration specifies +150 and +210 seconds. The script constructs separate integration coordinates, and projection artifacts now accept positive horizons up to seven days. Product request validation retains the one-day minimum. The initial invocation failed at projection validation before navigation.

The local regression suite passed 66 tests after the projection change and focused test. See [local regression evidence](PHASE_07_LOCAL_REGRESSION.json), copied from the Phase 6 runner output. Independent review and Team Lead approval remain outstanding. Phase 8 is not authorized. Retry the explicit live test when the site permits the browser session, and retain failed evidence before replacing the report. Do not bypass site access restrictions.
