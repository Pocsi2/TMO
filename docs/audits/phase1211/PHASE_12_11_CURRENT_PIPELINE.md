# Phase 12.11 current pipeline

## Active pixel workflow

1. gui/v5_workspace.py:293,335 submits the selected workflow to CapturePipeline.submit in application/v5_pipeline.py:32. Authorization and durable observation registration are managed at :135 and :171.
2. v5_pipeline.materialize (:224) coordinates reconstruction. v5_reconstruction.SnapshotReconstruction.carry_forward (:89) obtains the authorized source and calls create_pixel_projection near :185.
3. application/pixel_projection.py:128 extracts source regions via pixel_decomposition.extract_regions (:60), creates PixelRegionVersion records and persists them. Region identity includes capture scene and crop geometry.
4. render_pixel_versions (:44) reads and verifies metadata, excludes post-K candidates, resolves with pixel_temporal_resolver.resolve_versions (:88), and verifies selected pixel assets. It invokes temporal_models.execute_temporal_model (:61).
5. temporal_compositor.compose (:44) rasterizes layer operations. Projection metadata records selected versions, decisions, model and hashes. v5_reconstruction verifies the source-bound result and persists artifacts.
6. Independently, v5_observation.ObservationService dispatches authorized jobs (:70), commits factual evidence (:289), and reconciles (:314). pixel_reconciliation.compare_versions (:68) compares verified pixel evidence. Capture timing is independent of projection rendering.
7. gui/v5_workspace.py:574 reads and displays verified artifacts and provenance. The temporal navigator (:523) and HistoryReader.seek read stored records without initiating capture.

## Existing alternate domain

domain/temporal_media.py defines TemporalMediaComposition, MediaNode, MediaDependency and MediaAlternative. topological_order (:228) rejects cycles and resolve (:249) propagates availability. infrastructure/sqlite_composition_store.py:110 queries recorded and valid time. application/composition_service.py creates a pending composition. This domain is not the active pixel scene evolution evaluator.

## Boundaries

The pixel compositor's dependencies describe resource loading. They do not encode event causation or determine rule execution. Paint order is distinct from causal evaluation order. Current transform specs record an effective instant and rule recording time, but have no general rule history or temporal scene graph. Source-bound replay validates the original crop layout. An evolved scene would need a separate versioned replay binding while keeping the historical path unchanged.
