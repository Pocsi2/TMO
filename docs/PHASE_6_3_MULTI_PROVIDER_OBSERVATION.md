# Phase 6.3 — Multi-provider observation

## Scope

Movement 1 defines the provider contract in `src/tmo/domain/provider_contracts.py`. Each provider declares its supported evidence types, limitations, authentication needs, authorization requirements and provenance fields. Authorization results are independent of capabilities. A verified result requires an evidence reference.

The contract distinguishes HTTP documents, browser screenshots, structured API observations, manual screenshots and search discovery. Exact matching prevents implicit conversion. Screenshot references require a paired SHA-256 value. Later storage verification must validate actual bytes and provenance.

## Status

Movement 1 awaits independent review. No provider adapter, registry, orchestrator or new persistence workflow is active yet. See the [gate](phase-gates/PHASE_6_3_GATE.md) and [baseline](audits/PHASE_6_3_BASELINE_AUDIT.md).

## Movement 2

Adapters are implemented under `infrastructure/observation_providers`. HTTP and browser reuse existing access and forensic controls. Browser authorization must explicitly cover the entire origin and resources. The API and discovery adapters require configured services and schema parsers. Manual import requires an operator authorization callback and explicit submission. Stored artifacts use content-addressed references. Cross-provider selection and capture fencing remain pending.

## Movement 3

SourceCapabilityRegistry stores source-specific capabilities and scoped authorizations in an explicit versioned policy file. SourceAdapterRegistry holds local adapters. SourcePlanner returns a deterministic decision, authorization references, rejection reasons and rate/retention limits. Browser authorization is origin-wide; API endpoints require separate permission. Unknown, expired and revoked grants fail closed. A denial or uncertain execution requires recovery review. Decision persistence and runtime enforcement follow in later movements.
