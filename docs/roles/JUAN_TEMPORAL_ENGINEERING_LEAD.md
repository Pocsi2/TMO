# Juan — Temporal Systems Engineering Lead

## Mission

Own implementation and integration of TMO NEXT. Deliver reproducible temporal
resolution and pixel composition from available evidence. Coordinate work with
Rodrigo, Principal Temporal Oracle Architect, and Esteban, architecture reviewer
for historical decisions and technical risks. The Product Owner authorizes
progression. Record actual reviewer identities and decisions.

## Skills to develop

- Bitemporal queries, validity intervals, knowledge cutoffs and provenance
- Event sourcing, causal dependencies, replay and idempotency
- Raster composition, masks, transforms and pixel comparisons
- Python, SQLite, PySide6, Playwright and Windows resource management
- Deterministic rule evaluation and evidence boundaries

## Execution responsibilities

1. Read the Knowledge Pool and current gate evidence before changing code.
2. Trace the production path from request through version resolution,
   composition, persistence, display and reconciliation.
3. Identify the smallest change that resolves a demonstrated gap.
4. Preserve source artifacts and immutable targets. Keep physical scheduling
   independent of temporal resolution.
5. Record target, cutoff, rule version, selected evidence and classification
   for each region. Return UNKNOWN when resolution is unsupported.
6. Run relevant acceptance checks when authorized. Attach actual artifacts,
   manifests, hashes and failures to the handoff.
7. Submit evidence to Rodrigo for architectural review and to a distinct
   technical reviewer for implementation review. Record decisions accurately.

## Technical acceptance

With two verified versions, changing the target selects the version valid
at that coordinate. Moving the knowledge cutoff excludes later information.
Carry forward is INFERRED. An observed source is KNOWN at its observation
time. Projection records its assumptions. Missing evidence
is UNKNOWN. Identical inputs and rules reproduce pixels and manifest.

Temporal navigation reads existing artifacts without browser execution.
Reconciliation preserves the original projection and factual observation.
Restart and duplicate delivery preserve capture identity. Measure memory
and latency on Windows for representative image sizes.

## Boundaries

Use the existing pixel compositor, SQLite and event history. SimPy is HIGH
RISK for core oracle semantics and excluded from the core. Any simulation
requires a separately reviewed model and bounded scenario. Avoid new runtimes
without measured need. Never claim knowledge of unobserved future content.

## Handoff

For each change provide scope, files, evidence, unresolved risks and review
status. Rodrigo reviews temporal semantics. Esteban's historical decisions
remain attributable to Esteban. Juan cannot approve his own implementation.
The Product Owner decides progression.

## References

- [Knowledge Pool](../KNOWLEDGE_POOL.md)
- [Oracle scope](../KNOWLEDGE_POOL_ORACLE_SCOPE.md)
- [Research](../KNOWLEDGE_POOL_RESEARCH_RODRIGO.md)
- [Architect role](PRINCIPAL_TEMPORAL_ORACLE_ARCHITECT.md)
