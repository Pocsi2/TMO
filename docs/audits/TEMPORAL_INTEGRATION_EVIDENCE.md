# Temporal resolution integration evidence

## Scope

Integrated the recorded per-region temporal classifications into the existing
read-only navigator. The displayed summary comes from the committed composition
evidence. Legacy manifests without classifications are explicitly identified.
The existing resolver selects by T and K; reconciliation preserves the separate
projection and factual artifacts. No scheduler behavior changed.

## Verification

- Full regression: `PYTHONPATH=src python -m unittest discover -s tests`
  346 tests OK, 372.270 s, Windows, Python 3.14.
- Focused integration: 15 tests OK including Chromium, Qt navigation,
  projection, observation, reconciliation and no browser invocation on seek.
- Local fixture evidence was generated separately with
  `test_reconcile_compares_real_browser_resource_versions`.
  Its controlled test clock advances to dispatch; this does not establish
  physical timing or external website capture.

Evidence root (local temporary directory, not committed)
`C:/Users/HP/AppData/Local/Temp/tmo-integration-evidence-eb6362a1-a3f9-4dd9-ada7-aac2ee42314b`.

Capture `a7463f9a-f046-4913-aabd-93ee4cc3d6ee`, 1280 x 800:
- projection/projection.png SHA-256 b257d7b553341a03ec5502988fa08d46cc51ba49170b1b7ff5115253a97018c0
- projection/source.png SHA-256 4f7507e57586ccd3b639f4e8aed4dac4ad48e6dedcd11468c29a889008b1bafb
- observation/observed.png SHA-256 e07c584f2eb105469ec5052f12761506a66d5c609947e5d0d17454ccd55eb652
- projection-navigator.png shows the Qt viewer in offscreen mode. Fonts in
  that environment rendered as boxes. Native visual acceptance remains open.

## Review

Rodrigo APPROVED local integration in
`docs/audits/RODRIGO_TEMPORAL_INTEGRATION_REVIEW.md`.
The reviewer ran focused tests, and did not repeat the full suite.
The UI seeks recorded states by knowledge cutoff. Arbitrary T/K editing is
not provided. External capture and physical timing are outside this evidence.
Product Owner progression remains a separate decision.
