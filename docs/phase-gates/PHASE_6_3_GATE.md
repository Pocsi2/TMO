# Phase 6.3 — Multi-provider observation gate

Overall status PENDING_REVIEW. Movement 0 was approved by the user. Movement 1 was approved by the user. Movement 2 was approved by the user. Movement 3 was approved by the user. Movement 4 was approved by the user. Movement 5 awaits independent Team Lead review. Phase 7 remains BLOCKED.

| Movement | Status | Evidence and decision |
|---|---|---|
| 0 — Baseline | PASS | User APPROVED [audit](../audits/PHASE_6_3_BASELINE_AUDIT.md) at checkpoint 52b42c0. |
| 1 — Provider contract | PASS | User APPROVED checkpoint 31657da; five focused tests and 110/110 regression. |
| 2 — Providers | PASS | User APPROVED checkpoint ad11e22; 117/117 regression. |
| 3 — Source registry and planning | PASS | User APPROVED checkpoint 9ccbb22; 128/128 regression. |
| 4 — Observation orchestration | PASS | User APPROVED f8af42c; 135/135 regression. |
| 5 — Observation type system | PENDING_REVIEW | Type compatibility and byte/provenance validation; verification below. |
| 6–15 | NOT_STARTED | Follow the approved baseline sequence. |

## Movement 1 evidence

The protocol declares capability, authorization, inspection, observation, retrieval, provenance and health interfaces. Immutable declarations distinguish browser screenshots, manual screenshots, HTTP documents, structured API evidence and discovery. Exact type matching prevents implicit substitution. Authorization checks are separate from capability declarations and verified checks require an evidence reference.

`python -m unittest unit.test_provider_contracts -v` with `PYTHONPATH=src;tests` passed 5/5. `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_3_MOVEMENT_1_REGRESSION.json` passed 110/110, zero failures, errors or skips. [Regression evidence](PHASE_6_3_MOVEMENT_1_REGRESSION.json) records the base commit 52b42c07a16b44f1212ee66d298413109f6b4ab2, working tree, UTC timestamps and Windows/Python/SQLite versions.

## Limits and risks

The protocol and metadata are declarations. A digest field does not verify artifact bytes. Runtime provider adapters, source authorization enforcement, selection, persistence, capture fencing and reconciliation integration remain for later movements. No external access or screenshot was performed. Source-specific authorization remains unverified.

## Review

Movement 1 and Movement 2 user decisions are recorded as APPROVED at 31657da and ad11e22 respectively. Movement 3 user APPROVED at 9ccbb22. Movement 4 user APPROVED at f8af42c. Movement 5 requires an independent decision of APPROVED, REJECTED or RETURN_FOR_CORRECTION. Final Phase 6.3 approval and separately documented external permission are required for Phase 7.

## Movement 2 — provider adapters

HTTP uses pinned egress, host admission, bounded retry and forensic sessions. Browser uses the existing capture workflow and scoped origin authorization, blocks service workers and records navigation metadata. API and search require configured endpoints, authorization and schema parsers. Manual import requires an authorized operator, timestamp, declaration and validated PNG. Content-addressed storage verifies read-back hashes and rejects duplicate manual bytes.

The focused command `python -m unittest integration.test_observation_providers -v` with `PYTHONPATH=src;tests` passed 7/7. Tests use local HTTP and real Chromium, controlled authorization and an injected TLS failure. No external provider was contacted. The [verified regression](PHASE_6_3_MOVEMENT_2_VERIFIED_REGRESSION.json) passed 117/117.

Provider selection, durable cross-provider fencing, normalized persistence and reconciliation are still pending. API and search require real service configuration; the manual declaration depends on operator attestation. No external permission is established.

## Movement 3 — source policy and planning

The source registry keeps technical capability separate from scoped authorization. It records source and adapter identity, version, methods, rate and retention constraints, endpoint origins, evidence references and review/expiry dates. Explicit policy files support restart and revocation. Browser grants must cover the entire origin. API endpoints require separate authorization. The planner checks exact evidence type, permissions, resources and local health, with stable priority ordering. Denial or uncertain execution prevents automatic fallback.

`python -m unittest unit.test_source_planning -v` with `PYTHONPATH=src;tests` passed 11/11. [Verified regression](PHASE_6_3_MOVEMENT_3_VERIFIED_REGRESSION.json) records the actual command, base commit ad11e22, working tree, environment and UTC timestamps. No external requests were made.

The registry file must be protected by operator-controlled filesystem permissions. Evidence references are declarations requiring human verification. Planning returns rate and retention limits; enforcement of those limits during orchestration and artifact lifecycle remains pending. Selection decisions are not yet durably persisted. No sources are authorized by default. Movement 3 user APPROVED at 9ccbb22.

## Movement 4 — observation orchestration

The orchestrator checks the persisted projection and physical window, records selection with causal linkage, and claims execution transactionally. Source admission uses a shared SQLite rate reservation. Authorization is rechecked before invocation. Provider evidence, provenance and artifact hashes are verified before recording. Existing results are returned without another capture. Legacy denials and uncertain executions prevent automatic switching. Interrupted claims remain uncertain.

Focused tests passed 7/7 including an actual local HTTP provider. The full regression evidence is in [the verified report](PHASE_6_3_MOVEMENT_4_REGRESSION.json). Tests include reopened stores, mismatched targets and evidence, denied access and duplicate prevention. No external source was contacted.

The orchestrator fence covers calls through this interface. Legacy direct provider entry points still exist. Unified typed persistence, crash recovery across every staging boundary, retention lifecycle and reconciliation integration remain for Movements 5–9. Returned historical evidence is not rehashed on replay; reconciliation must verify stored bytes. Movement 4 user APPROVED at f8af42c.

## Movement 5 — observation types

The type policy requires exact matching. Browser and manual screenshots remain distinct, and discovery cannot satisfy factual page requirements. The orchestrator validates PNG bytes, dimensions and type-specific provenance. Browser navigation timestamps and successful main-document status are required. HTTP, API and search each require their own metadata. Existing historical browser records are unchanged.

Focused verification passed 11/11 including real local Chromium. The compatibility matrix covers all 36 type pairs. [Regression](PHASE_6_3_MOVEMENT_5_REGRESSION.json) records the full local suite, base commit f8af42c, environment and UTC timestamps. No external requests were made.

Validation checks declared provenance and image structure. It cannot independently prove an operator's statement or a remote source's identity. Normalized persistence and reconciliation remain for Movements 6 and 9. Team Lead decision for Movement 5 is NOT_RECORDED.
