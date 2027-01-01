# Phase 12.11 final report
Source a7b07d28fbb62db13867c0413af2ddf3e3ea4f7b, branch feature/phase-07-live-verification.

The implementation extends the existing pixel-first compositor with a bounded causal scene model. It supports preservation, declared visibility changes and bounded movement, deterministic dependency ordering, persisted rule revisions, K filtering and source-bound replay. Independent factual observation and the scheduler remain separate.

Evidence is in docs/evidence/phase1211. fixture-final contains a local Chromium/Qt integration run, event trace, image artifacts, manifests and workspace screenshot. The accelerated clock and loopback website are test fixtures. No external observation was made. BUILD_MANIFEST.json binds the Windows executable to the exact clean source. FROZEN_SMOKE.json records the packaged offline smoke result.

The implementation has scoped AI approvals from Rodrigo and Esteban. Human acceptance and release authorization remain with the Product Owner. No release was published. Review limitations and the final regression outcome are recorded in PHASE_12_11_GATE_RESULTS.md.

## Verification and decision
The clean serial regression passed 416 tests in 459.685 seconds. The clean Windows build and frozen offline smoke passed, including causal scene replay. The exact executable SHA-256 is 04c7b2202109f842e58d019f3e8f2945fb6669d01ef056bd88d0b1da72b567a5. The build manifest and smoke result are copied into the evidence directory. The executable remains under work/phase1211/dist-final/TMO-NEXT/TMO-NEXT.exe.

The first regression run had one supervisor timeout while building. A second contended run was stopped after a supervisor test failed. The serial run is the final result. No cause was conclusively established for the earlier failures.

No external capture or human interactive acceptance was performed. Qt was tested offscreen on Windows. Recommend owner acceptance of the scoped implementation before release. A durable knowledge watermark is an outstanding improvement for new historical queries under wall-clock rollback.

PHASE STATUS: BLOCKED (release readiness)
IMPLEMENTATION REVIEW: APPROVED (scoped AI)
PRODUCT OWNER AUTHORIZATION: PENDING (release)
