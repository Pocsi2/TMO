# Phase 12.10 local packaging readiness

Status: PASS for local build and offline packaged smoke. Release certification remains PENDING.

Source commit f1b42276ea0d7a019b5e3ad3f105925aa0f649fa was built in a detached clean worktree. The build manifest records clean source before and after. Windows 10, Python 3.14.11, PyInstaller 6.22.3, Playwright 1.58.0.

Executable SHA-256 f9b64535d7901a53499b12f5ca067cca16151111bff2758aa7555ba2968f84c2 was independently rehashed after build. The entire onedir distribution is retained locally under work/phase1210_release_source/dist/phase1210-f1b4227/TMO-NEXT.

Commands were python scripts/build_tmo_windows.py with TMO_DIST_DIR set to the isolated distribution directory, followed by TMO-NEXT.exe --smoke with QT_QPA_PLATFORM=offscreen. The packaged smoke exited 0 and verified filesystem UI, reconstruction, persistence, Chromium and temporal navigation using local fixtures. See BUILD_MANIFEST.json and SMOKE.json.

The smoke does not independently exercise the new K-isolation tests inside the frozen executable. The source regression passed 401/401 before the checkpoint. Native interactive acceptance, a new external observation, an independent release certification and Product Owner release approval were not performed. No remote push or deployment was performed.

Next decision is a separately scoped release review of the exact source and packaged executable.
