# TMO Development Handoff

## TMO NEXT — Packaging and cleanup

Product Owner APPROVED delivery of the verified Windows package with “Vale, apruebo”. Approval is recorded in [packaging verification](next/v5/temporal-navigation-correction/PACKAGING_VERIFICATION.md). The approved executable remains in `dist/temporal-navigation-4576db4/TMO-NEXT/`. Installation replacement and remote publication remain unperformed.

Source `4576db4` fixes the legacy Qt timer lifecycle. Local regression passed 299/299 without the prior timer tracebacks. The new Windows onedir build and frozen smoke passed. Esteban's independent AI review approved the source delta. See [packaging verification](next/v5/temporal-navigation-correction/PACKAGING_VERIFICATION.md). Product Owner release approval is recorded above. The new executable is in `dist/temporal-navigation-4576db4/TMO-NEXT/`; the running installation was not replaced.

## TMO NEXT — Temporal navigation correction

Source commit `8d8efaa` adds verified read-only temporal navigation and honors the explicit carry-forward strategy. See the [architecture report](next/v5/temporal-navigation-correction/REPORT.md) and [verification record](next/v5/temporal-navigation-correction/VERIFICATION.md). The independent AI reviewer approved the source scope. Product Owner approval remains pending. The local regression reports 298/298, with legacy Qt timer tracebacks documented in the verification record. The packaged application was not rebuilt.

## Phase 6.1 corrective checkpoint

67/67 local tests pass. Concurrent identical reconciliations now share a persisted record. Phase 6.1 is `PASS` following the Project Owner’s “proceed with Phase 7” decision. See the [corrective gate](phase-gates/PHASE_06_1_CORRECTIVE_GATE.md). Earlier Time.is HTTP 403 evidence is preserved.

## Phase 7 checkpoint

Phase 7 live integration failed on two HTTP 403 responses. See [gate report](phase-gates/PHASE_07_TIME_IS_GATE.md) and [live evidence](phase-gates/PHASE_07_TIME_IS_LIVE_EVIDENCE.json). Phase 8 remains unauthorized. Resume by resolving legitimate Time.is access and rerunning the explicit live test with prior evidence preserved. Independent review and Team Lead approval are still required.

- Current phase: Phase 7 — Live Time.is integration, `IN_PROGRESS`.
- Last approved phase: Phase 6 — Reconciliation (human Team Lead approved 2026-12-27; independent review approved).
- Active branch: `feature/phase-06-reconciliation`.
- Last completed phase checkpoint: Phase 4 gate approval at `9740de419280e3f86dc055e23dfc01aedc71a4d2` on `develop`.
- Latest remote commit at Phase 5 start: `9740de419280e3f86dc055e23dfc01aedc71a4d2` (`develop`).
- Last successful verification: Phase 4 full regression and projection suite, 44/44 tests, Python 3.14.11 / SQLite 3.50.4, recorded in `docs/phase-gates/PHASE_04_PROJECTION_TESTS.json`.
- Implemented: isolated Playwright capture, atomic screenshot storage and read-back hash check, public-only pinned egress proxy, observation schema v5, and exact `CaptureCompleted` artifact binding.
- Current Phase 5 verification: 60/60 regression and observation tests PASS; actual Windows Chromium capture persisted through the full event chain. Evidence is `docs/phase-gates/PHASE_05_OBSERVATION_TESTS.json`.
- Independent review: `APPROVED` for `dada93baf41c096748ca0942edf784f0cbf5f0a7`; remote branch verified at the same SHA.
- Phase 5 human Team Lead: `APPROVED — authorize Phase 6` on 2026-12-27.
- Blockers: Phase 7 requires two real Time.is captures using one physical T0 at +150s and +210s; this explicit external-site integration workflow has not run yet.
- Phase 6 implementation: reconciliation outcomes and schema migration 6 are in place. Full regression is 65/65 PASS, including real local Chromium capture, redirect difference, clean reconciliation, tamper detection, and capture finishing beyond its frozen window with signed temporal deviation.
- Phase 6 independent review and human Team Lead gate decision are approved.
- Exact next action: record the Phase 6 Team Lead approval, merge and verify it on `develop`, then implement the explicit Phase 7 live integration workflow without adding it to ordinary CI.

## Updated guide checkpoint

Phase 6.1 HTTP access resilience is PENDING_REVIEW under the updated guide. The prior approved Phase 6.1 covered reconciliation. The HTTP corrective implementation passed 73 local tests. Phase 7 live execution awaits supervisor approval of the HTTP scope. See PHASE_06_1_HTTP_GATE.md.

## Updated guide checkpoint
Base HEAD 0723d502209c2bd14997d5255d9d8ea4383f5104. The supplied guide matches docs/TMO_Devguide.md by SHA-256. Phase 6.1 HTTP is IN_PROGRESS, with 73 local tests passing. See PHASE_06_1_HTTP_GATE.md for remaining work. Phase 7 live execution awaits approval.

## Phase 6.1 review checkpoint
HTTP corrective implementation is ready for independent review. Fresh local suite 77/77 PASS. See phase-gates/PHASE_06_1_HTTP_ACCESS_RESILIENCE_GATE.md. Supervisor approval is outstanding; do not run Phase 7 until approved. No live external access was tested.

## Phase 7 live checkpoint
Supervisor authorized Phase 7 after Phase 6.1 local verification. Latest live execution 391a9744-4b9b-4fa2-ac6e-599c5bc595fc FAILED with HTTP 403 and host restriction on the second request. Two projections persisted, zero observations. Phase 8 remains gated. See PHASE_07_TIME_IS_GATE.md. Next action is to obtain authorized access before another live run.

## Current corrective checkpoint
Base 9884b0fd. Phase 6.1 local regression 77/77 PASS; owner authorization recorded historically, independent review outstanding. Phase 7 Timeanddate capture BLOCKED by missing permission for retention. No live capture attempted. See PHASE_07_GATE.md, PHASE_06_1_AUDIT.md and PHASE_07_UNBLOCKING_PLAN.md. Phase 8 remains gated.

## Phase 6.2 Stage 0
Baseline audit complete at HEAD 518087b. Local regression 77/77 PASS. Stage 0 awaits independent Team Lead approval; implementation has not begun. See audits/PHASE_6_2_BASELINE_AUDIT.md and phase-gates/PHASE_6_2_GATE.md. Phase 7 remains blocked.

## Stage 1 review checkpoint
Stage 0 user decision APPROVED recorded. Stage 1 design and ADR await Team Lead review. Stages 2–8 are gated. See PHASE_6_2_ACCESS_FORENSICS.md and PHASE_6_2_GATE.md.

## Phase 6.2 Stage 2 checkpoint
Stage 1 user decision APPROVED. Stage 2 implementation passed 79/79 local regression tests and awaits independent review. See phase-gates/PHASE_6_2_STAGE_2_GATE.md. Stage 3 and Phase 7 remain gated.

## Stage 3 checkpoint
Stage 2 user decision APPROVED. Stage 3 fingerprint and cause assessment implemented; 81/81 local tests PASS. Stage 3 awaits Team Lead review. See phase-gates/PHASE_6_2_STAGE_3_GATE.md. Stage 4 remains gated.

## Phase 6.2 Stage 4 checkpoint

Stage 3 user decision APPROVED recorded. Stage 4 privacy and derived export retention implemented. Fresh local regression 83/83 PASS. Stage 4 awaits review. See phase-gates/PHASE_6_2_STAGE_4_GATE.md. Stages 5–8 and Phase 7 remain gated.

## Phase 6.2 Stage 5 checkpoint

Stage 4 user decision APPROVED recorded. Controlled fixtures and local regression 94/94 PASS. See phase-gates/PHASE_6_2_STAGE_5_GATE.md for the scenario matrix and limitations. Stage 5 awaits review. Stages 6–8 and Phase 7 remain gated.

## Phase 6.2 Stage 6 checkpoint

Stage 5 user decision APPROVED recorded. Reporting and local regression 97/97 PASS. Stage 6 awaits review. See phase-gates/PHASE_6_2_STAGE_6_GATE.md. Stages 7–8 and Phase 7 remain gated.

## Phase 6.2 Stage 7 checkpoint

Stage 6 user decision APPROVED recorded. Local benchmark and regression 99/99 PASS. Stage 7 awaits review. See phase-gates/PHASE_6_2_STAGE_7_GATE.md. Stage 8 and Phase 7 remain gated.

## Phase 6.2 Stage 8 checkpoint

Stage 7 user decision APPROVED recorded. Harness integration is ready for Stage 8 review. See [Stage 8 gate](phase-gates/PHASE_6_2_STAGE_8_GATE.md). Phase 6.2 final approval and Phase 7 authorization remain outstanding.

## Phase 6.2 final assessment

Stage 8 user decision APPROVED recorded. Final regression 99/99 PASS. The final gate remains BLOCKED pending section 8.2 per-fixture evidence, restart recovery verification and independent review. See [final assessment](phase-gates/PHASE_6_2_FINAL_REVIEW.md). Phase 7 remains gated.

## Phase 6.2 corrective checkpoint

The user authorized corrective work after the blocked final assessment. Per-fixture assertions and explicit interrupted-attempt recovery are verified locally. Regression 101/101 PASS and benchmark PASS. See [corrective gate](phase-gates/PHASE_6_2_CORRECTIVE_GATE.md). Independent final review is required. Phase 7 remains blocked.

## Phase 7 offline preparation

Phase 6.2 final user approval recorded. Phase 7 projection-only planning is available in `scripts/prepare_phase07_reference.py`. See [offline plan](phase-gates/PHASE_07_OFFLINE_PLAN.json). Live execution is NOT_RUN pending documented permission for automated capture, UTC extraction and retention. Phase 8 remains gated.

## Phase 6.3 — Movement 1

Movement 0 user approval recorded. Contract implementation is ready for independent review. See [gate](phase-gates/PHASE_6_3_GATE.md). Phase 7 stays blocked.

## Phase 6.3 — Movement 2

User APPROVED Movement 1 at 31657da. Provider adapters and local tests are ready for independent Movement 2 review. See [gate](phase-gates/PHASE_6_3_GATE.md). Phase 7 remains blocked.

## Phase 6.3 — Movement 3

Movement 2 user APPROVED. Source registry and deterministic planner are ready for review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 4 follows approval. Phase 7 remains blocked.

## Phase 6.3 — Movement 4

Movement 3 user APPROVED. The orchestrator and local tests are ready for independent review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 5 follows approval.

## Phase 6.3 — Movement 5

Movement 4 user APPROVED. Type compatibility and evidence validation are ready for independent review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 6 follows approval.

## Phase 6.3 — Movement 6

Movement 5 user APPROVED. Normalized result persistence and migration tests are ready for independent review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 7 follows approval.

## Phase 6.3 — Movement 7

Movement 6 user APPROVED at ed613e4. Shared capture fencing is ready for review. Inspect [the gate](phase-gates/PHASE_6_3_GATE.md) and its regression evidence. Movement 8 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 8

Movement 7 user APPROVED at afbd925. Durable media staging and restart verification await review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 9 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 9

Movement 8 user APPROVED at 07322b3. Typed reconciliation awaits review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 10 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 10

Movement 9 user APPROVED at 7c06ece. Access failure strategy awaits review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 11 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 11

Movement 10 user APPROVED at c462aa8. Controlled matrix and regression await review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 12 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 12

Movement 11 user APPROVED at 92e688f. Windows resource measurements await review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 13 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 13

Movement 12 user APPROVED at 0654f60. External validation planning awaits review. See [gate](phase-gates/PHASE_6_3_GATE.md). Movement 14 follows approval. Phase 7 remains blocked.

## Phase 6.3 - Movement 14

Movement 13 user APPROVED at 6c8cc7d. Documentation integration awaits independent review. Run the documentation and source-matrix checks and inspect the [gate](phase-gates/PHASE_6_3_GATE.md). Movement 15 final assessment follows approval. Phase 7 remains blocked.

## Phase 6.3 final assessment

Movement 14 user APPROVED. The [final assessment](phase-gates/PHASE_6_3_FINAL_REVIEW.md) records fresh local evidence and remaining independent review. Phase 6.3 remains PENDING_REVIEW. Phase 7 remains BLOCKED pending approval and external authorization.

## Phase 6.3 review decision

Phase 6.3 PASS. Project Owner approved and a separate AI Team Lead reviewer approved the technical scope at 7e84e3e. No human independent signoff was supplied. Phase 7 may proceed with the httpbin dual-time specification. Phase 7 PASS and independent review remain prerequisites to Phase 8.

## Phase 7 dual-time checkpoint

Both httpbin physical captures and reconciliation succeeded. Phase 7 is PENDING_REVIEW. Complete dedicated interrupted-run recovery verification and independent review before PASS. Phase 8 remains gated. See docs/phase-gates/PHASE_07_GATE.md for evidence.

## Phase 7 final approval

Phase 7 PASS. Project Owner and separate AI Team Lead approved the corrected checkpoint. Independent regression passed 170/170. Phase 8 is eligible to start. See the Phase 7 gate and independent review.

## Phase 8 initial checkpoint

Phase 8 IN_PROGRESS. Daily +1 through +7 day projections use production admission and deterministic child identities. Local regression 171/171 PASS. Dedicated recovery integration tests and real elapsed-time certification remain outstanding. See [gate](phase-gates/PHASE_08_GATE.md).

## Phase 8 revised validation checkpoint

Physical +10 and +15 minute captures reconciled and verified. Regression 172/172 PASS. Seven-day design limits remain enforced. Phase 8 PENDING_REVIEW; Phase 9 remains gated. See the Phase 8 gate for evidence.

## Phase 8 final approval

Phase 8 PASS. Project Owner and separate AI Team Lead approved the revised scope at 88bd7c1. Independent regression 172/172 PASS. Phase 9 may start. Seven-day physical operation remains outside the revised validation scope. See the Phase 8 gate.

## Phase 9 desktop checkpoint

Phase 9 IN_PROGRESS. PySide6 workspace and local projection submission are available through scripts/run_tmo_desktop.py after installing the desktop extra. Regression 173/173 PASS. Operational dispatch, recovery controls, native Windows verification and review remain pending. See the Phase 9 gate.

## Phase 10 owner sequencing exception

The Project Owner authorized Phase 10 packaging while Phase 9 native acceptance and independent approval remain pending. Phase 9 remains IN_PROGRESS. Carry its outstanding checks into release certification. Initial Windows onedir build and frozen Chromium/SQLite/Qt smoke passed. See the Phase 10 gate.

### Phase 10 packaged validation follow-up

Frozen and copied-distribution smoke, two-process persistence and duplicate-claim protection, sampled resources, and 178 regression tests passed. See the Phase 10 gate for evidence and limitations. Clean Windows validation, packaged failure/recovery and independent review remain open.

Phase 10 corrective acceptance is documented in the DevGuide and Harness. The packaged local failure probe passed. Clean VM, full packaged workflow recovery and independent review remain open. See the Phase 10 gate.

Phase 10 continuation checklist is in the DevGuide and Harness. Packaged staged-document recovery passed across two processes. Clean Windows, full browser recovery and remaining privacy/resource checks are open. See the Phase 10 gate.

Phase 10 source dispatcher validation and staged screenshot verification passed. Regression 183/183, frozen probes passed. Clean Windows and remaining acceptance checks are open. See the gate.

Phase 10 authorized retry and uncertain reconciliation corrections passed local tests and 189/189 regression. Frozen smoke and primitive probes passed. See the gate for remaining clean VM, target resource/privacy and independent approval.

Phase 10 local GUI lifecycle, isolated ACL summary and source Chromium resource measurements passed. Clean VM and target hardware acceptance remain open. See the Phase 10 gate.

Phase 10 clean Windows acceptance was waived by the Project Owner. Clean VM testing remains NOT_RUN. Local privacy, target resource evidence and independent approval remain open. See the Phase 10 gate.

Phase 10 packaged privacy and constrained job-budget tests passed. Actual 4 GB machine behavior remains unverified. See the gate for scope and independent review requirements.

Phase 10 owner scope revision accepts a 4 GiB application process-tree commit budget. Clean Windows remains waived. Complete contained resource tests, build provenance and independent review before closure.

Phase 10 revised resource criterion and build provenance are verified. See the gate for contained test results and remaining independent review.

Phase 10 technical review APPROVED at fa974a8. Await separate Project Owner closure. See the gate for the reviewed scope and limitations.

Phase 10 PASS. Project Owner approved closure after independent AI technical review. Phase 11 release certification is eligible. Phase 9 native accessibility checks remain deferred to release. Clean Windows was waived.

Phase 9 interactive keyboard traversal, Narrator speech, actual display scaling and dialog focus restoration are waived by the Project Owner. Retain historical NOT_RUN results. Phase 9 requires independent review of the revised scope and owner closure. Phase 11 release certification does not require the waived checks.

Phase 9 revised-scope independent AI technical review APPROVED. Record separate Project Owner closure before marking Phase 9 PASS.

Phase 9 PASS. Project Owner approved closure after distinct AI technical review. Manual accessibility checks remain waived. Phase 11 release certification is eligible to start.


### Phase 11 release verification

Local build, regression and packaged probes passed. Release remains BLOCKED / NOT_CERTIFIED pending the Phase 6.1 HTTP gate decision, final GitHub checkpoint verification and distinct independent release review. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md) and [release certification](RELEASE_CERTIFICATION.md). Preserve the recorded scope waivers and historical evidence.


### Phase 11 corrective review follow-up

Phase 6.1 HTTP authorization separation was corrected at 746a926 and independently APPROVED. Phase 11 technical review APPROVED the corrected source and packaged executable. Regression passed 190/190. Record the separate owner release decision before certification. Earlier blocked results remain historical. See [Phase 11 gate](phase-gates/PHASE_11_GATE.md).


### Phase 11 release closure

Project Owner APPROVED at 2026-12-28T02:39:44.100213+00:00. Phase 11 PASS, release CERTIFIED for the documented scope. Independent technical approval and corrective build evidence are recorded in the [Phase 11 gate](phase-gates/PHASE_11_GATE.md). Waived checks remain NOT_RUN.


## Local time and viewport resource correction

New GUI targets are entered in machine local time or with an explicit offset. Resolve the selected date using local timezone rules, show the UTC instant before confirmation and persist both representations. Reject past and over-seven-day targets. Ambiguous local times require an explicit offset.

Projection classification uses DOM and viewport evidence. Preserve critical layout and editorial dependencies, distinguish degradable resources and nonblocking integrations, and retain requested/effective strategy on failure. Keep the existing origin guard. See docs/next/v5/timezone-resource-correction/REVIEW_AND_GATE.md and its live evidence. Product Owner progression is pending.


## Extended vertical projection capture

New submissions can select VIEWPORT, FULL_PAGE or EXTENDED_VIEWPORT (default height 2400 px). The setting applies to immediate projection; future observation retains its configured viewport. Preserve native pixels, immutable artifacts, provenance and SHA-256. Extended capture clamps to document height. Full-page lazy loading uses bounded scrolling and fails when limits are exceeded. See docs/next/v5/vertical-capture-correction/REVIEW_AND_GATE.md for the independent review, evidence and limitations.

## Storage visibility correction

Capture Workspace exposes existing storage paths, verification and filesystem actions. Preserve the storage architecture and use verified artifact records. Windows demonstration and independent review are recorded in docs/next/v5/storage-visibility/REVIEW_AND_GATE.md.

## Reconstruction intent

Capture Workspace explicitly selects projection plus future observation or future observation only. Confirm the operations before submission. Drafts remain unscheduled. See docs/next/v5/reconstruction-intent/REPORT.md.


## Phase 12.10 K-isolation correction

Scoped correction implemented and reviewed by AI. See [correction report](evidence/phase1210_correction/CORRECTION_REPORT.md) for evidence and limitations. Changes remain uncommitted.

## Phase 12.10 gate closure

Scoped gate PASS recorded in docs/phase-gates/PHASE_12_10_GATE.md. Owner authorized progression. Changes remain uncommitted. No subsequent phase or release is defined by this closure.

## Local evidence and Git checkpoints

Generated PNGs, raw regression logs, the source diff and local-path diagnostics remain on the original machine and are excluded from Git. SHA256SUMS.json records their original hashes. Regenerate synthetic images with scripts/simulate_phase1210.py into a new output directory. The historical simulation and replay scripts target the pre-correction baseline 6ac439d; use that revision for reproducing the original failure. The current regression test is tests/unit/test_knowledge_scope.py.

## Phase 12.10 packaging readiness

Local clean-worktree build and packaged smoke passed. See docs/evidence/phase1210_packaging/REPORT.md. The detached build worktree and distribution remain under work/. Release certification remains pending.

## Phase 12.11.2 handoff

Review [gate results](audits/phase1211_2/GATE_RESULTS.md), [tests](audits/phase1211_2/TEST_REPORT.md) and [scoped AI reviews](audits/phase1211_2/AI_REVIEWS.md). To check the original local capture without mutation, set TMO_PHASE_1211_1_ROOT to its storage root and run python -m unittest tests.unit.test_historical_semantic_diagnostic. No external capture is required.
