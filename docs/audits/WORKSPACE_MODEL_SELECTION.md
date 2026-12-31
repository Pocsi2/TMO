# Workspace model selection

Status: scoped technical review APPROVED; regression PASS. Native visual acceptance NOT_RUN.

The Workspace exposes preservation and explicit horizontal reflection.
The operator supplies a rule reference and an offset-aware effective instant.
The application records the first successful validation time of the complete rule and confirms it before submission. Editing either rule field invalidates that time.
The model specification participates in duplicate matching.

Changed files for this increment
- src/tmo/gui/v5_workspace.py
- src/tmo/application/v5_pipeline.py
- tests/unit/test_workspace_temporal_model.py
- docs/TMO_HARNESS.md
- docs/TMO_Devguide.md

Validation
- python -m unittest discover -s tests/unit -p test_workspace_temporal_model.py
- 3 tests OK, Qt offscreen, real SQLite persistence.
- python -m unittest discover -s tests
- 354 tests OK, 392.503 seconds, Windows Python 3.14.
- Full log in TEMP/tmo-workspace-model-reviewed-regression.log.

The focused tests verify rule persistence, job registration, duplicate matching,
default preservation and rejection of incomplete rules. Native visual
acceptance and external capture were not performed for this increment.
Rule references remain operator-supplied. No new model was added.

Baseline HEAD c3bced8710eee40f94e3f92b6421ea063f0abffa.
The working tree contains earlier uncommitted changes. No commit created.

## Independent technical review

Esteban (separate AI reviewer) initially REJECTED the selection-time timestamp.
The correction invalidates the timestamp on field edits and records it only
after successful validation of the complete rule. The reviewer reproduced
3/3 focused tests and issued APPROVED for the Workspace scope. The reviewer
did not run the full suite. The implementation owner ran the full suite.

The timestamp represents local validation, not independently authenticated
rule creation. Native visual acceptance remains NOT_RUN.
