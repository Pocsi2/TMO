# Phase 6.3 — Multi-provider observation

## Scope

Movement 1 defines the provider contract in `src/tmo/domain/provider_contracts.py`. Each provider declares its supported evidence types, limitations, authentication needs, authorization requirements and provenance fields. Authorization results are independent of capabilities. A verified result requires an evidence reference.

The contract distinguishes HTTP documents, browser screenshots, structured API observations, manual screenshots and search discovery. Exact matching prevents implicit conversion. Screenshot references require a paired SHA-256 value. Later storage verification must validate actual bytes and provenance.

## Status

Movement 13 has user approval. Movement 14 documentation integration awaits review. See the [gate](phase-gates/PHASE_6_3_GATE.md) and [baseline](audits/PHASE_6_3_BASELINE_AUDIT.md).

## Movement 2

Adapters are implemented under `infrastructure/observation_providers`. HTTP and browser reuse existing access and forensic controls. Browser authorization must explicitly cover the entire origin and resources. The API and discovery adapters require configured services and schema parsers. Manual import requires an operator authorization callback and explicit submission. Stored artifacts use content-addressed references. Cross-provider selection and capture fencing remain pending.

## Movement 3

SourceCapabilityRegistry stores source-specific capabilities and scoped authorizations in an explicit versioned policy file. SourceAdapterRegistry holds local adapters. SourcePlanner returns a deterministic decision, authorization references, rejection reasons and rate/retention limits. Browser authorization is origin-wide; API endpoints require separate permission. Unknown, expired and revoked grants fail closed. A denial or uncertain execution requires recovery review. Decision persistence and runtime enforcement follow in later movements.

## Movement 4

ObservationOrchestrator persists the selection decision and a one-shot execution claim, checks source admission and revalidates authorization. It verifies evidence identity, provenance and artifact integrity before recording the result. Existing claims prevent repeat execution. Unfinished claims remain uncertain pending explicit recovery. Direct legacy interfaces remain available; cross-provider recovery and staging require further work.

## Movement 5

Evidence profiles distinguish screenshots, structured data, discovery and automated browser provenance. Exact type matching is enforced in planning and evidence validation. PNG validation is shared by browser and manual evidence. The orchestrator rejects mismatched bytes, dimensions, navigation timing and provenance.

## Movement 6

The normalized ObservationResult links provider evidence to the immutable projection. SQLite schema 7 stores result metadata atomically with its event. Discovery uses DISCOVERED; unavailable results carry no observation time or artifact. Unknown fields remain null. Legacy browser observations are preserved.

## Movement 7

The shared SQLite capture fence records a transactional claim, staged evidence references and a terminal state. Direct adapters and the legacy browser path share the same claim. Interrupted claims remain uncertain after restart. Explicit linked recovery is restricted to known failures, the same provider and the original capture window. Full artifact staging and recovery verification follow in Movement 8.

## Movement 8

Provider media uses durable staging, immutable publication and hash-verified manifests linked to capture and observation identities. Recovery verifies existing bytes without repeating physical execution. Legacy screenshot replay verifies stored media. Staging cleanup occurs after successful verification.

## Movement 9

Reconciliation verifies normalized evidence against the immutable projection and stored media. Exact type matching prevents discovery, API or HTTP data from satisfying a screenshot requirement. SQLite migration 8 preserves provider associations alongside legacy records. Supply the artifact store to ReconciliationService for verification.

## Movement 10

Access failure diagnostics distinguish main documents from subresources. Source planning evaluates compatible authorized alternatives and records review requirements. A 403 never triggers automatic switching. Existing capture fences prohibit unapproved repeated execution.

## Movement 11

The controlled matrix records actual test results for each required scenario. Browser tests use local Chromium, HTTP tests use local fixtures or injected transport failures, and history seek and replay are read-only. External validation remains separately gated.

## Movement 12

The loopback benchmark measures sequential provider latency, Python allocations, sampled Windows process-tree working sets, browser stages, SQLite appends, staging and recovery. Keep one browser worker by default. External latency and sustained load remain unmeasured.

## Movement 13

The external validation matrix records policy evidence, missing permission, expected artifacts and next actions. Calendarr and Time.is remain blocked for automation. No external capture was executed.

## Movement 14

The Harness, README, architecture, gate register and handoff describe the current multi-provider boundary. The [documentation check](../scripts/check_phase_6_3_docs.py) verifies required links and gate dependencies. Historical gate reports remain unchanged. Phase 7 remains blocked pending final review and separate external authorization.
