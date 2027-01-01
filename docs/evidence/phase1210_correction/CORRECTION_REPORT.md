# Phase 12.10 K-isolation correction

Status: PASS for the scoped correction. Full release certification remains outside this gate.

Product Owner authorized the minimal correction in the current conversation. Baseline HEAD 6ac439d4e7930b8ab68893ed35b51fb79e4374fd, feature/phase-07-live-verification. Changes are in the working tree and are not committed.

## Change

pixel_temporal_resolver.read_version_metadata verifies content-addressed metadata without opening pixel assets. pixel_projection.render_pixel_versions filters observed and recorded timestamps at K, canonically orders inputs, resolves candidates, and verifies selected pixel files. New manifests identify knowledge-cutoff/1. Historical manifests replay through scope 1 with their original evidence shape. Unknown scope versions are rejected.

All supplied metadata must be readable and valid to establish its cutoff. A missing or corrupt metadata record still blocks deliberately. Selected missing or corrupt pixels fail closed. Hashes verify content integrity, not the authenticity of caller-supplied timestamps. No scheduler changes.

## Verification

- python -m unittest discover -s tests/unit -p test_knowledge_scope.py -v — 5 passed.
- python -m unittest discover -s tests/unit -p test_pixel_temporal_resolver.py — 8 passed.
- python -m unittest discover -s tests/unit -p test_temporal_composition_boundaries.py — 6 passed.
- python -m unittest tests.integration.test_temporal_projection — 28 passed.
- python -m unittest discover -s tests — 401 passed in 475.481 s, exit 0. Environment PYTHONPATH=src, QT_QPA_PLATFORM=offscreen, Windows Python 3.14.
- Tests cover post-K missing/corrupt pixels, stable manifest under reordering and duplicates, selected corruption, metadata failure, and old/new source-bound replay.

The first attempt to discover the integration test by file pattern failed due to relative imports. Running it as a package succeeded. Qt deprecation warnings remain.

## Review

Independent AI review by Esteban APPROVED the scoped source diff and tests. The review identified the metadata availability and timestamp authenticity limits above. This is AI review, not human certification. No external observation or release was performed.

Evidence: source.diff, regression.log and SHA256SUMS.json in this directory. Historical baseline simulation in phase1210 describes the pre-correction behavior. Its scripts target that baseline; run them against the original revision to reproduce the old failure.
