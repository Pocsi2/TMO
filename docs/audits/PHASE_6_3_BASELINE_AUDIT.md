# Phase 6.3 — Movement 0 baseline audit

Status PENDING_REVIEW. Scope is discovery only. No application code was changed.

## Repository baseline

Branch `feature/phase-07-live-verification`; HEAD `d1252fe56d9b19155c214235a196f7c7a1e304b1`. The working tree was clean at entry. Phase 6.2 is recorded PASS from user-supplied approval; its report notes that separate technical reviewer identity and findings were not supplied. Phase 6.1 HTTP remains PENDING_REVIEW in the register. Phase 7 is BLOCKED for external capture and retention permission. Preserve all historical gate records and Time.is failure evidence.

Read AGENTS.md, README, the authoritative Harness, development guide, gate register, Phase 6.1 audit, Phase 6.2 design and corrective gate, and Phase 7 gate. Inspected source, test inventory and existing integration paths.

## Existing architecture and capabilities

- `application/capture.py`: PlaywrightCapture uses isolated contexts, a pinned egress proxy, bounded navigation and PNG capture. It retains the navigation response long enough to classify errors, collects a redirect origin chain on failure and records selected forensic resource events. Browser version, viewport, dimensions, capture times, stored path and SHA-256 are in ObservationArtifact. It does not expose a general provider contract or a complete success-path response manifest.
- FactualCaptureWorkflow and CaptureWorker manage scheduled claims, bounded execution, access admission and explicit interrupted-attempt recovery. CaptureDue claims use persisted idempotency keys. Recovery after window expiry requires operator authorization and confirmation the worker stopped. A verified but unfinalized artifact requires separate review. Review concurrency and crash boundaries before extending this fence to other providers.
- `infrastructure/access_resilience` classifies HTTP and transport failures, parses Retry-After and controls retries. HostAdmission serializes origin reservations in SQLite. AuthorizedSession and AuthorizedAPI provide scoped recovery hooks. The API hook returns data to the caller and records recovery events; it does not normalize or persist an API observation. No standalone general HTTP observation client was identified.
- `infrastructure/access_forensics` records bounded sanitized diagnostic evidence, fingerprints and derived reports. The proxy records observable DNS/connect stages; browser TLS internals remain unavailable. Missing evidence must remain explicit.
- `infrastructure/sqlite_event_store.py` provides append-only event envelopes, causal predecessors and transactional projection, observation and reconciliation persistence. `domain/events.py` defines the envelope and write types. Existing causal predecessor checks protect append ordering. Replay/status rebuild is read-only with respect to factual history.
- `infrastructure/media_store.py` writes a temporary file, fsyncs, renames and reads back the SHA-256. Review no-overwrite behavior on non-Windows platforms and recovery of orphan temporary or promoted files before extending it.
- `application/reconciliation.py` checks persisted screenshot integrity and links projection and browser observation. `domain/observation.py` requires browser-specific PNG metadata. Structured, manual, HTTP and discovery evidence cannot be passed through this model unchanged.
- Search of source, tests and docs found no ObservationProvider, SourceCapabilityRegistry, SourceAdapterRegistry, SourcePlanner or ObservationOrchestrator implementation. Existing API recovery and browser capture are reuse points, not a complete multi-provider architecture. No RLT8 implementation was identified by name.

## Baseline regression

Fresh command `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_3_BASELINE_REGRESSION.json` exited 0. 105/105 passed, zero failures, errors or skips. Windows 10 build 19045, Python 3.14.11, SQLite 3.50.4. Start 2026-12-27 19:59:38 UTC, finish 20:01:00 UTC. [Machine evidence](../phase-gates/PHASE_6_3_BASELINE_REGRESSION.json). Local fixtures and injected failure conditions are included. No external network validation was performed.

## Missing components and risks

1. Define typed evidence and provider capabilities without changing historical browser records. Require explicit compatibility at reconciliation; a search result, HTTP body or API payload cannot satisfy a browser screenshot.
2. Add an exact-source registry with separate capability and scoped authorization, expiry, rate and retention rules. Default unknown or revoked permission to unavailable. Redirects and API endpoints require their own scope checks.
3. Reuse the current browser and access policies. Avoid duplicating the Playwright workflow or creating a second claim path. A 403 must not trigger automatic provider switching or bypass.
4. Extend durable claims and evidence staging carefully across crashes. A timeout after physical execution can leave an unknown outcome. Do not retry an uncertain claim automatically.
5. Manual imports need explicit operator authorization, timestamp, image validation, hash, duplicate checks and a controlled import boundary. API schemas, credentials and endpoint permissions require explicit configuration. No external provider credentials or permissions are established by this audit.
6. Existing browser media is PNG-specific. Add separately typed artifact metadata and migrations without rewriting existing records. Verify atomic promotion and restart integrity. Bound payload sizes and sanitize sensitive URLs, headers and manifests.
7. Resource measurements for new providers, browser process memory and long-running operations remain outstanding.

## Proposed module structure

- `domain/observation_types.py` and `domain/provider_contracts.py` for typed evidence, capabilities, provenance and selection decisions.
- `application/source_planning.py` and `application/observation_orchestrator.py` for deterministic selection and execution through the existing capture fence.
- `infrastructure/observation_providers/` for HTTP and browser adapters, scoped API, controlled manual import and discovery adapters. Reuse existing policy, forensic and storage components.
- Extend existing SQLite event writes and media storage only where required. Keep existing browser records and replay compatible.

Names are proposals subject to inspection during implementation. Do not register a provider as operational before its authorization and execution paths are tested.

## Test strategy and execution plan

1. Movement 1: contract and capability declarations; unit tests for incompatible evidence, authorization scope and missing provenance.
2. Movement 2: adapt browser and bounded HTTP first; local HTTP status, redirect, transport and actual Chromium fixtures. Implement API/manual or record an approved architectural deferral. Keep discovery separate.
3. Movements 3–6: registry, deterministic planner, typed evidence and persistence; exercise expired/revoked permissions, source-specific constraints and selection audit.
4. Movements 7–10: reuse durable claims, explicit uncertain recovery, staged artifacts and compatible reconciliation; test crash points, duplicate claims, hash tampering and 403 classification.
5. Movements 11–13: run the full controlled matrix, resource measurements and external authorization plan. No external capture without documented permission.
6. Movements 14–15: integrate the authoritative Harness, gate register, architecture and handoff, run fresh regression, commit and request independent Team Lead review. Phase 7 remains blocked until Phase 6.3 PASS and APPROVED plus external authorization.

## Review and checkpoint

Baseline source commit is the full HEAD above. The audit and regression evidence form the next documentation checkpoint. Team Lead decision for this movement is not recorded. Independent review must come from a reviewer distinct from the implementation author. No Phase 6.3 implementation or external test was executed.

## Movement 0 decision

User supplied `APPROVED` after the baseline audit at `52b42c07a16b44f1212ee66d298413109f6b4ab2`. This authorizes Movement 1. No separate reviewer findings were supplied.
