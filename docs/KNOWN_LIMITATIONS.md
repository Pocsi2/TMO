# Known Limitations

## Phase 1 baseline

- No TMO application source or test suite existed in the inspected local workspace or GitHub repository at Phase 0.
- Phase 1 architecture is a design candidate until its gate is reviewed and approved.
- Machine RAM is not available from the host query used during discovery; no 4 GB resource compliance claim exists.
- Python 3.14.11 and Playwright 1.58.0 are installed. `pytest`, PySide6, and PyInstaller are absent and must be installed/pinned and tested in later phases.
- The user authorized private repository visibility. GitHub warned that Advanced Security is disabled for the resulting repository visibility/account plan; no additional Advanced Security feature was configured.
- Actual Time.is capture, Windows `.exe` build, resource measurements, recovery, and seven-day elapsed-time operation have not been run.

## Product constraints

- TMO cannot know future website content. Projection is request metadata only.
- MVP reconciliation does not calculate screenshot similarity against projected page content.
- Website-displayed time is separate untrusted page content and is not the local capture timestamp.
- Seven days of automated scheduling logic do not certify seven days of real operational elapsed time.
