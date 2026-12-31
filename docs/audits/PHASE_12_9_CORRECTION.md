# Phase 12.9 corrective integration

Baseline and incident: PHASE_12_9_BASELINE.md. Owner authorized the minimal integration with "avanza, integra todo lo necesario".

The existing GUI now exposes DECLARED_REGION_SWAP_MODEL alongside preservation and reflection. The rule reference, effective instant and optional recorded instant use the existing model validator. Empty recorded time uses the local physical clock. Future recorded times and naive timestamps are rejected. Geometry is validated by the compositor at execution. The confirmation shows the model and rule; artifact metadata shows the executed model, classification and K.

The normal submit path persists the specification and registers the authorized observation. K is established at source resolution, not supplied as a future clock value. No scheduler or historical incident was changed.

Regression: PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, python -m unittest discover -s tests: 361 passed in 398.704 seconds before the final metadata display change. After that change, five focused GUI and local Chromium integration tests passed. The swap integration uses local fixture and test clock, not a public future observation. No new external capture was made.

Review scope: visible requirements of the truncated supplied harness. Native Windows visual inspection and complete later gate criteria remain unverified. Independent release approval is not claimed.

## Review and gate

Separate AI evidence review: APPROVED for the visible integration scope. The reviewer did not independently execute commands or inspect the native GUI. See docs/evidence/phase129/esteban-review.txt.

Phase 12.9.1 implementation scope: PASS with scoped evidence review. Full Phase 12.9 closure remains unverified because the supplied harness ends during Gate 12.9.1. No release was published for this change.
