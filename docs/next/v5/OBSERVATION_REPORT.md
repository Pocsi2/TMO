# v5 Phase 4 observation and reconciliation

Implementation commit 1f91a37e317b54648f82903c992e5a3245cb2187. Technical verdict APPROVED. Product Owner authorized advancement through Phase 5.

The existing scheduler, capture fence, host admission and scoped Playwright provider enforce the original target and one-shot physical execution. Explicit per-request opt-in is required. Uncertain captures never automatically launch again. Reconciliation verifies both originals, compares decoded pixels, and appends an immutable observed-media version with causal links. A blocked reconstruction produces OBSERVED_ONLY.

[Real Chromium integration](../../../tests/integration/test_v5_observation.py) uses a controlled local HTTP page. A complete snapshot is captured and registered before the target, reconstructed immediately, then compared against the actual target-time browser screenshot. Pixel equality was asserted. Both originals and the reconciled version survived reopening. Replay makes no network request.

## Verification

- `python -m unittest discover -s tests/unit -p "test_v5*.py" -q` — 31 PASS.
- `python -m unittest discover -s tests/integration -t tests -p test_v5_observation.py -v` — 1 PASS, actual Chromium.
- `python scripts/run_phase06_1_http_tests.py work/v5-phase4-accepted-regression.json` — 240 PASS, 0 FAIL, 0 errors, 0 skipped. [Regression](PHASE_4_REGRESSION.json).

Windows 10, Python 3.14.11, SQLite 3.50.4. Full run 2026-12-28 05:59:06–06:01:27 UTC. Test media is temporary local evidence. No arbitrary public site or future content was verified.

Esteban independently APPROVED 1f91a37 after corrections to fencing, admission, causal start validation, concurrent dispatch, crash boundaries and bounded retries. AI review only. Phase 5 resource and horizon validation follows.
