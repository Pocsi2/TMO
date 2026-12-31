# v5 recovery report

[Process interruption tests](../../../tests/integration/test_v5_crash_recovery.py) terminate a child process in a temporary workspace after PNG publication and after the PNG/manifest pair but before the SQLite completion commit. Recovery quarantines an unbound image or commits a verified pair exactly once.

Additional tests cover duplicate dispatch, interrupted capture fences, no-start evidence rejection, corrupt artifacts, missing inputs, orphaned temporary files, bounded storage retries, and reconciliation failure preserving both originals. The browser worker never repeats uncertain physical execution. Restart and replay retain the original target.

[Reconstruction tests](../../../tests/unit/test_v5_reconstruction.py) and [observation tests](../../../tests/unit/test_v5_observation.py) use controlled fixtures. Real Chromium evidence is in [Phase 4](OBSERVATION_REPORT.md).
