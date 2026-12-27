# Phase 4 — Deterministic Projection Gate

**Status:** `PASS` — human Team Lead approved Phase 5 on 2026-12-27 at 05:07 UTC.
**Entry authorization:** Phase 3 `PASS`, human Team Lead `APPROVED — authorize Phase 4` on 2026-12-27 at 04:49 UTC.
**Branch:** `feature/phase-04-deterministic-projection` (reviewed and remote verified at `88410284d17d0edda4e85fe0a5b4ea3fd3a64410`).

## Acceptance criteria

| Criterion | Status | Evidence |
|---|---|---|
| Pure deterministic engine | PASS | `src/tmo/domain/projection.py`; explicit inputs and no browser, network, database, or implicit clock |
| Equivalent logical input yields equivalent digest | PASS | Stable canonical JSON SHA-256; artifact ID and creation time excluded from logical digest |
| Versioned projection and renderer rules | PASS | Explicit `algorithm_version` and `renderer_version` included in digest |
| Evidence provenance and missing evidence | PASS | References normalized and persisted; empty references remain honest and allowed |
| Projection is unobserved and contains no invented page content | PASS | `PROJECTED`, payload `unobserved=true`; no screenshot/page-content fields |
| Projection persistence and digest integrity | PASS | SQLite schema v4; artifact stored with ProjectionGenerated event; digest recomputed on read |
| Immediate atomic request/schedule/projection workflow | PASS | `ProjectionService.commit_request` writes three events, causal edges, and artifact in one transaction |
| Idempotent retry and changed-input rejection | PASS | Same request returns committed artifact without duplicates; changed target/evidence conflicts |
| Mandatory full regression suite | PASS | `PHASE_04_PROJECTION_TESTS.json`, 44 tests PASS, no external network |
| Independent review | PASS | Reviewer approved at `88410284d17d0edda4e85fe0a5b4ea3fd3a64410`; engine, persistence, retries, rollback, and test evidence verified |
| Human Team Lead decision | PASS | User explicitly selected `APPROVED — authorize Phase 5` on 2026-12-27 at 05:07 UTC after reviewing the final gate evidence. |
| GitHub checkpoint and verified remote SHA | PASS | Local and `origin/feature/phase-04-deterministic-projection` both at `88410284d17d0edda4e85fe0a5b4ea3fd3a64410` |

## Verification evidence

Run: `python scripts/run_phase04_tests.py`  
Result: **PASS — 44 tests, 0 failures, 0 errors**  
Environment: Python 3.14.11, Windows 10, SQLite 3.50.4; external network not used.  
Machine report: [Phase 4 test run](PHASE_04_PROJECTION_TESTS.json).

## Known boundary

This projection is a structured data artifact describing the request and known inputs. It has no future page pixels or speculative text. Actual rendering belongs to a later UI phase and must continue to show `PROJECTED — not observed`. Evidence references are identifiers supplied by the caller; this phase does not fetch or authenticate external evidence.

## Current decision

```text
PHASE: 4 — DETERMINISTIC PROJECTION
STATUS: IN_PROGRESS
IMPLEMENTATION: Projection engine, service, persistence, and atomic immediate commit complete
TESTS: PASS (44/44, including prior phase regressions)
INDEPENDENT REVIEW: APPROVED at 88410284d17d0edda4e85fe0a5b4ea3fd3a64410
TEAM LEAD: Human user, acting as Team Lead
REVIEW DECISION: APPROVED — authorize Phase 5
REVIEW EVIDENCE: Independent reviewer approval at 88410284d17d0edda4e85fe0a5b4ea3fd3a64410; final report checkpoint 551bfb0d160144544ca5d36dbe105de8f0a59ccb
GITHUB CHECKPOINT: PASS — 88410284d17d0edda4e85fe0a5b4ea3fd3a64410
NEXT PHASE: 5 — Factual Observation (authorized)
ADVANCEMENT STATUS: PASS; Phase 5 authorized
NEXT PHASE: 5 — Factual Observation (not authorized)
```
