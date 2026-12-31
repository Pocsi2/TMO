# PHASE_6_2_BASELINE_AUDIT.md

## Stage 0 — Repository discovery

Status `PASS` on the user-supplied Stage 0 Team Lead decision `APPROVED`, provided in response to the request for independent baseline review. Baseline author is the implementation agent. No separate reviewer identity or detailed findings were supplied.

Repository `read-and-follow-docs-tmo-harness`, branch `feature/phase-07-live-verification`, HEAD `518087b08844603329e4cca55aa95c7e83488`. Working tree initially clean. Remote `origin` is configured. No push performed. The only new baseline artifacts are documentation and the local test report.

## Repository inventory

| Responsibility | Actual implementation |
|---|---|
| Temporal coordinates and clocks | `domain/temporal.py`, `domain/clocks.py`; `PhysicalClock`, `SystemPhysicalClock`, `SystemMonotonicClock` |
| Scheduling | `application/scheduler.py` `TemporalScheduler.evaluate` returns WAIT/DUE/MISSED |
| Projection | `domain/projection.py` `ProjectionEngine`; `application/projection_service.py` `ProjectionService.commit_request` |
| Capture orchestration | `application/capture.py` `FactualCaptureWorkflow`, `CaptureWorker`, `PlaywrightCapture`, `CaptureRetryPolicy` |
| Browser and HTTP | Playwright Chromium launched inline in `PlaywrightCapture.capture`; context and page created inline. No separate HTTP client or browser context factory |
| Network guard | `infrastructure/egress_proxy.py` `PinnedEgressProxy`, `BrowserRequestGuard`; DNS resolution and pinned socket connection in proxy |
| Access policy | `infrastructure/access_resilience/__init__.py` classification, `RetryPolicy`, `CircuitBreaker`, header filtering and Retry-After; `admission.py` transactional origin reservations; `authorized.py` scoped session/API interfaces |
| Persistence | `infrastructure/sqlite_event_store.py` `SQLiteEventStore`, schema 6, append-only events, causal edges and artifact tables; `domain/events.py` envelopes |
| Media and hash | `infrastructure/media_store.py` `MediaStore.store` temporary write, flush/fsync, rename, SHA-256 readback |
| Reconciliation | `application/reconciliation.py` `ReconciliationService`; `domain/reconciliation.py` records; bounded file integrity recheck |
| Recovery | `SQLiteEventStore.incomplete_attempts`, persisted capture claims and access authorization events |
| Logging | No centralized logging configuration found under `src/tmo`; structured event payloads are the primary record |

## Actual execution path

| Stage / caller | Input and output | Evidence, errors and bounds |
|---|---|---|
| `ProjectionService.commit_request` → `ProjectionEngine.project` | Immutable request, explicit creation time → projection and atomic request/schedule/projection events | SQLite stores `CaptureRequested`, `CaptureScheduled`, `ProjectionGenerated`; no browser or network |
| `TemporalScheduler.evaluate` | Request and physical clock → decision | Frozen window; workflow also checks persisted coordinates directly |
| `FactualCaptureWorkflow.capture_when_due` → `HostAdmission.reserve` | Request ID, attempt ID → reservation or delay/denial | SQLite `BEGIN IMMEDIATE`; `AccessAttemptReserved`/`Released`; original window bounds wait |
| `_capture_when_due` | Persisted request/schedule → claim | `CaptureDue`, `CaptureStarted`; idempotency and window checks; `CaptureWindowMissed` after deadline |
| `CaptureWorker.capture` → `PlaywrightCapture.capture` | URL, IDs, window, start callback → observation | Bounded queue and single worker lock; browser launch errors mapped to `TransportFailure`; callback records start before actual launch |
| `PinnedEgressProxy` → Chromium navigation | Guarded URL, resolved public numeric address → tunnel/HTTP response | DNS via bounded `getaddrinfo`, pinned connect timeout; proxy maps several errors to 403, obscuring origin versus proxy failure. HTTPS TLS is handled by browser |
| `page.goto`, `wait_for_load_state` | URL, timeout (default 15s) → main response and load state | Non-OK responses create `AccessFailure` with filtered headers and redirect origins; exceptions classified from browser error strings. No resource listeners or structured readiness timeline |
| `page.screenshot` → `MediaStore.store` | PNG bytes → dimensions, path, size and SHA-256 | Screenshot timeout, 32 MiB cap; atomic write/readback. Storage and hashing are synchronous on browser event loop |
| `_capture_when_due` completion | Observation → `MediaCaptured`, `MediaStored`, `MediaVerified`, `CaptureCompleted` | Atomic SQLite batch, `AccessGranted` follows. Failure records `CaptureFailed`, `AccessFailureClassified`, potentially `AccessRecoveryRequired` |
| `capture_with_retries` | Failure and retry policy → retry or raise | Monotonic elapsed time, bounded jitter and Retry-After; `CaptureRetryScheduled` retains original window. Unknown failures and persistent denial stop |
| `ReconciliationService.reconcile` | Request ID → persisted record | Loads projection and completed observation, checks file hash and timing, appends `ProjectionReconciled` or `ReconciliationFailed`; no stage-level diagnostics |

## Coverage and gaps

Existing tests cover temporal boundaries, projections, SQLite transactions/reopen, access classification, concurrent admission, local Chromium, redirects, integrity, reconciliation and recovery. Fresh `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_2_BASELINE_TESTS.json` exited 0 with 77 passed, 0 failures/errors/skips on Windows 10, Python 3.14.11, SQLite 3.50.4. [Evidence](../phase-gates/PHASE_6_2_BASELINE_TESTS.json) records timestamps and commit. This suite includes mocked policy tests and local browser fixtures.

Phase 6.1 implementation and regression verified locally. Project Owner authorized advancement in `a426848`; independent Team Lead review remains unrecorded per [audit](../phase-gates/PHASE_06_1_AUDIT.md). Phase 7 remains blocked for authorized external capture. No external site was contacted for this baseline.

Missing coverage includes a shared diagnostic session ID and stage contract, bounded browser request/response/failure listeners, main versus subresource attribution, proxy DNS/TCP observations, browser TLS visibility limits, readiness timing, screenshot/storage failure stages, reconciliation correlation, fingerprints and evidence-based cause confidence. Existing failure strings cannot prove a specific 403 cause. Browser TLS internals are not directly exposed. `CaptureStarted` alone cannot prove browser launch. Current reports do not provide bounded forensic exports or retention policy.

## Proposed changes after approval

Add typed bounded forensic contracts, redaction, fingerprint and assessment logic under `infrastructure/access_forensics/`. Integrate at actual proxy, browser, media and reconciliation boundaries with the existing event store and stable capture/attempt correlation. Observe existing access policy decisions without overriding them. Buffer browser events with a hard cap and persist outside callbacks. Export sanitized JSON/Markdown and expose coverage gaps. Add local fixtures for failure stages, restart, redaction and performance measurements. Design retention so diagnostic cleanup never deletes factual history. Document architecture, ADR, stage gates and measured budgets in the authoritative Harness.

Expected edits include `application/capture.py`, `application/reconciliation.py`, `infrastructure/egress_proxy.py`, `infrastructure/media_store.py`, additive event contracts as needed, tests and phase records. Preserve existing projection/temporal domain rules, original media and historical gate reports. Avoid a second event store or external telemetry service. No implementation has begun.

## Gate decision

Stage 0 decision `APPROVED`, supplied by the user in the review conversation. Scope was the baseline, capture graph, evidence and proposed boundaries. Stage 1 design is authorized. Implementation requires its own stage gate.

## Stage 8 traceability

The inventory above describes the baseline. Subsequent implementation and verification are recorded in [the current gate](../phase-gates/PHASE_6_2_GATE.md). Stage 7 user approval was recorded before Stage 8 documentation integration. The baseline evidence remains unchanged.
