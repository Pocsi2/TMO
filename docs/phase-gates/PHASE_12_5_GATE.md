# Phase 12.5 — Lifecycle isolation

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

Completion now requires VERIFYING and calls verify_published before emitting verified events. Recovery verifies persisted artifacts and advances through the required states. Carry-forward records rendering and verification transitions. Export reads a verified version and writes only the chosen destination. Cancellation remains a separate command.

Rodrigo identified the premature completion path in the supplied code. A focused evidence review approved the completion guard and recovery correction after 15 tests passed. The reviewer found no scheduling status contradiction after distinguishing request acceptance from scheduling status. Review used supplied code and evidence.

Tests include test_completion_requires_verified_published_artifact, crash recovery, and the local Chromium export and reconciliation integration. Qt navigator close now accepts the close event directly after stopping its timer. A Windows offscreen test hung at the superclass close handler; the focused test passed after this change.

## Review decisions

Rodrigo, separate Codex review session, supplied code and evidence only.

Phase 12.2 APPROVED for the implemented model contracts. Rule authenticity remains a caller responsibility.
Phase 12.3 APPROVED for supplied version resolution and replay. Cross-request discovery and independent authentication of manifests remain outside scope.
Phase 12.4 APPROVED after horizontal adjacency support was added.
Phase 12.5 APPROVED for scoped lifecycle after completion verification, recovery transitions and the legacy renderer evidence were reviewed. The historical carry-forward/1 source published identical bytes to both paths. A targeted test accepts identical bytes and rejects corruption.

The reviewer used supplied evidence without independently executing repository commands. The implementation owner ran the tests.

