# v5 seven-day horizon validation

[Temporal tests](../../../tests/unit/test_v5_temporal_horizons.py) use a test-only clock with one fixed T0 per case. Offsets tested are 0, 30, 150, 210 seconds, 1 and 12 hours, and 1, 3, 5 and 7 days.

Every case registers a complete target-bound fixture, reconstructs immediately at T0, verifies exact PNG bytes and the unchanged target, confirms no factual image exists, and checks the due transition at the target. A separate test changes the verified input and checks changed output, then repeats identical input and checks identical output.

This validates temporal coordinates and scheduling policy across the seven-day horizon. Seven days of physical elapsed operation were NOT_RUN. The physical Chromium integration separately exercises a short real-time target against a controlled local source.
