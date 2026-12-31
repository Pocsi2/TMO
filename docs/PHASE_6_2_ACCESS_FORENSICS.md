# Phase 6.2 — Access forensics architecture

## Stage 1 design

The forensic collector observes the existing capture and reconciliation paths. It never schedules work, changes access policy, rewrites artifacts or determines factual success. Projection and replay remain independent of the collector. Stage 1 design was approved by the user; Stage 2 implementation awaits review.

## Identity and contract

Use the existing request ID as `capture_id`, the existing attempt ID as `attempt_id`, and the existing event correlation ID as `correlation_id`. Allocate one `diagnostic_session_id` per attempt, persisted with its start event. Retries receive new attempt/session IDs linked to the prior attempt. Reconciliation links to the same session and existing projection, observation and reconciliation IDs where available.

Each diagnostic record contains schema version, event ID, the four identities, stage, UTC start and finish, monotonic duration in milliseconds when measured, outcome, error class, confidence, sanitized host, and evidence references. Missing timestamps and measurements remain null. Stages cover preparation, proxy DNS/connect, browser launch/context/navigation, resources, rendering, screenshot, storage, verification, access policy and reconciliation.

Outcomes are `SUCCESS`, `FAILURE`, `TIMEOUT`, `PARTIAL`, `NOT_OBSERVED`, `NOT_SUPPORTED` and `NOT_APPLICABLE`. Confidence is `CONFIRMED`, `INFERRED`, `OBSERVED`, `UNKNOWN` or `NOT_OBSERVED`. An HTTP 403 confirms the response status and leaves its underlying cause unknown. Independent DNS/TCP probes, if ever enabled, must be identified separately from the proxy/browser path. No extra probes are required by this design.

## Collection boundaries

Instrument existing proxy resolution and connection operations where observable. A proxy-generated 403 must carry distinct local provenance. Browser listeners attach before navigation and distinguish main documents from subresources, page errors and request failures. Browser launch and cleanup are measured directly. TLS details unavailable from Playwright remain `NOT_SUPPORTED` or `NOT_OBSERVED`.

Callbacks enqueue bounded, sanitized records only. Flush outside callbacks and avoid synchronous SQLite or hashing on the browser event loop. Record overflow as partial coverage. Wrap actual screenshot, media write/readback and reconciliation operations with stage timing. Preserve the original exception if diagnostics fail.

## Persistence and reporting

Use the existing append-only SQLite event store and causal references. Proposed events are `ForensicSessionStarted`, `DiagnosticEvidenceRecorded`, `AccessFailureFingerprintGenerated`, `RootCauseAssessmentRecorded` and `ForensicSessionCompleted`. Use stable idempotency keys for retries and preserve incomplete sessions across restart. A session report is a read model, with sanitized JSON and Markdown exports. Never embed screenshot bytes or response bodies in events.

Fingerprint canonical sanitized host, stage, status, error class and relevant policy state. Exclude timestamps, secrets and per-request IDs from the stable digest. Reports distinguish direct observations, inferred causes and unavailable evidence. Existing access policy controls retry eligibility and authorization.

## Privacy and retention

Allowlist bounded header values and strip URL credentials, query and fragment. Prefer origin-only URLs. Exclude cookies, authorization, session values, bodies, console text containing arbitrary data and credentials. Do not log raw exceptions. Bound each record and session buffer; record truncation explicitly. Diagnostic export requires an explicit local destination. Retention may prune derived exports under a configured policy, while immutable event history and factual artifacts retain their existing rules. Do not store private exports in Git.

## Verification

Use controlled local fixtures for the 30 scenarios in the master prompt, separating real transport failures from simulated classification tests. Measure enabled/disabled capture latency, memory, event count and SQLite writes before setting performance budgets. Run fresh regression and document omissions. No external captures or access-control bypasses are authorized in this phase.

## Stage 4 implementation

Collection and export apply a centralized allowlist. Origins omit credentials, paths, queries and fragments. Unknown fields and unrecognized values are discarded. Capture failures retain a bounded message. Exports require a dedicated operator-controlled local directory with appropriate OS permissions. JSON and Markdown are created without overwriting existing files. Explicit pruning recognizes derived export pairs only, with defaults of 30 days and 100 exports. Immutable events and factual media are outside this pruning interface. OS access control remains the operator's responsibility.

The export timeline is capped at 1024 entries and signals truncation. Stage 5 fixture coverage, Stage 6 reporting, Stage 7 performance and Stage 8 harness integration remain pending.

## Stage 5 fixtures

Run the local regression command in the Stage 5 gate report with the forensic-tests extra installed. The scenario matrix identifies actual browser tests, injected faults and local TLS coverage. The suite preserves incomplete captures after process exit. Review the documented limitations, including abandoned reservations and distributed assertions, before advancing.

## Stage 6 reporting

The reporter publishes immutable, sanitized JSON and Markdown revisions from persisted events. Reports reside under the database directory in diagnostics/reports. Reconciliation publishes a new revision. Publication failures emit warnings. Operators control directory permissions and retention. See the Stage 6 gate for limitations.

## Stage 7 performance and reliability

Run scripts/benchmark_phase_6_2.py with an explicit JSON report path for paired local Chromium measurements. Diagnostics default to enabled. The benchmark disables them for its baseline. See the Stage 7 gate for provisional budgets and measurement limitations. Diagnostic record failures preserve the capture exception. Identical reconciliation results do not publish additional forensic revisions.

## Stage 8 governance

The authoritative [Harness](TMO_HARNESS.md) includes Phase 6.2 in the phase sequence and records the Phase 7 dependency. Stage and final decisions are tracked in [the gate](phase-gates/PHASE_6_2_GATE.md).

## Interrupted capture recovery

`recover_interrupted_attempt` requires a documented authorization reference, stopped-worker confirmation and an expired capture window. It atomically records recovery, failure, interrupted forensic sessions and reservation release. It preserves the original target and cannot create a factual observation. Verified but unfinalized media requires separate review. See the [corrective matrix](phase-gates/PHASE_6_2_CORRECTIVE_MATRIX.md).
