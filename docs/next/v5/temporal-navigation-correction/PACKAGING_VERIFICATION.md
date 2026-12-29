# Temporal navigation packaging verification

Source commit `4576db49864df5b5dcb70e440a47d4b37534683b`. The legacy workspace now stops its timer on close and restarts it on show. A Qt test exercises the lifecycle. The packaged smoke checks the temporal navigator using a locally registered verified PNG.

On Windows 10 with Python 3.14.11, the complete local regression returned 299 tests, 0 failures, 0 errors and 0 skips. No unhandled Qt tracebacks appeared in the log. Command `python scripts/run_phase06_1_http_tests.py work/temporal-navigation-clean-regression.json`. Execution was 2026-12-29 00:56:47–01:01:38 UTC.

The clean source build used `TMO_DIST_DIR=dist/temporal-navigation-4576db4` and `python scripts/build_tmo_windows.py`. Launch `dist/temporal-navigation-4576db4/TMO-NEXT/TMO-NEXT.exe` with the entire directory intact. Executable SHA-256 `062021cf068350dc9dfebc2296febf7217665eb45d324bb30ca33c56009ecc1f`.

The frozen `--smoke` passed filesystem UI, reconstruction, persistence, Chromium and temporal navigation. This smoke uses local test evidence. The existing running application and its data were left untouched. No deployment or remote push occurred.

Local evidence is in `work/temporal-navigation-clean-regression.json`, `work/temporal-navigation-clean-regression.log`, `work/temporal-navigation-packaged-smoke.json` and the distribution's `BUILD_MANIFEST.json`.

Esteban issued APPROVED for source commit `4576db4` after reviewing the timer change, independent lifecycle test, packaged smoke, matching executable hash and complete regression. This is an independent AI technical review.

## Product Owner approval

APPROVED. The Product Owner replied "Vale, apruebo" on 2026-12-29 UTC, authorizing delivery of the verified Windows package. The approval covers source `4576db4` and executable SHA-256 `062021cf068350dc9dfebc2296febf7217665eb45d324bb30ca33c56009ecc1f`. Installation replacement and remote publication were not requested.
