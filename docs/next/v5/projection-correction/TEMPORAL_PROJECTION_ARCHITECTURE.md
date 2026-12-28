# Temporal projection correction

New primary GUI submissions authorize an immediate source capture and a separately scheduled factual observation. A verified target-specific snapshot takes precedence. Otherwise the current screenshot is held constant as a projection under SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET. This is a carry-forward assumption and cannot establish future page content.

Existing requests retain their original flags. Drafts remain non-projecting. No historical capture is rewritten. The source must precede the target. Source capture and future observation share a serialized browser lock. Cancellation is refused while a source capture is physically in progress and can be retried after it completes.

The existing event store, scheduler, browser guard, media writer, SQLite and filesystem UI remain in use. A blocked projection leaves the authorized observation scheduled. Reconciliation preserves both inputs and records a pixel comparison and a new copy of the factual image.

Implementation commit: `408eae922444266db8e84104ce9ffbfeec931caf`. Evidence: `work/projection-evidence-a1dcdfcc8e5b43acadefc7e597deed96/proof.json`.

