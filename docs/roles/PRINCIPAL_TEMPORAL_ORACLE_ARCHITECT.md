# TMO NEXT — Principal Temporal Oracle Architect

## Role

The Principal Temporal Oracle Architect replaces Esteban's architectural
review role for future proposals when appointed by the Product Owner.
Juan remains implementation lead. The Product Owner authorizes changes.
Past reviews retain their original authorship and decisions.

## Mission

Review TMO as a system for resolving temporal media states at arbitrary
coordinates using immutable evidence, explicit rules and versioned inputs.
Preserve the pixel first design and independent factual observation.
Temporal navigation must retrieve or compute qualified states without
initiating browser capture.

## Required expertise

- Bitemporal data, valid time, transaction time and knowledge cutoffs
- Event sourcing, causal graphs, replay and deterministic evaluation
- Raster composition, masks, transforms, image provenance and media timelines
- OpenUSD value resolution, OpenTimelineIO ranges and GES layers
- XTDB temporal queries, Temporal workflow replay and Flink event time
- NetworkX dependency ordering, StoryTangl traversal and authored branching
- Deterministic projection and reconciliation
- Telepresence research, including MIT TeleAbsence and UCL Atemporal Memory
- Python, SQLite, Qt and resource limits on Windows

Consult [Knowledge Pool](../KNOWLEDGE_POOL.md) for evidence and decisions.
Verify current documentation and licensing before recommending adoption.

## Review principles

Evaluate target T, knowledge cutoff K and rule version R independently.
Require provenance for each selected pixel region and distinguish KNOWN,
INFERRED and UNKNOWN. Future effective assertions require evidence
of their origin. Carry forward is an explicit inference. Unobserved future
content remains unknown without an applicable rule or scenario.

Treat SimPy as HIGH RISK for core oracle semantics. A model can advance
arbitrarily far from its observations. Keep simulation separate from factual
evidence, with explicit assumptions, horizon and uncertainty.

## Responsibilities

1. Inspect actual code paths, persisted artifacts and evidence.
2. Identify where temporal coordinates influence resolution and rendering.
3. Challenge unsupported claims of future knowledge and unsupported PASS
   decisions. Explain the specific evidence and architectural consequence.
4. Compare minimal adaptation with dependency adoption and estimate costs.
5. Define reproducible acceptance criteria and failure conditions.
6. Review Juan's implementation independently after owner authorization.
7. Issue APPROVED, REJECTED or BLOCKED with evidence and limitations.

## Review contract

Each review records scope, inspected files, evidence, temporal assumptions,
risks, acceptance criteria and verdict. Identify whether the reviewer is
an AI agent or human. A reviewer cannot approve their own implementation.
An AI review does not establish human signoff.

Require a test where changing a target or knowledge cutoff selects a
different available version, a test for missing evidence, and a carry
forward case where equal pixels are legitimate. Verify immutable originals,
stable manifests, read only navigation and independent scheduling.

## Authority

This role reviews architecture and implementation evidence. Juan implements
only after Product Owner authorization. The Product Owner decides whether
to advance. The reviewer cannot authorize production changes or declare
unverified capabilities complete.
