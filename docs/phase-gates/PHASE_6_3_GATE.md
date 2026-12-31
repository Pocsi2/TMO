# Phase 6.3 — Multi-provider observation gate

Overall status PASS. Movement 0 was approved by the user. Movement 1 was approved by the user. Movement 2 was approved by the user. Movement 3 was approved by the user. Movement 4 was approved by the user. Movement 5 was approved by the user. Movement 6 was approved by the user. Movement 7 was approved by the user. Movement 8 was approved by the user. Movement 9 was approved by the user. Movement 10 was approved by the user. Movement 11 was approved by the user. Movement 12 was approved by the user. Movement 13 was approved by the user. Movement 14 was approved by the user. Movement 15 received separate AI Team Lead technical APPROVED. See [review](PHASE_6_3_INDEPENDENT_REVIEW.md).

| Movement | Status | Evidence and decision |
|---|---|---|
| 0 — Baseline | PASS | User APPROVED [audit](../audits/PHASE_6_3_BASELINE_AUDIT.md) at checkpoint 52b42c0. |
| 1 — Provider contract | PASS | User APPROVED checkpoint 31657da; five focused tests and 110/110 regression. |
| 2 — Providers | PASS | User APPROVED checkpoint ad11e22; 117/117 regression. |
| 3 — Source registry and planning | PASS | User APPROVED checkpoint 9ccbb22; 128/128 regression. |
| 4 — Observation orchestration | PASS | User APPROVED f8af42c; 135/135 regression. |
| 5 — Observation type system | PASS | User APPROVED 4b99fa5; 139/139 regression. |
| 6 — Normalized evidence | PASS | User APPROVED checkpoint ed613e4; 144/144 regression. |
| 7 — Capture fence | PASS | User APPROVED checkpoint afbd925; 149/149 regression. |
| 8 — Media staging | PASS | User APPROVED checkpoint 07322b3; 154/154 regression. |
| 9 — Reconciliation integration | PASS | User APPROVED checkpoint 7c06ece; 156/156 regression. |
| 10 — Failure strategy | PASS | User APPROVED checkpoint c462aa8; 157/157 regression. |
| 11 — Controlled matrix | PASS | User APPROVED checkpoint 92e688f; 55/55 scenarios and 161/161 regression. |
| 12 — Performance | PASS | User APPROVED checkpoint 0654f60; benchmark and 161/161 regression. |
| 13 — External validation plan | PASS | User APPROVED checkpoint 6c8cc7d; 163/163 regression. |
| 14 — Documentation integration | PASS | User APPROVED checkpoint bd97169; 163/163 regression. |
| 15 — Final assessment | PASS | Separate AI Team Lead APPROVED; [review](PHASE_6_3_INDEPENDENT_REVIEW.md). |

## Movement 1 evidence

The protocol declares capability, authorization, inspection, observation, retrieval, provenance and health interfaces. Immutable declarations distinguish browser screenshots, manual screenshots, HTTP documents, structured API evidence and discovery. Exact type matching prevents implicit substitution. Authorization checks are separate from capability declarations and verified checks require an evidence reference.

`python -m unittest unit.test_provider_contracts -v` with `PYTHONPATH=src;tests` passed 5/5. `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_3_MOVEMENT_1_REGRESSION.json` passed 110/110, zero failures, errors or skips. [Regression evidence](PHASE_6_3_MOVEMENT_1_REGRESSION.json) records the base commit 52b42c07a16b44f1212ee66d298413109f6b4ab2, working tree, UTC timestamps and Windows/Python/SQLite versions.

## Limits and risks

The protocol and metadata are declarations. A digest field does not verify artifact bytes. Runtime provider adapters, source authorization enforcement, selection, persistence, capture fencing and reconciliation integration remain for later movements. No external access or screenshot was performed. Source-specific authorization remains unverified.

## Review

Movement 1 and Movement 2 user decisions are recorded as APPROVED at 31657da and ad11e22 respectively. Movement 3 user APPROVED at 9ccbb22. Movement 4 user APPROVED at f8af42c. Movement 5 user APPROVED at 4b99fa5. Movement 6 user APPROVED checkpoint ed613e4. Movement 7 user APPROVED at afbd925. Movement 8 awaits review. Separate independent reviewer identity and findings have not been supplied. Final Phase 6.3 approval and separately documented external permission are required for Phase 7.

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

## Movement 6 — normalized evidence

ObservationResult records the capture, projection, original target, provider/version, primary type, requested and final URLs, physical timestamp, response status, content type, artifact hash/size/reference, authorization and provenance references. Unavailable results have no factual artifact or observation timestamp. Search results use DISCOVERED. Optional fields remain null when unknown.

SQLite migration 7 adds a normalized result table without rewriting historical records. Results and their events commit atomically, with projection and causal checks. The orchestrator persists unavailable outcomes and leaves uncertain executions unresolved. Large bytes remain in artifact storage.

Focused verification passed 34/34 after updating the legacy migration test fixture for schema 7. The initial run failed two schema-version assumptions; the corrected fixture and version-6 upgrade test passed. [Full regression](PHASE_6_3_MOVEMENT_6_REGRESSION.json) passed 144/144 with zero failures, errors or skips and records the final working tree and environment. No external requests were made.

Legacy browser records remain in their existing tables. Normalized results do not yet drive reconciliation. Durable staging and crash-boundary recovery remain for later movements. Movement 6 user APPROVED at ed613e4. Separate independent technical review identity and findings are NOT_RECORDED.

## Movement 7 — capture fence

A SQLite immediate transaction claims each capture before provider execution. The orchestrator, direct adapters and legacy browser workflow share the fence. A completed or uncertain claim cannot be re-executed. A known failure permits a subsequent same-provider attempt only with a linked retry or access authorization and the original window. DNS failure is treated as a known navigation failure for the existing bounded retry policy. Staging records evidence references before completion; interrupted claims remain uncertain and are inspectable after reopening.

The first full run failed 4 assertions and raised 2 errors. [Initial regression](PHASE_6_3_MOVEMENT_7_INITIAL_REGRESSION.json) is preserved. Historical event assertions were adjusted to account for new fence events. The [second run](PHASE_6_3_MOVEMENT_7_SECOND_REGRESSION.json) had one error because the child process lacked the source import path. The test now supplies that path explicitly. Focused tests cover concurrent claims, process exit, staged metadata after reopen, explicit retry and window/provider immutability. [Final regression](PHASE_6_3_MOVEMENT_7_REGRESSION.json) passed 149/149 with zero failures, errors or skips. It records the base commit, working tree, environment and UTC timestamps. The Phase 6.2 harness check also passed.

Staging currently retains references and metadata. Atomic temporary-file promotion, comprehensive artifact manifests and restart hash verification belong to Movement 8. Uncertain execution is never automatically retried or promoted. No external source was contacted. Movement 7 awaits an independent decision. Phase 7 remains BLOCKED.

## Movement 8 - media staging and integrity

Provider evidence is staged with an immutable identity, content hash, byte size, type and provenance reference. Publication uses same-volume atomic hard links without replacing existing files. Staged bytes are removed only after the published evidence verifies. A restart can recover a fully written stage and verify the associated manifest without launching a provider or changing the capture result. Partial or corrupt stages fail closed. Legacy screenshot replay verifies file size and SHA-256.

The focused command `python -m unittest unit.test_media_staging integration.test_observation_orchestrator -q` with `PYTHONPATH=src;tests` passed 11/11. Tests cover interrupted publication, tampering, mismatched provenance, immutable media, reopen verification and idempotent recovery. [Initial regression](PHASE_6_3_MOVEMENT_8_INITIAL_REGRESSION.json) passed 154/154. After strengthening rejection of conflicting published identities, the [final regression](PHASE_6_3_MOVEMENT_8_REGRESSION.json) passed 154/154 with zero failures, errors or skips. Reports record the base commit, working tree, environment and timestamps.

Publication relies on filesystem hard-link support on the target volume. File contents are flushed before publication. Directory metadata durability across sudden power loss depends on the operating system and filesystem. Recovery preserves uncertain execution status and requires explicit review before any further action. No external source was contacted. Movement 8 user APPROVED at 07322b3. Movement 9 user APPROVED at 7c06ece. Movement 10 user APPROVED at c462aa8. Movement 11 user APPROVED at 92e688f. Movement 12 user APPROVED at 0654f60. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 9 - reconciliation integration

Reconciliation links normalized provider results to the original projection and verifies the stored media manifest, hash and provenance. Exact observation types are required. Discovery remains discovery and cannot produce a factual reconciliation. A missing verifier or damaged artifact produces INTEGRITY_FAILURE. Legacy browser records remain readable and unchanged.

SQLite migration 8 adds an association between reconciliation records and normalized provider results. Legacy observation foreign keys remain intact. Provider identity, version, required and actual type, hash and authorization references are preserved in the association. Reconciliation is idempotent for unchanged evidence and records a new result when verification changes.

Focused verification covered typed compatibility, discovery, tampering, restart, migration and historical replay. The first focused run exposed a missing association insert; it was corrected and the focused suite passed. [Initial regression](PHASE_6_3_MOVEMENT_9_INITIAL_REGRESSION.json) passed 156/156. A subsequent change suppresses temporal comparisons for mismatched projections. The [final regression](PHASE_6_3_MOVEMENT_9_REGRESSION.json) records the base commit, working tree, environment and UTC timestamps.

The artifact verifier must be supplied to ReconciliationService for normalized results. No external source was contacted. Movement 9 user APPROVED at 7c06ece. Movement 10 user APPROVED at c462aa8. Movement 11 user APPROVED at 92e688f. Movement 12 user APPROVED at 0654f60. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 10 - access denial and provider failure strategy

HTTP 401 and 403 are recorded as ACCESS_DENIED with scoped diagnostics, filtered response headers and redirect origins. Browser subresource denials are recorded separately and do not invalidate a successfully rendered main document. Forensic assessment excludes incidental subresource errors from primary failure decisions.

The planner evaluates each alternative against exact evidence type, source authorization, endpoint scope, resources and health. A compatible authorized alternative receives REVIEW_REQUIRED. The decision never grants an automatic switch after denial. The orchestrator persists the evaluation with causal linkage, including for historical denial evidence. Existing one-shot capture fences remain in force.

Focused tests cover a real local Chromium page with a denied image, a denied main document, authorized and unauthorized alternatives, redaction and no second provider invocation. An initial focused browser test exposed missing allowlist fields; the allowlist now preserves only fixed scope and disposition values. [Initial regression](PHASE_6_3_MOVEMENT_10_INITIAL_REGRESSION.json) passed 157/157. After refining the subresource decision, the [final regression](PHASE_6_3_MOVEMENT_10_REGRESSION.json) passed 157/157 with zero failures, errors or skips. Reports record the base commit, working tree, environment and UTC timestamps.

Automatic fallback after denial remains prohibited. A reviewed alternative is a candidate for an explicit recovery policy, and the current fence does not authorize cross-provider recapture. No external source was contacted. Movement 10 user APPROVED at c462aa8. Movement 11 user APPROVED at 92e688f. Movement 12 user APPROVED at 0654f60. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 11 - controlled test matrix

The [scenario matrix](PHASE_6_3_MOVEMENT_11_MATRIX.json) passed 55/55 scenarios across 41 tests and links required HTTP, browser, API, manual, orchestration and temporal scenarios to executed unittest assertions. Run it with `python scripts/run_phase_6_3_matrix.py`. A scenario passes only when every linked test passes. Parameterized tests report failure for the entire linked group if any subtest fails.

Additional tests cover 301/302, injected DNS/TLS/reset failures, local untrusted TLS, API authentication/rate/schema failures, malformed JSON, invalid manual submissions, duplicate media and browser restart without another launch. HistoryReader provides read-only seek and replay using recorded UTC timestamps.

The initial focused run exposed shared host circuit state between independent fixture cases. Each case now uses an isolated SQLite store. Missing manual timestamps are rejected explicitly. Local fixtures and injected transport failures do not establish external connectivity or permission. [Full regression](PHASE_6_3_MOVEMENT_11_REGRESSION.json) passed 161/161 with zero failures, errors or skips. The report records the base commit, working tree, environment and UTC timestamps. Movement 11 user APPROVED at 92e688f. Movement 12 user APPROVED at 0654f60. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 12 - Windows resource measurements

The [benchmark](PHASE_6_3_MOVEMENT_12_BENCHMARK.json) measures sequential loopback providers on Windows 10, Python 3.14.11 and SQLite 3.50.4. Run `python scripts/benchmark_phase_6_3.py`. Browser startup took 191.6 ms, screenshot capture 78.9 ms, and storage plus hash verification 5.9 ms. The browser operation took 4,939 ms and the sampled process-tree working set peaked at 320.7 MiB.

HTTP, API, manual and search operations took 231, 181, 83 and 823 ms respectively. Planning median was 0.234 ms across 25 samples. SQLite append median was 10.229 ms across 25 samples. Recovery verification took 22.678 ms. Artifact staging took 19.003 ms and added 422 bytes for a 47-byte already stored fixture.

Use one browser worker by default and run providers sequentially. Working-set sampling can miss peaks and double count shared pages. Python allocation tracing excludes native memory. Single loopback runs do not establish sustained throughput or external latency. No production performance guarantee is inferred.

[Full regression](PHASE_6_3_MOVEMENT_12_REGRESSION.json) records the test command, base commit, environment and UTC timestamps. Movement 12 user APPROVED at 0654f60. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 13 - external validation plan

The [source matrix](PHASE_6_3_MOVEMENT_13_SOURCE_MATRIX.json) records the published-policy review, candidate methods, unknown limits, expected evidence and next actions. Calendarr's robots directives allow the root and exclude /backoffice/. The reviewed privacy and about pages do not establish permission for automated screenshot capture or retention. Obtain explicit scope from 7Graus before execution.

The indexed official Time.is terms prohibit script and app use. No direct Time.is request or capture was made. The restriction remains recorded and no API authorization is a dependency. Both candidates remain BLOCKED for automated validation. Manual capture also lacks documented permission.

The review used public policy pages and search-index evidence. Robots directives do not confer authorization. No source was activated and no factual external observation was performed. The Phase 7 candidate remains timeanddate, subject to separate permission.

`python scripts/check_phase_6_3_source_matrix.py` and the focused matrix tests validate the offline record. The initial checker used an incorrect repository root and failed; it was corrected. [Full regression](PHASE_6_3_MOVEMENT_13_REGRESSION.json) passed 163/163 with zero failures, errors or skips and records the test command and environment. Movement 13 awaits independent review. Phase 7 remains BLOCKED.

## Movement 14 - documentation integration

README, architecture, the authoritative Harness, phase register and handoff reflect the provider architecture and current gate. Historical reports remain unchanged. The documentation check validates required links, current status and Phase 7 dependencies. User approval of Movement 13 is recorded separately from independent technical review.

The documentation, source-matrix and Phase 6.2 harness checks passed. [Full regression](PHASE_6_3_MOVEMENT_14_REGRESSION.json) passed 163/163 with zero failures, errors or skips and records the base commit, working tree and environment.

Movement 14 user APPROVED at bd97169. Movement 15 awaits final independent review. Phase 7 remains BLOCKED pending the final Phase 6.3 gate and documented external permission.

## Phase 6.3 final assessment

Movement 14 user APPROVED. The [final assessment](PHASE_6_3_FINAL_REVIEW.md) records fresh local evidence and remaining independent review. Phase 6.3 remains PENDING_REVIEW. Phase 7 remains BLOCKED pending approval and external authorization.

## Project Owner decision

Recorded 2026-12-27T22:24:08.940519+00:00. Project Owner explicitly declared Phase 6.3 APPROVED and requested registration. Reviewed checkpoint: b08cb67c9fc688b138d696d720deb4951fb244de. Decision scope: owner authorization. Independent technical reviewer identity and findings remain unrecorded. Technical gate remains PENDING_REVIEW; Phase 7 remains BLOCKED.

## Current decision

Phase 6.3 PASS with Project Owner approval and separate AI technical review APPROVED at 7e84e3e. Human independent signoff was not supplied. Phase 7 requires its own execution and review. Earlier checkpoint descriptions above are historical.
