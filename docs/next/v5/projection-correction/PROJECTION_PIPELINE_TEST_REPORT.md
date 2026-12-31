# Projection pipeline test report

Real Chromium, loopback-only HTTP fixture, production scoped browser and dispatcher. Test clock is confined to automated tests. No external website was captured.

- tests.integration.test_temporal_projection: immediate projection, changed page at target, independent artifacts, restart, reconciliation and duplicate dispatch.
- Missing resource blocks projection while preserving the scheduled job.
- Legacy disabled request stays disabled.
- Target already reached blocks source navigation.
- Cancellation while waiting prevents source navigation; cancellation during a source operation is refused.
- Tampered provenance is rejected.
- Real browser worker keeps Qt responsive.
- tests.unit.test_v5_reconstruction: verified target-specific snapshot takes precedence.

Command: `python -m unittest tests.integration.test_temporal_projection -v` (PYTHONPATH=src;tests, QT_QPA_PLATFORM=offscreen). Eight tests passed across the focused run and the subsequent cancellation test. Full regression results are recorded separately in PHASE_GATE_REPORT.md.

Projection SHA-256: `7f83665d5892d0167950fd5a0ec8a70f1bde4521bfb8833c8fcdef24198689fd`.
Observation SHA-256: `5e6c711042fa00ff583ef9300de14beb88f565f01124330406ec977d30ec64a9`.
Comparison: `PIXEL_DIFFERENT`.

Implementation commit: `408eae922444266db8e84104ce9ffbfeec931caf`. Evidence: `work/projection-evidence-a1dcdfcc8e5b43acadefc7e597deed96/proof.json`.

