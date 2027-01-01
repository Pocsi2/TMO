# Gate 12.9.3.1 — Temporal model execution contract

PHASE STATUS: PASS (contract scope)
IMPLEMENTATION REVIEW: APPROVED (separate AI source review, Esteban role)
PRODUCT OWNER AUTHORIZATION: PENDING for 12.9.3.2

## Implementation

Base HEAD 403ca8b974acfa40e3f3e6def2a7f4e49357369d. Changes are uncommitted.

- src/tmo/application/temporal_models.py: additive execution_contract_version 1, pixel_state, per-region state, unknown regions, assumptions and rule references/effective times. Existing classification and execution fields remain compatible. PRESERVATION reuses pixels. TRANSFORMATION reflects opaque unmasked regions after the declared effective time. SWAP places equal adjacent unmasked regions at each other's positions after the declared effective time.
- src/tmo/application/pixel_projection.py: replay of historical manifests retains their original evidence shape.
- src/tmo/gui/v5_workspace.py: display model version and pixel state; old artifacts show SIN REGISTRO.
- tests/unit/test_temporal_execution_contract.py: default preservation, boundary rules, cutoff, unavailable/disabled models, exact reflected pixel and legacy replay.

The model specification remains bound to submission and replay; unsupported IDs fail explicitly. Model status and output pixel state are separate. A model executed before its effective time may legitimately preserve pixels. No future web content is inferred from these rules.

## Verification

Environment: Windows, Python 3.14, PySide6, QT_QPA_PLATFORM=offscreen, PYTHONPATH=src.

- python -m unittest discover -s tests/unit -p test_temporal_execution_contract.py -v: 3 passed, rerun after final wording correction.
- python -m unittest discover -s tests/unit -p test_declared_region_swap.py -v: 3 passed.
- python -m unittest discover -s tests/unit -p test_workspace_temporal_model.py -v: 4 passed.
- python -m unittest discover -s tests: 388 passed, 482.151 s. Final wording correction occurred during this run; focused contract tests were rerun afterward. Qt emitted mirrored API deprecation warnings.
- git diff --check: clean.

## Review and limits

Separate AI reviewer inspected source diff, requested a conditional rule-evaluation wording correction and approved the corrected source. This is an AI review, not human certification. GUI model selection tests ran offscreen. No live external capture or new native GUI screenshot was produced. Full pixel resolution and composition edge-case matrix belongs to 12.9.3.2; no claim of website foresight is made. Existing historical artifacts were preserved. No dependency or scheduler changes.

## Next gate

Stop here. Product Owner authorization is required for 12.9.3.2. Verify target boundaries, post-K evidence, geometry, masks, conflicting versions and corrupt source through the production composition path.
