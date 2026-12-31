# Phase 6.2 — Corrective fixture evidence

The Stage 9 findings were approved for corrective work by the user. This record maps the master prompt's section 8.1 scenarios to section 8.2 assertions.

## Common workflow assertions

`FixtureTests.assert_capture_evidence` reopens SQLite and checks the original request and target, scheduled window, correlation and attempt IDs, diagnostic session identity, UTC timestamps, nonnegative recorded durations, sanitized evidence, expected stage and outcome, and error class when applicable. It checks causal predecessors, completion versus observation, and absence of unintended retries. HTTP classifications are compared with the access policy. The test methods below supply the scenario-specific expectations.

| No. | Scenario | Evidence and expected outcome |
|---|---|---|
| 1 | HTTP 200 | Browser HTTP matrix, navigation SUCCESS and observation |
| 2 | Redirect | Browser HTTP matrix, navigation SUCCESS and observation |
| 3 | Redirect loop | Browser HTTP matrix, navigation FAILURE and no observation |
| 4 | 401 | Browser HTTP matrix, access FAILURE, authentication required |
| 5 | 403 | Browser HTTP matrix, access FAILURE, recovery authorization required |
| 6 | 404 | Browser HTTP matrix, access FAILURE, unavailable |
| 7 | 408 | Browser HTTP matrix, access FAILURE, transient classification |
| 8 | 429 | Browser HTTP matrix, access FAILURE, Retry-After retained |
| 9 | 500 | Browser HTTP matrix, access FAILURE, server error |
| 10 | 502 | Browser HTTP matrix, access FAILURE, server error |
| 11 | 503 | Browser HTTP matrix, access FAILURE, server error |
| 12 | 504 | Browser HTTP matrix, access FAILURE, server error |
| 13 | DNS | Persisted workflow with injected resolver error, proxy DNS FAILURE |
| 14 | TCP refusal | Persisted workflow with injected connect refusal, proxy TCP FAILURE |
| 15 | Connection timeout | Persisted workflow with injected connect timeout, proxy TCP TIMEOUT |
| 16 | TLS | Local SSL handshake with untrusted certificate, TLS validation FAILURE |
| 17 | Main document failure | Local Chromium 403, access FAILURE |
| 18 | Subresource failure | Local Chromium resource 404 and blocked resource regression; successful main document remains observable |
| 19 | JavaScript exception | Local Chromium page error FAILURE, main document completes |
| 20 | Browser initialization | Injected launch FAILURE, no observation |
| 21 | Navigation timeout | Delayed local response, navigation TIMEOUT |
| 22 | Rendering timeout | Delayed local resource, rendering TIMEOUT |
| 23 | Screenshot failure | Injected screenshot FAILURE, no observation |
| 24 | Storage failure | Injected storage FAILURE, no observation |
| 25 | SHA-256 mismatch | Actual media store with corrupted readback, verification FAILURE |
| 26 | Reconciliation failure | Missing projection gives persisted RECONCILIATION_FAILED with original request unchanged; altered media gives INTEGRITY_FAILURE |
| 27 | Interrupted capture | Cancelled task, persisted cancellation and no observation |
| 28 | Process restart | Child exits during capture; explicit authorized recovery after window expiry preserves history and target, releases reservation, records interruption and is idempotent |
| 29 | Persistent 403 | Browser matrix verifies denial; access workflow regression verifies restart, no automatic retry and authorized recovery |
| 30 | Credential redaction | Browser matrix includes a synthetic secret query and checks diagnostics; privacy tests cover URL credentials and export redaction |

## Applicability

DNS, connect and storage fault adapters exercise the actual proxy or media boundaries inside the workflow. The TLS probe uses a real local Python SSL handshake, with its own diagnostic stage. Chromium TLS internals remain unsupported. The standalone transport tests have no capture identity or target, so workflow assertions are exercised by the corresponding persisted probes. The missing-projection case has no capture session or artifact, so stage duration and artifact verification are inapplicable. Recovery for an interrupted process requires a stopped-worker attestation and an expired capture window. A verified but unfinalized artifact requires separate review.

No external websites are used. The local transport test may observe a timeout on a closed port under Windows firewall policy.
