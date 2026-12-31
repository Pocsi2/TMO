# Carry-forward resolver implementation

- src/tmo/application/v5_reconstruction.py resolves registered snapshots first and invokes the existing scoped Playwright browser only for a new authorized carry-forward request when no exact snapshot exists.
- src/tmo/application/capture.py records bounded, query-stripped resource references and checks visible broken images. Failed document, stylesheet, image, font or script requests block projection.
- src/tmo/application/v5_pipeline.py records the independent states and prevents cancellation during an active source capture.
- src/tmo/application/v5_observation.py compares verified inputs and commits a separate reconciliation artifact.
- src/tmo/gui/v5_workspace.py requests projection in the primary action, shows provenance and opens the verified image.
- Source start, completion and resolved-input events bind the source operation, target, hash and time. Recovery validates this chain and both PNGs.

A browser load cannot prove all future or dynamically hidden resources are complete. Cross-origin resources remain subject to the existing scoped authorization guard. Unavailable required resources block projection.

Implementation commit: `408eae922444266db8e84104ce9ffbfeec931caf`. Evidence: `work/projection-evidence-a1dcdfcc8e5b43acadefc7e597deed96/proof.json`.

