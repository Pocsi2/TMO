# TMO Architecture

**Status:** Phase 1 design candidate; awaiting independent review.
**Target:** Windows 10/11 desktop, approximately 4 GB RAM.
**Implementation language:** Python 3.14 on the discovered Windows host; compatibility is supported by current PySide6 and PyInstaller documentation, but actual pinned-wheel installation/build validation remains outstanding. [PySide6 release notes](https://doc.qt.io/qtforpython-6.10/release_notes/pyside6_release_notes.html), [PyInstaller manual](https://pyinstaller.org/en/stable/), [PyInstaller changelog](https://pyinstaller.org/en/v6.15.0/CHANGES.html).

## 1. Architectural rules

TMO is a local-first desktop application with four strictly separate concerns:

1. **Projection:** a pure, immediate, deterministic representation of a scheduled request and known inputs. It contains no screenshot or claim about future page contents.
2. **Observation:** a later factual browser capture. It records the actual local capture time, original and final URL, browser details, stored screenshot, and verified SHA-256.
3. **Reconciliation:** a new immutable record associating a projection with an observation and explaining temporal, URL, and integrity findings. It never edits either artifact.
4. **Replay:** read-only reconstruction from persisted event history. It cannot schedule work, launch a browser, or append factual events.

Event history is append-only. Projections, observations, and reconciliation results are immutable domain artifacts; queryable views are rebuildable read models. UTC is used for persistence and comparison. Local time is a presentation/input concern.

## 2. Runtime shape and boundaries

```mermaid
flowchart LR
  UI[PySide6 presentation] -->|commands and queries| App[Application services]
  App --> Domain[Domain: temporal, capture, projection, reconciliation, causal graph]
  App --> Store[SQLite event store and read models]
  App --> Scheduler[Bounded scheduler: one worker]
  Scheduler --> Obs[Observation service]
  Obs --> Edge[Playwright edge adapter]
  Edge --> Web[External web page]
  Obs --> Media[Disk media store and SHA-256]
  Domain --> Store
  Store --> UI
```

| Boundary | Owns | Must not do |
|---|---|---|
| `domain` | Immutable value types, transition validation, deterministic projection, reconciliation rules, causal graph validation | I/O, Qt, Playwright, current wall-clock access hidden in logic |
| `application` | Use cases, transaction boundaries, scheduler orchestration, recovery, replay queries | Directly render future page content or bypass event recording |
| `infrastructure` | SQLite, migrations, filesystem media, clocks, Playwright adapter, resource measurements | Change domain meaning or report an unverified capture as successful |
| `presentation` | Request forms, projection/observation distinction, timeline, viewers, monitor | Capture pages on the UI thread or mutate event history |

Keep the proposed repository layout in the supplied harness. Implementations may refine filenames while retaining these boundaries.

## 3. Domain model

### `CaptureRequest`

Immutable after commit: `request_id`, validated `original_url`, `target_utc`, `window_start_utc`, `window_end_utc`, `accepted_at_utc`, input timezone/offset for display, `correlation_id`, and request-policy version. The target and derived window are frozen at request commit. Changing a schedule creates a new request linked to the prior request; it does not mutate an existing target.

### `ProjectionArtifact`

Immutable structured data: artifact/request IDs, original URL, frozen target and window, projection creation UTC, temporal anchor, evidence references (empty unless supplied), causal predecessor IDs, projection algorithm version, renderer/schema version, and deterministic logical digest. The logical projection is a data object rendered by a local UI component. It is explicitly `PROJECTED` and `unobserved`. No browser, network request, screenshot placeholder, or speculative page text is involved.

### `ObservationArtifact`

Immutable capture facts: artifact/request IDs, capture attempt ID, original/final URL, capture timestamp UTC, capture start/finish UTC, screenshot path, format/dimensions, SHA-256, verification result, Playwright/browser version, viewport, and outcome. A failed attempt is an event and attempt record; it is never an observation artifact marked successful.

### `ReconciliationRecord`

Immutable link to one stored projection and, when available, one observation (or an explicit pending/unavailability result). Records target and actual capture timestamps, signed deviation, frozen-window result, original/final URL relation, integrity status, rule version, outcome, projection provenance, and explanatory findings. It does not contain a score predicting page similarity.

Product media states are `PROJECTED`, `OBSERVED`, `REPLAYED` (displayed historical reconstruction only), and `UNAVAILABLE`; these are not interchangeable. `REPLAYED` is not persisted as a factual media observation or used as a capture state.

## 4. Temporal architecture

- `PhysicalClock.now_utc()` is the only production source of real timestamps and scheduling decisions.
- `MonotonicClock` measures elapsed duration and bounded waits only. Its values are not persisted as UTC.
- `TestClock` is only constructed in automated tests and cannot be selected from GUI/configuration or packaged production composition.
- At commit, read a physical UTC acceptance anchor once. Normalize the requested timezone-aware target into UTC, freeze the target and capture window, and persist the anchor. Reject naive/ambiguous local input unless the user resolves the timezone/DST fold.
- Default capture window: `[target - 10 s, target + 30 s]`. A target past the window emits `CaptureWindowMissed`; it is not backdated. Retries are new attempts with new provenance and do not rewrite the target.
- GUI scheduling policy supports targets +1 through +7 days. The planned authorized live time-reference integration test uses one physical `T0` and direct test-only real-clock targets `T0+150s` and `T0+210s`; it does not use `TestClock` or expose a product simulated mode.
- Persist separate `accepted_at_utc`, `target_utc`, `scheduled_at_utc`, `attempt_started_at_utc`, `capture_at_utc`, `attempt_finished_at_utc`, and event-recorded UTC. `capture_at_utc` is sampled immediately after Playwright returns screenshot bytes. Website-displayed time, if available, is a separate untrusted page observation, never a replacement for local physical time.

```mermaid
sequenceDiagram
  participant UI
  participant Request as Request service
  participant Clock as PhysicalClock
  participant Projection as Pure projection engine
  participant DB as SQLite Event Store
  participant Scheduler
  participant Browser as Playwright worker
  UI->>Request: commit_capture(URL, target)
  Request->>Clock: now_utc() once for anchor
  Request->>Projection: project(frozen request, rules version)
  Projection-->>Request: deterministic projection artifact
  Request->>DB: one transaction: request, schedule, projection event and artifact
  DB-->>Request: commit acknowledged
  Request-->>UI: PROJECTED immediately
  Scheduler->>DB: due request inside physical window
  Scheduler->>Browser: capture attempt
  Browser->>DB: capture, stored, verified, completion events
  DB->>DB: append reconciliation result
```

## 5. Application services

- `CaptureRequestService.commit_capture(url, target)` validates input, obtains the one physical anchor, freezes request coordinates, and computes the pure projection before opening a SQLite transaction. One transaction appends `CaptureRequested`, `CaptureScheduled`, `ProjectionGenerated`, and the projection artifact. The service returns `PROJECTED` only after commit acknowledgement. A failed transaction leaves no committed request; retry uses the same request/idempotency key and deterministic projection. A crash after commit is recovered by rebuilding read models from the complete event/artifact transaction; there is no committed request missing its mandatory projection.
- `ProjectionService.project(request, rule_version)` is deterministic and side-effect-free. It accepts explicit inputs and no clock, database, or browser dependency.
- `Scheduler` recovers pending request projections from read models, uses physical UTC to decide due windows, and submits to a bounded queue with one worker by default. It records due, missed, retry, and failure transitions.
- `ObservationService` owns one attempt lifecycle, calls `PlaywrightEdge`, commits media atomically, verifies SHA-256 from disk, and records every outcome. Browser contexts are isolated per capture and closed in `finally` cleanup.
- `ReconciliationService` validates artifact references, integrity, timestamps, and URL metadata, then appends a versioned result.
- `ReplayService.seek(recorded_at_cutoff)` reconstructs what the application had durably recorded by that knowledge-time cutoff. It folds eligible events in append sequence, never by occurrence timestamp. Late recovery events with an earlier `occurred_at_utc` do not appear in an earlier knowledge-time replay. Timeline presentation may order already-known events by occurrence time with stable ID tie-break and shows both occurrence and recording time. Causal predecessors must exist in the same recorded-at snapshot before a dependent event is applied; occurrence time never creates or breaks causal edges. The API requires an explicit cutoff and read-only store access.
- `SystemMonitorQuery` reads bounded aggregates for queue, browser worker, database health, media usage, memory, and recovery state.

## 6. Event Store, CQRS, and causal DAG

SQLite is the single-process source of truth. Use one writer transaction at a time and short read transactions. WAL mode and busy timeout are configured and measured; migrations are versioned, additive where practical, and backed up before destructive schema work. No external database service is required.

Event envelope fields: `event_id` (UUID), `event_type`, `aggregate_id`/request ID, schema version, `occurred_at_utc`, `recorded_at_utc`, durable `append_sequence`, JSON payload, `causation_id`, `correlation_id`, idempotency key when applicable. Event IDs and `(aggregate_id, idempotency_key)` have uniqueness constraints. `SQLiteEventStore.append_many` writes a request, schedule, projection event, causal edges, and related metadata in one `BEGIN IMMEDIATE` transaction; one failure rolls back the entire batch. Idempotency replays return the prior record only when semantic content, causal edges, and optional media metadata match.

The event journal includes at least `CaptureRequested`, `CaptureScheduled`, `ProjectionGenerated`, `CaptureDue`, `CaptureStarted`, `MediaCaptured`, `MediaStored`, `MediaVerified`, `CaptureCompleted`, `ProjectionReconciled`, `CaptureWindowMissed`, `CaptureFailed`, `CaptureRetryScheduled`, `CaptureRecoveryStarted`, `CaptureRecoveryCompleted`, and `ReconciliationFailed`.

The causal DAG is an explicit edge table over event/operation IDs. Inserting an edge checks that the predecessor exists and adding it cannot create a path back to itself. Causal edges are distinct from chronological ordering; event timestamps alone never infer causation. Replay snapshots are selected by `recorded_at_utc` and folded in durable append sequence; a late event is only visible at cutoffs at or after its recording time. Its original `occurred_at_utc` remains available for factual timeline display. Topological order is used only for causal processing, while timeline views sort eligible events by occurrence time plus stable ID.

Rebuildable read models: request status, pending schedule, projection catalog, observation/media catalog, reconciliation list, and system metrics. Rebuild commands are idempotent. Replay and read-model rebuild never invoke a side-effect adapter.

## 7. Persistence and media layout

Database tables: schema migrations; event envelope; causal edges; projection artifacts; observation attempts/artifacts; reconciliation records; media metadata; and rebuildable read-model tables. Migrations through schema 6 implement reconciliation records and causal artifact links. `ProjectionService.commit_request` builds a structured projection locally and atomically appends request, schedule, and projection events plus the immutable projection artifact before returning. `ReconciliationService` compares persisted projection and observation metadata, verifies stored media bytes, and appends a new immutable result without editing either source artifact.

Default data root is a per-user application-data directory (for example `%LOCALAPPDATA%/TMO/`), with `tmo.sqlite3`, `media/`, and `logs/` beneath it. It is configurable; nothing writes beside the installed executable. Data paths, retention, and backup/restore instructions are documented. Logs exclude credentials and page form contents.

## 8. Reconciliation and evidence comparison

The projection has no page pixels, therefore page-image similarity is not a meaningful comparison. Reconciliation compares the frozen request to factual metadata: target/window versus local capture time, original versus final URL/redirect, capture outcome, projection provenance, and on-disk SHA-256 verification. Visual comparison of unknown future content is intentionally unsupported. If future known user-supplied evidence supports a comparison, it must be referenced and versioned rather than generated as fact.

Outcome rules:

- `RECONCILED`: verified observation, valid association, within configured window, no URL redirect or other metadata deviation.
- `RECONCILED_WITH_DIFFERENCES`: verified observation exists but timing or URL metadata differs; findings enumerate each difference.
- `PENDING_OBSERVATION`: no completed attempt and request remains eligible.
- `OBSERVATION_UNAVAILABLE`: attempts ended without a valid artifact.
- `INTEGRITY_FAILURE`: persisted screenshot hash cannot be verified.
- `RECONCILIATION_FAILED`: association/processing failed; original projection and attempt remain available for recovery.

An observation outside the capture window is never called on-time. An attempt started within the window may finish afterward; retain that factual observation and classify it as a timing difference. A redirect is metadata, not proof that the expected page content existed.

## 9. Network and browser safety

Accept only `http`/`https` URLs with no embedded credentials and ports 80/443. Chromium must use an application-owned local egress proxy; direct browser egress, QUIC, and WebRTC are disabled in the managed context. The proxy resolves each hostname once for each outbound connection, normalizes IPv4-mapped IPv6 addresses, rejects the entire resolution if any result is loopback, private, link-local, multicast, unspecified, or reserved, and connects the socket to one of the validated numeric addresses from that same resolution. HTTPS CONNECT preserves the original hostname for TLS SNI and certificate validation while the proxy pins the socket destination to the validated IP, closing the DNS check/connect gap. IP literal destinations receive the same classification. The proxy enforces this on every navigation, redirect, and subresource request; unsupported schemes and ports fail closed. Browser request interception additionally blocks `file:`, local browser resources, and credential-bearing URLs. Tests must exercise rebinding between separate connections, mixed public/private DNS answers, IPv4-mapped IPv6, redirect chains, and subresource attempts. The restriction and test evidence must not be described as effective until this proxy is implemented and verified. No user session/cookie import or authenticated capture is included in MVP. A blocked request is an honest failed attempt.

## 10. GUI and release boundary

PySide6 uses a responsive Qt main thread for presentation and a worker/signal boundary for scheduling and capture. Views: Capture Request, Projection Viewer, Timeline, Observation Viewer, Reconciliation Viewer, and System Monitor. Projection cards display “Projected — not observed”; observation views display capture time, URL, and integrity. UI shows failures and restart recovery rather than hiding them.

PyInstaller build is Windows-only on a Windows host. Store mutable data in the user data directory, bundle the app and Python dependencies, document the Playwright browser installation/packaging strategy, and validate the `.exe` independently of the development interpreter. Browser runtime and licensing details are Phase 10 verification items.

## 11. Test and verification strategy

See [Test Strategy](TEST_STRATEGY.md). Unit tests use `TestClock` only in test modules. Tests verify deterministic projections without browser construction, immutable targets, event/DAG validation, idempotency, SQLite recovery, artifact integrity, replay read-only behavior, and reconciliation rules. Integration tests use temporary SQLite/media roots. The proposed World Clock integration is `TIMEANDDATE_RECONCILIATION_E2E` and uses one actual `PhysicalClock` anchor. +1 to +7 day logic can be accelerated with `TestClock`; elapsed seven-day operational certification remains distinct.

Phase 1 is verified by traceability and independent review, not by claiming application tests that cannot exist before implementation. No product source was present during this phase.

## 12. Resource requirements and limitations

One browser worker, bounded queue, isolated/closed contexts, lazy screenshot reads, disk-backed artifacts, bounded timeline pagination, and single SQLite writer are architectural requirements. Actual RAM and startup/storage measurements are not yet available; no 4 GB compliance claim is made before executable measurement. Current host has Python 3.14.11 and Playwright 1.58.0; PySide6, pytest, and PyInstaller are not installed at Phase 0.

## HTTP access resilience
The infrastructure access_resilience package classifies failures and defines bounded retry policies. The capture workflow records access events independently of projection and temporal models. Recovery requires a documented operator reference and preserves the original window. See HTTP_ACCESS_RESILIENCE.md for current limitations.

## Phase 7 time reference
The proposed World Clock reference is configured separately from production scheduling. Live capture is disabled pending permission. See decisions/ADR_PHASE_07_TIME_REFERENCE.md.

## Phase 6.2 access forensics

Capture and reconciliation use the existing SQLite event store for bounded diagnostic sessions. Browser callbacks and the pinned proxy record structured evidence. Failure fingerprints and assessments distinguish observed facts from unknown causes. The reporter publishes sanitized, derived revisions under the database directory. Event history and factual media remain authoritative. See [the design](PHASE_6_2_ACCESS_FORENSICS.md) and [ADR](decisions/ADR_PHASE_6_2_ACCESS_FORENSICS.md).

Phase 7 requires Phase 6.2 approval and separately documented permission for external access and retention. Time.is failure evidence remains historical.

## Phase 7 planning boundary

The integration-only ReferenceRequest freezes the shared physical anchor and the 150/210-second targets. ProjectionService persists the plan through the existing event store. Production CaptureRequest retains the one-to-seven-day validation. The planning command has no browser or network execution.

## Phase 6.3 provider contract

`domain/provider_contracts.py` defines immutable capability declarations, exact observation types, separate authorization checks, requests and evidence references. The protocol exposes inspection, observation, artifact staging and retrieval, provenance and health. Runtime adapters, authorization registry and orchestration use this contract.

## Source planning

`application/source_planning.py` consumes capability and authorization declarations from `domain/source_policy.py`. Versioned policy files can be saved and loaded explicitly. The planner never performs observation. Returned rate and retention constraints require enforcement by the execution and storage layers in subsequent movements.

## Observation orchestration

`application/observation_orchestrator.py` connects source planning to provider execution. Decisions and claims are append-only SQLite events linked to the projection. Source rate admission uses the existing transactional admission mechanism. The original target remains unchanged. Execution uncertainty requires explicit recovery.

## Typed evidence validation

`domain/evidence_types.py` defines exact compatibility. `application/evidence_validation.py` checks type-specific provenance and stored bytes before the orchestrator records evidence. PNG validation is bounded and shared with manual import. Historical browser records remain unchanged.

## Normalized observation persistence

SQLite migration 7 adds provider_observation_results with a unique capture ID and projection foreign key. The event and metadata are committed together. Artifact bytes remain outside SQLite. Typed result reads do not perform fresh capture or integrity verification.

## Phase 6.3 capture and reconciliation boundary

SourceCapabilityRegistry separates technical capability from scoped authorization. SourcePlanner selects an exact evidence type and records rejection reasons. ObservationOrchestrator records selection and claims execution through CaptureFence. A denied or uncertain attempt cannot automatically switch providers or repeat physical capture.

ProviderArtifactStore stages bytes and publishes immutable hash-verified manifests linked to capture and observation identities. Recovery verifies stored media without launching a provider. ReconciliationService requires the artifact store for normalized evidence verification. SQLite migration 8 links reconciliation to provider results while preserving legacy browser records.

HTTP documents, browser screenshots, structured API results, manual screenshots and search discovery retain distinct types. Search discovery cannot satisfy factual observation. HistoryReader seek and replay read recorded events only. One browser worker is the default. Local benchmark results and external source restrictions are recorded in the [Phase 6.3 gate](phase-gates/PHASE_6_3_GATE.md).

Phase 7 requires the final Phase 6.3 PASS and independent approval plus documented permission for the exact timeanddate observation and retention scope. The active candidate remains https://www.timeanddate.com/worldclock/. Historical Time.is evidence remains unchanged.
