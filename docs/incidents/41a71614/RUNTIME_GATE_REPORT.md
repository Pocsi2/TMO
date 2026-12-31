# Runtime gate report

PASS for durable scheduling, real application restart recovery and the isolated real-browser execution path. Production observation remains SCHEDULED for 2026-12-29T20:56:00+00:00. No production request was created or rescheduled and no external URL was captured.

- Production DB: one matching authorized registration, unchanged after actual graceful restart, zero claims at inspection.
- Local execution: real production worker, authorization, scoped Playwright browser, loopback navigation, PNG persistence, SHA-256 and filesystem display verified.
- Full regression: 268/268 PASS, zero failures, errors or skips. Command python scripts/run_phase06_1_http_tests.py work/runtime-final-verified-regression.json. Clean source eb543d36d1bbd4abc8b1b9eaf740ff34c5dbdb2a, Windows 10 build 19045, Python 3.14.11, SQLite 3.50.4. Run 2026-12-28 21:14:06–21:17:12 UTC. Logs in work/runtime-final-verified-regression.log and JSON alongside.
- Esteban, separate AI technical reviewer, APPROVED eb543d3 after inspecting the DB evidence, source, local PNG and UI grab. Human sign-off was not supplied. The review noted the offscreen Qt font limitation.

Test-only commits 32ae129, 0f8a5b5, 784bdfb, fa6e11f and eb543d3 added and refined runtime evidence. No production submission semantics or architecture changed. Earlier evidence attempts were superseded by the final verified UI selection and a fresh full regression.

Keep TMO NEXT running with network access at the target. Inspect the production manifest and verified Observed.png after execution. External navigation, actual target-time capture and its final outcome remain unverified.
