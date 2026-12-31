# Temporal model correction - phase gates

## Baseline

HEAD c3bced8710eee40f94e3f92b6421ea063f0abffa. The working tree contains
pre-existing uncommitted changes. No new commit was created. HEAD does not
identify the complete implementation.

## A - PASS

Root cause: the prior export explicitly selected carry-forward and cancelled
the registered observation in its finally block. No model discovery was
performed. The versioned contract is in
[TEMPORAL_MODEL_EXECUTION_CONTRACT.md](../TEMPORAL_MODEL_EXECUTION_CONTRACT.md).
Rodrigo and Esteban reviewed the design and final implementation.

## B - PASS

projection_export.export_projection reads a verified historical artifact and
publishes a new destination without modifying the observation lifecycle.
The temporal navigator exposes the export action. The scheduler is unchanged.
Explicit cancellation remains a separate authorized command.

## C - PASS

The request API accepts an explicit versioned temporal model specification.
Discovery and selection precede execution. The supported transformation
reflects opaque unmasked regions horizontally at an authored effective time.
The rule recording time must not follow K. The compositor consumes the
operations and reconciliation verifies transformed pixel provenance.
Preservation remains the default. No simulation is executed.

Tests use two target times, a nonsymmetric fixture, replay, a disabled-model
negative control, invalid knowledge cutoffs, and a local Chromium integration
with export, reopen, unchanged scheduled job, explicit cancellation and
reconciliation. Model selection is available through the request API.

## D - PASS

Command: `PYTHONPATH=src python -m unittest discover -s tests`
Result: 351 tests OK, 387.632 s, Windows / Python 3.14.
Log: %TEMP%/tmo-model-regression-final.log.
Review decisions: [Rodrigo](RODRIGO_MODEL_INTEGRATION_REVIEW.md),
[Esteban](ESTEBAN_MODEL_INTEGRATION_REVIEW.md). Both are independent AI
reviews of the scoped implementation. Product Owner progression is separate.

## Changed files for this correction

- application/temporal_models.py, application/pixel_projection.py
- application/temporal_compositor.py, application/pixel_reconciliation.py
- application/v5_pipeline.py, application/v5_reconstruction.py
- application/v5_observation.py, application/projection_export.py
- gui/temporal_navigator.py, gui/v5_workspace.py
- tests/unit/test_temporal_models.py, tests/integration/test_temporal_projection.py
- This report, contract and independent review records

## Limits

Rule references and recorded times are supplied by the caller and are not
independently authenticated. Reflection is limited to opaque unmasked regions.
Movement, separate region evolution and scenario simulation are unavailable.
No model can establish factual future website content. The GUI shows evidence
and export; model specification is provided through the application API.
Qt mirrored() deprecation warnings remain. Tests use local fixtures; no
external capture was initiated for this correction.

Phase D independent decisions: Rodrigo APPROVED and Esteban APPROVED for the local deterministic scope. Each reproduced five focused tests and reviewed the full-suite log. The full suite was run by the implementation owner.
