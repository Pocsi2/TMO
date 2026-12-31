# ADR — Phase 6.2 access forensics

Status `APPROVED` for Stage 1 design, based on the user's `APPROVED` review response. Implementation review remains separate.

## Decision proposed

Instrument existing capture, proxy, storage and reconciliation boundaries with bounded structured diagnostic records. Persist through the existing event store, using the original request and attempt IDs plus a session ID. Export read-only reports. Keep access decisions in Phase 6.1 and temporal decisions in the existing domain.

## Rationale

The current event history captures lifecycle outcomes but cannot establish every browser or network stage. Browser callbacks and proxy observations provide specific evidence. Missing signals require explicit coverage labels. Structured events support restart and causal review without adding a second database or telemetry service.

## Consequences

Browser callbacks must remain bounded and nonblocking. Diagnostic persistence failures must leave capture failures identifiable. Retention of derived exports requires a separate policy from immutable factual history. Performance and redaction require measured local verification before approval.

Stage 0 approval was supplied by the user as `APPROVED` in the review conversation. Stage 1 requires its own Team Lead decision.

## Implementation and governance

Stages 0–7 have recorded user approval. The implementation adds bounded diagnostics, assessment, sanitized exports and reports to the existing event store. Stage 8 integrates the governance documents. Final Phase 6.2 approval remains separate. Phase 7 external execution requires documented permission and Phase 6.2 PASS.
