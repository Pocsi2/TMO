# v5 resource report

[Measured results](RESOURCE_BENCHMARK.json) were collected on Windows 10, Python 3.14.11, SQLite 3.50.4, on a 17,049,018,368-byte RAM host. Command `python scripts/benchmark_v5.py work/v5-resource-benchmark.json`. The benchmark ran against the code at f620410 before its script was committed.

Sampled peak RSS was approximately 38.2 MB idle, 47.5 MB during reconstruction and 341.1 MB for the Chromium integration process tree. Request persistence took 48 ms, reconstruction 573 ms and reopening an already committed database 105 ms. The browser fixture took 7.34 s including setup, two captures and teardown. CPU seconds and sampled average CPU percentages are in the JSON.

The sampler runs every 50 ms. RSS sums can double-count shared pages and short-lived processes can be missed. CPU values include measurement overhead. The restart measurement covers a committed database; interrupted publication recovery is independently exercised by subprocess tests. The host is not a certified 4 GB machine. No production dependency was added for benchmarking; psutil is required to run the optional measurement script.
