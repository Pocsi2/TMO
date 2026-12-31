# TMO Event Catalog

Events are append-only and have unique IDs. Event schema version starts at 1. `occurred_at_utc` is when the domain event took place; `recorded_at_utc` is when it was appended; `append_sequence` is a monotonic durable store sequence assigned in the same transaction. The envelope carries request/aggregate ID, correlation ID, optional causation ID, JSON payload, and idempotency key where a retry/delivery may repeat.

| Event | Required payload | Causal predecessor | Invariant / effect |
|---|---|---|---|
| `CaptureRequested` | Original URL, normalized URL, target UTC, acceptance anchor, input timezone/offset, policy version | None | Inserted in same SQLite transaction as schedule and immediate projection; visible as committed only with all three |
| `CaptureScheduled` | Target, frozen window start/end, schedule policy version | `CaptureRequested` | Exactly one initial schedule per request; same atomic transaction as request/projection |
| `ProjectionGenerated` | Projection ID, algorithm/renderer versions, logical digest, provenance refs | `CaptureRequested` and `CaptureScheduled` | Immediate; no browser/network operation; artifact and event committed atomically with request and schedule |
| `CaptureDue` | Attempt ID, due/window check timestamp | `CaptureScheduled` | Only inside window |
| `CaptureStarted` | Attempt ID, Playwright version, viewport, physical start UTC | `CaptureDue` or retry schedule | One attempt start per attempt ID; start is within frozen window |
| `MediaCaptured` | Attempt ID, capture UTC, final URL, format/dimensions, temporary artifact ref | `CaptureStarted` | Actual Playwright screenshot bytes required |
| `MediaStored` | Attempt ID, durable path, size, write completion UTC | `MediaCaptured` | Atomic disk write completed |
| `MediaVerified` | Attempt ID, SHA-256, verified size, `verification_result=PASS`; atomic media path/size/hash/capture timestamp metadata | `MediaStored` | Hash is calculated from stored bytes; event and matching metadata commit together |
| `CaptureCompleted` | Exact immutable `ObservationArtifact` payload including attempt, original/final URL, actual capture UTC, browser/viewport, PNG dimensions, size, SHA-256, and durable path | `MediaVerified` | Success only with a verified on-disk PNG; artifact row and event commit atomically |
| `ProjectionReconciled` | Reconciliation ID, request/projection/observation IDs, projection rule version, observation/target/capture UTC, signed deviation, integrity status, provenance, outcome, findings | `ProjectionGenerated`; also `CaptureCompleted` when an observation exists | Exact immutable reconciliation artifact committed with event; neither source artifact changes |
| `CaptureWindowMissed` | Frozen window, detection UTC, reason | `CaptureScheduled` | No fabricated/backdated observation |
| `CaptureFailed` | Attempt ID, stage, error category/message, start/finish | `CaptureDue` or `CaptureStarted` | Failed attempt remains in history |
| `CaptureRetryScheduled` | New attempt ID, policy, retry time, prior attempt ID | `CaptureFailed` | Retry provenance retained; the next `CaptureDue` causally depends on this event; retry time must remain inside the original window |
| `CaptureRecoveryStarted` | Recovery run ID, prior interrupted state | Prior incomplete attempt | Recovery is idempotent |
| `CaptureRecoveryCompleted` | Recovery run ID, recovered result | `CaptureRecoveryStarted` | No duplicate capture or completion |
| `ReconciliationFailed` | Reconciliation ID, request and available projection/observation references, failure category/reason, rules version | Available request/projection/observation events | Exact immutable failure record; original artifacts remain queryable |

Schema migration 6 adds `reconciliation_records`. Identical repeated comparisons return the prior immutable record; a later change in artifact integrity or outcome creates a new record linked to the same source artifacts.

Events are not updated to reflect later state. Derived status is a read-model projection of the event stream. For events that involve a filesystem artifact and SQLite event, recovery tests define the atomic boundary and incomplete-write classification.

Phase 5 adds schema migration 5 and the `observation_artifacts` table. A `CaptureCompleted` event cannot be appended without an exactly matching factual observation artifact causally dependent on a verified media event for the same attempt. Screenshot bytes are written to a temporary file, flushed, atomically renamed without replacing an existing attempt path, then reread and hashed. The filesystem write and SQLite transaction cannot share one atomic commit; an orphaned file after a database failure is not an observation and is recoverable by reconciliation/cleanup.

## Atomic request acceptance and replay

The pure projection is calculated before the write transaction. A single SQLite transaction inserts `CaptureRequested`, `CaptureScheduled`, `ProjectionGenerated`, the immutable projection artifact, and their causal edges. `commit_capture` reports success only after SQLite acknowledges that transaction. A rollback or process failure before commit leaves no accepted request; an uncertain client retry with the same idempotency key returns the already committed result or safely retries the full transaction. Read-model recovery cannot expose a partial request because the transaction is indivisible.

Every event has a monotonically increasing durable append sequence in addition to occurrence and recording timestamps. Replay takes a required `recorded_at_cutoff` and reconstructs the state known at that time, folding by append sequence. A late recovery event may have an old occurrence time but is excluded from cutoffs before it was recorded. For each dependent event, replay verifies its causal predecessors are included in the snapshot. Timeline views can sort the included events by occurrence time but show recorded time as well; this display order does not change replay semantics.
