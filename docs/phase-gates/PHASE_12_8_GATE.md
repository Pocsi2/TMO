# Phase 12.8 — Final certification

PHASE STATUS: PASS (local candidate, stated scope)

IMPLEMENTATION REVIEW: APPROVED

PRODUCT OWNER AUTHORIZATION: GRANTED for progression subject to review; release authorization PENDING

Source commit 1595d53d77d35c22f4138bba4ca9fc9d1f37bf97. Source Git tree dcb58f441173fbe049d67ef75db4ebce7277ad61. Build used python scripts/build_tmo_windows.py with a clean tree on Windows 10, Python 3.14.11, PyInstaller 6.22.3 and Playwright 1.58.0.

Executable SHA-256 066352889ed40bd8b8442efacf062b5d6d0f46121c9a36ad85a25c6379e902c3. The retained local candidate is dist/phase12-1595d53/TMO-NEXT/TMO-NEXT.exe. Its build and retained locations are in docs/evidence/phase12/build-provenance.json. The package inventory covers 953 files. The verification script recomputed all file hashes and checked the Git tree, build log, clean-build flags and executable hash. Results are in docs/evidence/phase12/release-verification.json.

The full source regression passed 359 tests in the initial run, followed by a separate browser test. The final full regression at the source candidate passed 360 tests in 426.083 seconds. See docs/evidence/phase12/commit-regression.log. The packaged --smoke passed filesystem UI, reconstruction, persistence, Chromium and temporal navigation. See docs/evidence/phase12 for logs, build provenance, inventory and review records.

Rodrigo and Esteban were separate Codex evidence-review sessions. Their decisions rely on supplied evidence. They did not independently execute tests or rebuild the package. The declared-region-swap browser path was tested from source, not through the packaged executable. No external future website observation, signed distribution, seven-day endurance or 4 GB hardware certification is claimed. The candidate is local and release authorization remains the Product Owner's decision.

Next permitted action: Product Owner review of the candidate and evidence. No automatic release.

