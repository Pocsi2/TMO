# Phase 12.7 — Resource measurements

PHASE STATUS: PASS
IMPLEMENTATION REVIEW: APPROVED for documented scope
PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review

Windows 10, Python 3.14.11, SQLite 3.50.4, host RAM approximately 16 GiB.

The local measurement script reported 12 requests and 24 events. Request writes took 1452.323 ms, event scan 10.364 ms, recovery 887.754 ms, uncontended browser lock acquisition 0.008 ms and 1280 x 800 fixture projection 349.158 ms. Python traced peak was 40,539,845 bytes. Temporary filesystem usage was 221,123 bytes. Python tracing excludes native allocations.

The existing browser benchmark measured 6.785 seconds for the local browser fixture process and 350,830,592 bytes peak sampled process tree RSS. Its reconstruction fixture took 0.505 seconds and restart 0.069 seconds. The browser measurement includes setup and teardown. RSS may double count shared pages.

Commands

    PYTHONPATH=src
    python scripts/measure_phase12.py
    python scripts/benchmark_v5.py TEMP/tmo-phase12-browser-benchmark.json

Evidence is retained in TEMP/tmo-phase12-performance.json and TEMP/tmo-phase12-browser-benchmark.json. Contended lock wait, long run disk growth, orphan rate and 4 GB hardware are unmeasured. No performance threshold or sustained load certification is asserted.


Rodrigo approved the supplied evidence in a separate AI review session without executing commands. See docs/evidence/phase12/rodrigo-review.txt.

