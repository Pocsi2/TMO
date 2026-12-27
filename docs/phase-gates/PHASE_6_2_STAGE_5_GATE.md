# Phase 6.2 — Stage 5 controlled fixtures

Status `PASS`. Stage 5 user decision `APPROVED` received. Stage 4 user decision `APPROVED` recorded. Reviewer identity and independent findings have not been separately verified.

## Evidence

Fresh command `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_2_STAGE5_COMPLETE_REGRESSION.json` exited 0 with 94/94 passed, zero failures, errors or skips. Windows 10, Python 3.14.11, SQLite 3.50.4. [Execution record](PHASE_6_2_STAGE5_COMPLETE_REGRESSION.json) records UTC timestamps and base commit `92f7f4490f84228b238368c6c2bc6c81f3666bfb` with Stage 5 changes uncommitted. Earlier runs, including the initial discovery failure, remain recorded.

The suite uses loopback servers, local Chromium, temporary SQLite databases and temporary media. No external sites were contacted. Install the test extra with `python -m pip install -e ".[forensic-tests]"` to provide the pinned cryptography dependency for ephemeral TLS certificates. Playwright and its Chromium installation are also required by the existing browser suite.

## Scenario matrix

| No. | Scenario | Executed evidence |
|---|---|---|
| 1 | HTTP 200 | Local HTTP and Chromium workflow |
| 2 | Redirect | Local redirect and Chromium workflow |
| 3 | Redirect loop | Local HTTP and Chromium failure |
| 4 | 401 | Chromium and persisted classification |
| 5 | 403 | Chromium and persisted denial |
| 6 | 404 | Chromium and persisted classification |
| 7 | 408 | Chromium and persisted classification |
| 8 | 429 | Chromium and persisted Retry-After |
| 9–12 | 500, 502, 503, 504 | Chromium and persisted classifications |
| 13 | DNS failure | Injected resolver error in proxy path |
| 14 | TCP refusal | Closed loopback port and injected proxy refusal |
| 15 | Connection timeout | Injected proxy timeout and local response timeout |
| 16 | TLS certificate failure | Real local TLS handshake rejected by Python SSL client |
| 17 | Main document failure | Chromium 403 |
| 18 | Subresource failure | Chromium local resource 404 and existing blocked-resource test |
| 19 | JavaScript exception | Chromium page-error event |
| 20 | Browser initialization failure | Injected Playwright launch error |
| 21–22 | Navigation and rendering timeouts | Chromium against delayed local responses |
| 23 | Screenshot failure | Injected Playwright screenshot error |
| 24 | Storage failure | Injected media-store error in capture workflow |
| 25 | SHA-256 mismatch | Corrupted readback injected into actual media store |
| 26 | Reconciliation failure | Existing integration test for missing projection |
| 27 | Interrupted capture | Cancelled task and persisted failure diagnostic |
| 28 | Restart during capture | Child process exits during active attempt, reopened store prevents completion |
| 29 | Persistent 403 | Existing access workflow test reopens store and checks authorization |
| 30 | Credential redaction | Existing privacy tests and synthetic credentials |

New browser matrix assertions check persisted diagnostics, session and correlation identity, aware timestamps, original target and URL, failure without observation, HTTP classification and Retry-After. Other tests cover duration, redaction, evidence readback and restart. Existing regression tests cover projection, reconciliation, access recovery and temporal invariants.

## Limitations

DNS and connection-timeout faults are injected at the proxy boundary. A closed port can yield a timeout under Windows firewall policy. The TLS test exercises a real local SSL handshake, outside Chromium and the production HTTPS proxy tunnel. The local response timeout is distinct from a TCP connection timeout. Chromium launch and screenshot faults are injected. Restart detection preserves the incomplete attempt and can wait for the persisted host reservation to expire. Automatic recovery of an abandoned reservation is not established by this test.

The assertions are distributed across the matrix and existing regression tests. Every individual scenario does not yet exercise every assertion in section 8.2 of the master prompt. No CPU budget was measured in this stage. Media and databases remain in ignored or temporary locations. There are no committed screenshots or media hashes for this gate.

Stage 6 may proceed under the recorded user decision. Phase 7 remains gated.
