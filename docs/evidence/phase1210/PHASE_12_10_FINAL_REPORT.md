# Phase 12.10 final investigation report

## Baseline and scope

Source baseline 6ac439d4e7930b8ab68893ed35b51fb79e4374fd, branch feature/phase-07-live-verification. Initial working tree clean. No production code, scheduler, dependency or release changes. New scripts are isolated diagnostic tooling. No external capture was requested or performed by the simulation. The audit and design are in PHASE_12_10_RESOLVER_AUDIT.md.

## Findings

The tested future-pixel leak hypothesis was not reproduced. Production resolve_versions rejects observed_at > K or recorded_at > K, then checks observed_at <= T and validity [valid_from, valid_until). A recorded exactly at K and valid from T is eligible. Expiry at T is excluded. Selection ranks observed time, validity start and recording time, and rejects conflicting equal-rank pixels. This is bounded evidence, not a proof for every caller.

Two separate as-of issues were reproduced in render_pixel_versions. It loads and verifies every supplied version before eligibility, so a missing or corrupted post-K asset can block an otherwise valid historical render. Its returned manifest contains post-K version metadata and candidate decisions, and its regions/version_ids ordering follows caller order. Selected pixels and sorted decisions remained stable in the tested reorder. These issues do not demonstrate selection of future pixels.

The standard create_pixel_projection path builds open-ended source crops recorded at K. The synthetic future-effective case supplies an explicitly declared interval for already observed pixels. It does not establish knowledge of future website content. Timestamp and validity provenance are caller-supplied and are not authenticated by the content hash.

## Evidence and results

The simulation uses production extract_regions, persist_version, resolve_versions and render_pixel_versions. All timestamps are UTC on 2026-12-28. Fixture images are 64 × 32 pixels.

| Case | T | K | Result |
|---|---|---|---|
| A | 10:15 | 10:05 | A selected, B recorded 10:10 excluded |
| B | 10:15 | 10:05 | B recorded 10:00, declared valid from 10:08, selected |
| C | 10:15 | 10:05 | A expired 10:10, UNKNOWN |
| D | 10:15 | 10:05 | C observed 10:02 but recorded 10:12, UNKNOWN |
| E | 10:15 | 10:05 | recorded=K and start=T accepted, end=T excluded, interior accepted, recorded>K excluded |

Each resolved case compares independently specified expected pixels with the rendered image. Unknown cases have no fabricated output or difference image. Their manifests record the blocked render. The intentionally wrong-K caller control selects B and changes 2048/2048 pixels. It is not a production defect. See simulation/negative_control_difference.png and the per-case traces, PNGs and manifests.

Two fresh Python processes replayed four saved production manifests with identical encoded output hashes and matching manifests. This tests the synthetic general render path, not arbitrary historical GUI capture replay. Duplicate input selects once, equal-rank conflict returns UNKNOWN. Private-copy corruption and missing-file checks reject selected assets. The same checks show post-K assets can block rendering. See replay_results.json and noninterference_results.json.

The resolver currently reports combined AFTER_KNOWLEDGE_CUTOFF and OUTSIDE_VALIDITY reasons. The requested finer reason codes are not implemented. Provenance validation checks hashes and required declarations, not truth of source timestamps. Classification INFERRED in resolver decisions can coexist with PRESERVED in model operations for reused pixels. These describe different layers and should not imply foresight.

## Proposed minimal correction

Seek Product Owner authorization before modifying production. Validate minimal trusted metadata and filter as-of candidates before opening pixel assets, while verifying all selected artifacts. Keep rejected-candidate diagnostics separate from the immutable K-scoped projection manifest. Canonically order manifest inputs. Preserve replay compatibility for existing schemas and explicitly version any new contract. Add regression tests for post-K missing/corrupt assets, reordered inputs, selected missing assets and conflicts. Consider authenticated ingestion timestamps separately if untrusted callers can submit versions.

## Gate status

| Gate | Status | Scope |
|---|---|---|
| 12.10.0 | PASS | Read-only audit and field semantics |
| 12.10.1 | PASS | Existing contract and hypothesis documented |
| 12.10.2 | PASS | Synthetic production-path A–E executed |
| 12.10.3 | PASS | Pixel comparisons and wrong-K control |
| 12.10.4 | PASS | Pixel-leak hypothesis rejected in tested cases; distinct noninterference issue reproduced |
| 12.10.5 | BLOCKED | No production changes authorized after review |
| 12.10.6 | PASS | Existing regression and synthetic replay passed; no production correction tested |
| 12.10.7 | BLOCKED | AI reviews available, no human certification or owner approval of corrections |

## Regression execution

Command: python -m unittest discover -s tests with PYTHONPATH=src and QT_QPA_PLATFORM=offscreen. Exit 0, 396 tests passed in 534.009 seconds. Log regression.log SHA-256 99a8553f33ac8c5d3a6a821ec08ffee48168b37adbb731a2476fce1147c6d0d1. Qt emitted deprecation warnings. The suite is not proof of strict as-of isolation. A second fresh simulation compared 54 persisted files with zero mismatches, excluding timing results.

## Independent AI reviews

Rodrigo and Esteban independently inspected the code and initial simulation. Both found no demonstrated future-pixel selection leak and flagged post-K asset/metadata coupling. Esteban approved the bounded hypothesis test and blocked full closure. These are AI reviews, not human certification. Esteban also reviewed the added replay and noninterference scripts, approving bounded K/T selection and replay evidence while blocking strict as-of isolation. Rodrigo likewise blocked full closure.

## Release recommendation

Do not certify Phase 12.10 as fully closed or merge to main. Present the as-of noninterference correction for owner authorization. Preserve scheduler, compositor, existing artifacts and legacy manifests. No live future observation or deterministic foresight claim follows from these synthetic tests.

PHASE STATUS: BLOCKED

IMPLEMENTATION REVIEW: PENDING for the proposed production correction. Bounded AI review approved the diagnostic evidence.

PRODUCT OWNER AUTHORIZATION: PENDING for production correction.
