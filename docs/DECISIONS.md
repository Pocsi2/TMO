# TMO Architecture Decisions

## NEXT — Read-only temporal navigation and explicit carry-forward

The v5 navigator reconstructs available media versions from recorded events and verifies persisted PNGs before display. Seeking never triggers observation. Explicit carry-forward requests use the current authorized source and retain the constant-state assumption. Legacy requests without a strategy continue to resolve trusted target snapshots. See the [correction report](next/v5/temporal-navigation-correction/REPORT.md) and [verification record](next/v5/temporal-navigation-correction/VERIFICATION.md). Independent AI technical review approved the source scope at `8d8efaa`. Product Owner progression approval is pending.

Decisions below are Phase 1 proposals until the Phase 1 Team Lead gate records approval. Corrections are appended; approved decisions are not silently rewritten.

## D-000 — Repository and specification provenance (Phase 0)

- **Decision:** Preserve the existing `Pocsi2/TMO` initial commit and use it as the control repository. Copy the supplied `TMO_HARNESS.txt` and `TMO_Devguide.txt` byte-for-byte into the specified `docs/*.md` paths.
- **Evidence:** Initial commit `7c3e940e2dec997b19fe9ae0597aba180b5848bc`; copied file hashes matched their source attachments.
- **Privacy:** Repository changed to private after user confirmation; GitHub warned Advanced Security would be disabled. User confirmed proceeding.
- **Status:** Accepted in Phase 0.

## D-001 — Projection contains request knowledge, never future page content

- **Decision:** A projection is a deterministic structured artifact describing URL, immutable target/window, anchor, rule/render versions, known evidence references, and causal dependencies. It does not contain a screenshot, cached page, placeholder media, or invented future text.
- **Reason:** The system cannot know future website content; browser execution belongs only to factual observation.
- **Consequence:** Projection engine has no browser/network dependency. “Visual comparison” of projection page pixels to future screenshot is unsupported in the MVP.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-002 — Reconciliation is evidence and metadata comparison

- **Decision:** Reconciliation links the immutable projection and observation, then evaluates target/window deviation, capture outcome, URL redirect, and verified artifact hash. It explains findings and never overwrites either source artifact.
- **Reason:** There are no projected page pixels or inferred future page facts to compare visually.
- **Consequence:** `RECONCILED_WITH_DIFFERENCES` reports concrete metadata differences, not guessed content differences. Future evidence-based comparisons require explicit provenance and a versioned rule.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-003 — Clock dependency split

- **Decision:** Production wiring supplies `PhysicalClock` for actual UTC scheduling/timestamps and `MonotonicClock` for durations/timeouts. Only automated tests may construct `TestClock`.
- **Consequence:** Pure domain/projection logic takes explicit timestamps and does not acquire hidden wall-clock dependencies. Product UI/configuration cannot select a virtual clock.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-004 — SQLite event journal with rebuildable read models

- **Decision:** SQLite is the single-process append-oriented source of truth. Projections, observation attempts, verified media metadata, and reconciliation records are linked to versioned events; UI read models can be rebuilt from the journal.
- **Consequence:** Event writes use transactions and idempotency keys; causal edges are separate from chronological timestamps; replay is read-only.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-005 — User data and artifacts are outside the install directory

- **Decision:** Store database, media, and logs below a per-user writable application-data directory, configurable by the user. Media is written atomically and verified by SHA-256 after storage.
- **Consequence:** PyInstaller output can be installed in a protected location and recover user data independently.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-006 — One bounded browser worker

- **Decision:** Default to one worker, one isolated context per attempt, bounded queue and timeout, and guaranteed cleanup.
- **Reason:** Required low-resource target and factual observation isolation.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-007 — Product horizon and live integration timing differ by entry point

- **Decision:** Normal product requests are limited to +1 through +7 days. The explicit live Time.is integration test uses one physical `T0` for +150s/+210s targets through a test-only invocation path; it still uses real UTC and real browser captures, not `TestClock` or a simulated product state.
- **Consequence:** The integration test validates actual observation in short windows; long-horizon logic tests and elapsed-time certification remain separate.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-008 — Python 3.14 remains the candidate host runtime

- **Decision:** Use the discovered Python 3.14.11 Windows installation as the candidate runtime and pin exact package versions after dependency installation/CI evidence. Current PySide6 release notes describe Python 3.14 support and PyInstaller 6.15 changelog lists Python 3.14 support.
- **Consequence:** The architecture does not yet claim a successful wheel installation, Qt startup, browser bundle, or Windows executable. Those are validated in later gates.
- **Evidence:** [PySide6 6.10 release notes](https://doc.qt.io/qtforpython-6.10/release_notes/pyside6_release_notes.html); [PyInstaller 6.15 changelog](https://pyinstaller.org/en/v6.15.0/CHANGES.html).
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-009 — Browser network boundary rejects local destinations

- **Decision:** Playwright uses an application-owned local egress proxy with direct browser egress disabled. The proxy resolves each hostname once per connection, normalizes IPv4-mapped IPv6, rejects unsafe or mixed public/private results, and connects to a validated numeric IP from that resolution. It applies policy to each redirect and subresource and permits only HTTP(S) ports 80/443. TLS SNI remains the original hostname while the socket destination is pinned.
- **Reason:** User-provided URLs must not turn the desktop app into an unrestricted local-network fetcher.
- **Consequence:** Some URLs can be refused and reported as unavailable; no capture may bypass the guard silently. The protection is a design requirement only until the proxy and its DNS-rebinding, mapped-address, redirect, and subresource tests are implemented and pass. Browser interception alone is not claimed to close DNS TOCTOU.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-010 — Request, schedule, and immediate projection commit atomically

- **Decision:** Compute the pure projection before persistence, then append request, schedule, projection event, artifact, and causal edges in one SQLite transaction. Report request acceptance only after commit acknowledgement.
- **Consequence:** A committed request always has its mandatory projection. Client retries reuse an idempotency key; rollback leaves no partially accepted request.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-011 — Replay uses a recording-time knowledge cutoff

- **Decision:** `ReplayService.seek` requires a `recorded_at_utc` cutoff and folds eligible events by durable append sequence. Occurrence time is a separate timeline coordinate; late-recorded recovery facts do not appear in earlier knowledge snapshots.
- **Consequence:** Historical system knowledge is reproducible, while factual event occurrence remains visible in the timeline. Causal predecessors must be present before dependents are applied.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-012 — Retry stays inside the original capture window

- **Decision:** Retries create linked attempt IDs only while the immutable original window remains open. Once it closes, the request becomes missed/unavailable; a desired later capture requires a new linked request and new window.
- **Consequence:** No late observation can be labeled on-time for an earlier request.
- **Status:** Accepted in Phase 1; human Team Lead approved on 2026-12-27 at 04:18 UTC.

## D-013 — Temporal core keeps physical and elapsed time separate

- **Decision:** Production factual timestamps and scheduler checks use `SystemPhysicalClock` returning aware UTC. Elapsed duration uses `SystemMonotonicClock` backed by `time.monotonic_ns()`. A deterministic `TestClock` implementation exists only in automated tests.
- **Consequence:** UTC target/window comparisons are deterministic domain rules; elapsed measurements cannot be mistaken for persisted dates. Normal product requests enforce an inclusive +1 to +7 day horizon.
- **Status:** Accepted in Phase 2; human Team Lead approved on 2026-12-27 at 04:29 UTC.

## D-014 — Capture windows have inclusive frozen boundaries

- **Decision:** The window is `[target - 10 seconds, target + 30 seconds]`. The scheduler returns WAIT before the start, DUE at either boundary and while inside, and MISSED only after the end.
- **Consequence:** The decision uses the current physical UTC instant and never backdates a missed request. Durable event recording and restart-safe deduplication belong to Phase 3.
- **Status:** Accepted in Phase 2; human Team Lead approved on 2026-12-27 at 04:29 UTC.

## D-015 — Event batches are atomic and append ordered

- **Decision:** `SQLiteEventStore.append_many` commits every event, causal edge, and optional verified media metadata in one `BEGIN IMMEDIATE` transaction. Each stored event receives a durable append sequence and physical UTC recording timestamp. Migrations are additive and reject an unsupported future schema.
- **Consequence:** A failed request/schedule/projection batch leaves no partial accepted request. Replay can use recorded-time cutoffs and durable sequence without confusing occurrence chronology.
- **Status:** Accepted in Phase 3; human Team Lead approved on 2026-12-27 at 04:49 UTC.

## D-016 — Idempotency compares the full persisted operation

- **Decision:** A repeated `(aggregate_id, idempotency_key)` returns the prior event only if type, version, occurrence time, canonical payload, causation, correlation, causal predecessors, and optional media metadata match. Reuse with changed content is an explicit conflict.
- **Consequence:** Retried writes do not create duplicate or contradictory event/media records; event ID duplication without a matching idempotent retry is rejected.
- **Status:** Accepted in Phase 3; human Team Lead approved on 2026-12-27 at 04:49 UTC.

## D-017 — Projection is structured request knowledge with a stable digest

- **Decision:** `ProjectionEngine` takes an immutable request, explicit creation time, known evidence references, causal dependencies, and versioned algorithm/renderer identifiers. It returns a `PROJECTED`, explicitly unobserved data artifact. Its SHA-256 digest covers normalized logical content and excludes generated artifact ID and creation time.
- **Consequence:** Equivalent request inputs, evidence, dependencies, and rule versions produce the same logical digest. The projection contains no screenshot, page text, or speculative website content. `ProjectionService` commits request, schedule, projection event, and artifact in one transaction.
- **Status:** Implemented in Phase 4; independent and human Team Lead review pending.

## D-018 — Reconciliation retries share a durable result

- **Decision:** Derive the reconciliation idempotency key from the preceding result ID and canonical result content. On a conflicting concurrent write, return the matching persisted result.
- **Consequence:** Concurrent identical calls share one record; subsequent changed results can create new records.
- **Status:** Phase 6.1 implementation verified locally, pending supervisor review.

## D-019 — Live integration uses short-horizon coordinates

- **Decision:** The explicit Time.is runner uses separate integration coordinates for +150 and +210 seconds. Projection artifacts accept positive horizons up to seven days. Product request admission retains its one-to-seven-day constraint.
- **Consequence:** The live test can use its specified targets without weakening product request validation.
- **Status:** Implemented; live capture remains unsuccessful due to HTTP 403.

## HTTP resilience corrective scope

The updated development guide defines Phase 6.1 as HTTP access resilience. The earlier approved reconciliation correction remains recorded in PHASE_06_1_CORRECTIVE_GATE.md. The HTTP scope requires its own supervisor decision.

Implementation classifies HTTP and recognizable transport failures, filters diagnostic URLs to origins, persists access denial and manual authorization references, and blocks further attempts for the affected request until authorization. Transient HTTP retries use bounded backoff and numeric Retry-After. The policy does not bypass access controls.

## Phase 6.1 HTTP boundary
Keep access classification and retry policy in infrastructure. Persist access decisions alongside capture events. A 403 has unknown cause without additional evidence. No access-control bypass is permitted. Gate approval remains pending.

## Phase 7 replacement reference
See [ADR](decisions/ADR_PHASE_07_TIME_REFERENCE.md). Time.is is retired and historical failures remain intact.

## Phase 7 offline planning

[Time reference decision](decisions/ADR_PHASE_07_TIME_REFERENCE.md) retains the Timeanddate permission gate. Integration-only short-horizon planning is isolated from production validation. Live observation remains NOT_RUN.

## Phase 6.3 contract

See [provider decision](decisions/ADR_PHASE_6_3_MULTI_PROVIDER_OBSERVATION.md). Evidence types match exactly and authorization is evaluated separately from capability.

## Source authorization

Source capability and authorization are separate. Browser access requires origin-wide permission. API endpoint aliases require explicit grants. Unknown or revoked permissions fail closed. See [Phase 6.3 ADR](decisions/ADR_PHASE_6_3_MULTI_PROVIDER_OBSERVATION.md).

## Phase 12.11.2 — Semantic evolution diagnostic

The diagnostic observes evaluated causal scene plans and records semantic changes separately from normalized pixel differences. New manifests carry a versioned result. Historical manifests remain unchanged. Non-causal plans are explicitly not evaluated by this diagnostic. See [implementation](audits/phase1211_2/IMPLEMENTATION.md) and [gate results](audits/phase1211_2/GATE_RESULTS.md).
