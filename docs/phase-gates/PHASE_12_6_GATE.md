# Phase 12.6 — End to end acceptance

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

Local Chromium integration verified immediate projection, independent scheduling, restart readback, export, factual capture and reconciliation. The new declared swap was exercised through the actual browser and production compositor in test_declared_swap_browser_projection_and_observation. This test uses a controlled local server and test clock.

The final source-commit regression passed 360 tests in 426.083 seconds. The focused lifecycle suite passed 19 tests. The separate swap browser test passed. Full regression ran 359 tests successfully in 390.439 seconds. The additional browser test was added after suite discovery and ran separately.

Commands

    PYTHONPATH=src;tests
    python -m unittest integration.test_temporal_projection.TemporalProjectionTests.test_declared_swap_browser_projection_and_observation

    PYTHONPATH=src
    QT_QPA_PLATFORM=offscreen
    python -m unittest discover -s tests

Knowledge cutoff, deterministic replay, disabled models and insufficient evidence are covered by the pixel resolver and temporal model unit suites. The earlier regression failed one test on the rendering to blocked transition. The transition was corrected before the successful regression.

Evidence logs are local in TEMP/tmo-phase12-final-regression.log. No public website was captured. Physical timing and packaged acceptance remain separate.


Rodrigo approved the supplied evidence in a separate AI review session without executing commands. See docs/evidence/phase12/rodrigo-review.txt.
