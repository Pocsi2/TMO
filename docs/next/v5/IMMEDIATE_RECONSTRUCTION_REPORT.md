# v5 Phase 3 — immediate reconstruction report

Implementation: `bf1850065c3bd82dc02c7397e946bb818a4e7018`.

The registered snapshot renderer verifies and copies complete target-bound PNG bytes. Local deterministic Qt fixtures validate pixel identity and repeatable output. Unknown sources, mismatched targets, corrupt hashes and untrusted operators cannot produce a successful artifact.

[Operating instructions](SNAPSHOT_OPERATIONS.md) describe local operator registration and explicit revalidation. Source authenticity depends on the configured operator's verification. No arbitrary future URL content is inferred.

## Evidence

- `python -m unittest discover -s tests/unit -p "test_v5*.py" -q` — 20 PASS, 0 FAIL.
- `python scripts/run_phase06_1_http_tests.py work/v5-phase3-accepted-regression.json` — 228 PASS, 0 FAIL, 0 errors, 0 skipped. [Regression](PHASE_3_REGRESSION.json).
- Windows 10, Python 3.14.11, SQLite 3.50.4, Qt offscreen. Full run 2026-12-28 05:43:23–05:45:26 UTC.

Tests cover immediate worker execution, actual PNG decoding and UI display, target binding, explicit revalidation, integrity rejection, atomic publication, crash recovery, causal lineage and nonblocking recovery. PNG artifacts in tests are temporary local fixtures. No external source or factual observation was exercised.
