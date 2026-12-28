# Phase 10 — Windows executable

Status IN_PROGRESS. Project Owner authorized packaging while Phase 9 native acceptance and independent approval remain pending. This sequencing exception does not certify Phase 9 or the release.

## Packaging

Run `python -m pip install -e .[desktop,packaging]`, then `python -m playwright install chromium` and `python scripts/build_tmo_windows.py` on Windows. The onedir distribution is dist/TMO/TMO.exe with its companion _internal directory. Keep the entire folder together. The build bundles the matching Chromium headless shell and Playwright driver. Runtime data stays in LOCALAPPDATA/TMO.

## Initial verification

[Packaged smoke](PHASE_10_PACKAGED_SMOKE.json) ran the frozen executable with --smoke and verified Qt navigation, SQLite and an actual local Chromium PNG. No external request was made. The build is local and binaries are excluded from Git.

## Remaining validation

Verify startup on a clean Windows machine without Python, persistent data and restart, browser cleanup, capture failure/recovery and resource usage. Verify the deferred Phase 9 accessibility checks before release certification. Independent review and owner approval remain pending.

## Independent review

Reviewer /root/phase10_reviewer returned RETURN_FOR_CORRECTION at 74695fe. Frozen smoke passed with external browser cache disabled. Clean-machine, persistence, cleanup, recovery and resource evidence remain pending. The Harness and DevGuide define the verification sequence.
