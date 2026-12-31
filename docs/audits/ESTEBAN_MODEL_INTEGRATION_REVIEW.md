# Esteban - independent model integration review

## Verdict

APPROVED for the reviewed A-C implementation scope. This is a separate AI
technical review. Phase D remains subject to the implementer's full regression
result and Product Owner progression. No human signoff is implied.

## Evidence inspected

- temporal_models.py provides explicit versioned preservation and reflection
  contracts. Discovery and selection run in execute_temporal_model. Other
  model families remain unavailable. An authored rule is checked against K;
  target T determines REUSE or REFLECT_X.
- pixel_projection.py invokes the existing T/K resolver, executes the model,
  passes its region operations to the compositor and binds the output hash.
  Reflection rejects masked or non-opaque regions. Replay binds the requested
  specification and recomputes output; old manifests retain their legacy path.
- v5_pipeline.py persists an explicit model request and checks idempotency.
  v5_reconstruction.py forwards it and verifies replay against the request.
- pixel_reconciliation.py checks projected hashes and validates reflected
  pixels against the source region before comparison.
- projection_export.py reads verified bytes and writes an exclusive destination.
  It has no observation cancellation or scheduling call. The GUI delegates
  export to that function.

## Reproduced

PYTHONPATH=src python -m unittest tests.unit.test_temporal_models

3 tests OK. The fixture checks two targets, real pixel changes, replay,
preservation, disabled execution, a late-recorded rule and unavailable models.

PYTHONPATH=src python -m unittest tests.integration.test_temporal_projection.TemporalProjectionTests.test_model_export_preserves_scheduled_observation_and_reconciles tests.integration.test_temporal_projection.TemporalProjectionTests.test_explicit_observation_cancellation_is_separate

2 tests OK. The local browser test verifies durable job identity and target
through export and reopen, then observes and reconciles using a test clock.
Explicit cancellation is exercised separately. Qt reports mirrored deprecation
warnings; the operations succeeded in this environment.

## Limits

The transformation is an explicitly authored deterministic rule, with supplied
rule reference and recorded time. The implementation does not independently
authenticate that reference or discover future website content. Only opaque,
unmasked reflection is supported. Movement, separate region evolution and
simulation are unavailable. Model selection is exposed through the application
request API; the GUI currently exposes evidence and export. The fixture does
not establish external capture or physical timing. No full suite was repeated
by this reviewer. No production code was modified by this reviewer.

Repository HEAD c3bced8710eee40f94e3f92b6421ea063f0abffa at review time.
The reviewed changes are in the working tree; HEAD alone does not identify
the reviewed implementation.

## Follow-up after assumption correction

APPROVED for the scoped correction. The compositor now records
SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE when REFLECT_X actually executes.
The source manifest takes its assumptions from the composition, and the
navigator displays the source assumptions and exposes the model evidence.
Before the effective coordinate, REUSE retains the carry-forward assumption.

I reran the three temporal model tests and the two local integration cases
listed above after the correction. All five passed. The tests assert the
assumption for both target cases, replay and reconciliation, and the unchanged
scheduled job after export. Qt mirrored deprecation warnings remain.
The complete regression is the implementer's separate Phase D evidence.

## Phase D closure review

APPROVED for the local regression and independently reviewed A-C scope.
The implementer's final log at %TEMP%/tmo-model-regression-final.log ends
with 351 tests in 387.632 s, OK. Its SHA-256 is
6a3fbab38e9a9e9ef665e6c9da33273218ba1fd1225780fc7edba7c18bf26230.
The log contains Qt mirrored deprecation warnings. The reviewed source files
had modification times before the log completion; this is supporting evidence,
not a cryptographic binding of the entire working tree to the run.

The reviewer reproduced the three model tests and two local integration
cases after the assumption correction. The full regression was reviewed from
the implementer log and was not independently rerun. HEAD is
c3bced8710eee40f94e3f92b6421ea063f0abffa with uncommitted changes.
A clean commit or recorded tree digest is needed to bind the run to an
immutable revision.

The scope covers explicit deterministic reflection, preservation, local
export isolation, replay and reconciliation. It does not establish knowledge
of future web content, native packaged GUI acceptance, external site behavior,
physical timing under load or human approval. Product Owner advancement remains
a separate decision. No production changes were made by this reviewer.
