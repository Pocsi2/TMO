# Phase 0 — Temporal composition audit

Baseline fe61ea8. No engine changes in this audit.

## Actual path

FilesystemWorkspace.create_request → CapturePipeline.submit/register_observation → ReconstructionWorker.run → SnapshotReconstruction.perform → carry_forward. The latter uses ObservationService.browser and ScopedPlaywrightCapture with a scoped proxy, host admission and a shared browser lock. Resource callbacks record classification and status. After capture, read_bounded and inspect_png validate the screenshot and SHA-256. In carry_forward, the loop publishing source.png and projection.png supplies the same content bytes to publish_once. The manifest labels this carry-forward/1. verify_carry_forward explicitly requires the source and projection hashes to match.

The legacy target snapshot path in perform also publishes registered PNG bytes. There is no resource-level renderer in either path. The source browser renders HTML once. Resource diagnostics do not include a complete set of independently stored visual assets, DOM layout, stacking, or compositing instructions.

FilesystemWorkspace.select_file reads persisted artifacts; TemporalNavigator and CaptureTimeline retrieve verified versions without capture. CapturePipeline.poll_schedule and ObservationWorker dispatch the independently authorized future observation through ObservationService. Reconciliation verifies both PNGs, compares pixels and publishes the observed bytes as its result. It does not identify individual changed resources.

## Reuse and gaps

| Component | Reuse | Gap |
|---|---|---|
| Browser and vertical_capture | Existing viewport, bounded scrolling and resource classification | Need verified resource content and layout evidence for independent rendering |
| v5_snapshots | Bounded reads, atomic publication, PNG inspection | Separate source and composed digests and verification |
| domain/temporal_media.py | Existing dependency ordering and alternatives | Separate model, not connected to v5 page composition |
| SQLite event store and history | Durable events, replay and capture claims | Persist composition decisions and provenance |
| v5_observation | Independent scheduling and integrity checks | Resource comparisons need factual inventories |
| Qt workspace and navigator | Verified image display and read-only navigation | Show composition status, manifest and independent source |

## Proposed changes

Add a bounded resource model and renderer under application/domain, integrate with v5_reconstruction and browser evidence collection, update verification and recovery, extend v5_observation comparison and Qt inspection. Preserve legacy artifacts and scheduling semantics. Existing temporal projection, browser, vertical capture, recovery and GUI tests provide regression coverage. Add deterministic resource-level composition tests, missing dependencies, changed rules, pixel comparisons and real browser integration. Arbitrary CSS and JavaScript cannot generally be replayed from a resource list; unsupported layouts must block explicitly. A re-encoded screenshot alone cannot establish composition.

## Feasibility and acceptance boundaries

1. A trusted target-bound snapshot can establish the identity of a supplied image. Its copy remains a snapshot retrieval, outside resource composition acceptance.
2. A deterministic supported composition requires explicit canvas and viewport, ordered layers with positions, clipping and opacity, verified local asset bytes and hashes, and target-bound selection rules. Text requires pinned fonts, styles, shaping and rendering environment or pre-rendered verified text layers. Record the source observation and the carry-forward assumption for each selected layer. Missing critical inputs block rendering. Optional fallbacks require explicit recorded decisions.
3. An arbitrary mutable URL with JavaScript, CSS, remote fonts and dynamic content has unknown target state. Today's resource inventory cannot establish future DOM, layout, or content. Browser screenshot bytes and request diagnostics cannot reconstruct individual layers. Until a supported layout and asset capture path is implemented, block resource composition for such pages. Do not treat screenshot slicing or re-encoding as independent composition.

The acceptance fixture must supply independently verified layers and a deterministic layout. Changing a layer or composition rule must change normalized rendered pixels in a known region. Verify output dimensions, pixel comparison, layer decisions, source integrity and restart recovery. A resource inventory alone cannot pass this gate. Live URL support requires separate evidence of actual extracted assets and layout fidelity for the supported class.

## Gate

Initial review REJECTED for missing feasibility boundaries. The additions above address the findings. Esteban independently re-reviewed the updated audit and issued APPROVED for Phase 0. Product Owner authorization is required for Phase 1. The supplied Phase 6 test specification ends at 'A'; request the remainder before claiming complete acceptance coverage.
