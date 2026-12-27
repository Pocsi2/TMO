# Phase 6.3 — Multi-provider observation

## Scope

Movement 1 defines the provider contract in `src/tmo/domain/provider_contracts.py`. Each provider declares its supported evidence types, limitations, authentication needs, authorization requirements and provenance fields. Authorization results are independent of capabilities. A verified result requires an evidence reference.

The contract distinguishes HTTP documents, browser screenshots, structured API observations, manual screenshots and search discovery. Exact matching prevents implicit conversion. Screenshot references require a paired SHA-256 value. Later storage verification must validate actual bytes and provenance.

## Status

Movement 1 awaits independent review. No provider adapter, registry, orchestrator or new persistence workflow is active yet. See the [gate](phase-gates/PHASE_6_3_GATE.md) and [baseline](audits/PHASE_6_3_BASELINE_AUDIT.md).
