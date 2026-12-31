# Rodrigo - Independent review of model integration

## Scope and evidence

Independent AI review of phases A-C, source inspection and focused local tests.
Base HEAD c3bced8710eee40f94e3f92b6421ea063f0abffa. Changes are in the working
tree. The commit does not identify the uncommitted implementation.

## Findings

- The model registry and explicit specification are implemented in
  temporal_models.py. The rule has an effective time, knowledge timestamp,
  reference and version. Selection uses T and K. Disabled, unavailable and
  late knowledge cases stop execution.
- pixel_projection.py consumes the model operations as actual layer
  transformations. Replay binds the request specification and recomputes the
  output. pixel_reconciliation.py checks the reflected region pixels against
  the selected source version and binds the output hash.
- projection_export.py reads verified projection bytes and writes the
  destination. It has no scheduler or cancellation call. The integration test
  verifies the same scheduled job identity and target after export and reopen.
- The source UI continues to default to preservation. Model selection is
  currently available through the programmatic request contract.

## Initial review finding (subsequently corrected)

The projection's source assumption and workspace label describe all outputs as
unchanged preservation even when REFLECT_X executes. Update the displayed
assumption and label for an effective transformation, and preserve replay
compatibility for older manifests. Keep the observation factual state separate.

## Local verification

PYTHONPATH=src python -m unittest tests.unit.test_temporal_models
3 tests OK.

PYTHONPATH=src python -m unittest tests.integration.test_temporal_projection.TemporalProjectionTests.test_model_export_preserves_scheduled_observation_and_reconciles tests.integration.test_temporal_projection.TemporalProjectionTests.test_explicit_observation_cancellation_is_separate
2 tests OK. The integration uses a local browser fixture and controlled clock.

The tests demonstrate two target coordinates, actual pixel change, replay,
disabled model, reconciliation and independent export. Full regression is
reported separately by the implementation owner. No external capture was run.

## Follow-up and decision

APPROVED for the scoped A-C integration in the current working tree. The initial
assumption and label finding was corrected. pixel_projection.py now supplies
SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE for REFLECT_X, v5_reconstruction.py
publishes the composition assumption, and v5_workspace.py uses a neutral
projection label. Unit tests assert the distinct assumptions and raster evidence.

Reran the three temporal-model unit tests and the two named integration tests
above after the correction. All five passed in 22.422 s. Qt mirrored() emits a
deprecation warning. No external capture was run. Full regression and the final
commit remain the implementation owner's evidence. This approval covers the
explicit deterministic reflection rule and export lifecycle isolation only.
The default remains preservation and model selection is programmatic. No general
foresight capability or human approval is established by this review.

## Phase D closure

Reviewed the implementation owner's final regression log at
%TEMP%/tmo-model-regression-final.log. Its unittest summary reports 351 tests in
387.632 seconds, OK, with no failures or errors in the summary. The log includes
Qt mirrored() deprecation warnings. This is a review of the supplied run log,
not a second independent full-suite execution. Focused tests were rerun above.

Phase D verdict: APPROVED for the scoped deterministic model execution and
observation lifecycle isolation, subject to the implementation owner's final
commit and Product Owner progression decision. Base HEAD was
c3bced8710eee40f94e3f92b6421ea063f0abffa; the reviewed changes were uncommitted.
No external capture or general foresight capability is established by this run.
