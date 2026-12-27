# Phase 6.2 — Stage 7 performance and reliability

Status `PASS`. Stage 7 user decision `APPROVED` received. Stage 6 user decision `APPROVED` recorded. Reviewer identity and independent findings have not been separately verified.

## Measurement

Command `python scripts/benchmark_phase_6_2.py docs/phase-gates/PHASE_6_2_STAGE7_VERIFIED_BENCHMARK.json` exited 0. [Benchmark evidence](PHASE_6_2_STAGE7_VERIFIED_BENCHMARK.json) contains six samples, three alternating pairs, on Windows 10 / Python 3.14.11. The fixture is local HTML with 12 SVG resources. Both modes execute the same Chromium capture workflow. Diagnostics are enabled by default. The benchmark explicitly disables them for the baseline.

| Median | Disabled | Enabled |
|---|---:|---:|
| Elapsed | 1.414 s | 1.588 s |
| Python CPU | 0.297 s | 0.391 s |
| Python traced peak | 1,846,316 B | 1,691,316 B |
| SQL DML statements | 18 | 150 |
| Diagnostic events | 0 | 66 |
| Diagnostic payload | 0 B | 38,331 B |
| Resource record processing | 0 ms | 2.954 ms |

The measured median elapsed difference is approximately 0.174 s and Python CPU difference 0.094 s. Memory variation prevents concluding a memory saving. Python tracing and CPU exclude Chromium and Playwright child processes. SQL counts statements, not physical disk writes. Resource timing covers diagnostic record processing within callbacks. The fixture and three pairs provide a local baseline with limited statistical confidence.

## Budgets and reliability

The script derives provisional latency and CPU limits from the disabled median plus the larger of 0.5 s or 25% and 50% respectively. Python traced memory allows 16 MiB above baseline. SQL allows 576 additional statements. Hard limits are 258 diagnostic events and 256 KiB of diagnostic payload for this successful fixture. The JSON records all thresholds and checks. All checks passed, including zero pending tasks, zero unhandled loop errors and exactly 39 resource record calls per enabled sample.

The diagnostic buffer is capped at 256 records. Tests exercise overflow and dropped counts, and verify that diagnostic recording and persistence failures preserve the original capture exception. Repeated identical reconciliation results avoid additional forensic writes and report revisions. Retry bounds remain covered by the access regression suite.

## Regression and limitations

Command `python scripts/run_phase06_1_http_tests.py docs/phase-gates/PHASE_6_2_STAGE7_REGRESSION.json` exited 0 with 99/99 passed, zero failures, errors or skips. [Regression evidence](PHASE_6_2_STAGE7_REGRESSION.json) records UTC timestamps, environment and base commit `80ccc8db00cc3e6d4835061ca98b9f9622dbbece` with Stage 7 changes uncommitted.

An earlier [benchmark](PHASE_6_2_STAGE7_BENCHMARK.json) is preserved. The budgets are provisional for this machine and fixture. Browser process memory, total browser CPU, physical disk I/O and long-running workloads remain unmeasured. No external sites were contacted.

Stage 8 may proceed under the recorded user decision. Phase 7 remains gated.
