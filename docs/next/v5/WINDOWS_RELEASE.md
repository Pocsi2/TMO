# TMO NEXT v5 — Windows release

Product Owner approved release with “vale, avance”. The local onedir distribution is at `dist/TMO-NEXT/`. Launch `TMO-NEXT.exe` from that directory and keep the bundled files alongside it.

[Build manifest](WINDOWS_BUILD_MANIFEST.json) records the clean source commit and executable SHA-256. [Packaged smoke](WINDOWS_PACKAGED_SMOKE.json) verifies the filesystem UI, registered PNG reconstruction, SQLite persistence and bundled Chromium. The executable hash was checked against the manifest.

The complete regression passed 245/245 at the source revision documented in [Phase 5](PHASE_5_GATE_REPORT.md). The build adds packaging and smoke entry points. No public release or remote push was performed.

The workspace defaults to `%LOCALAPPDATA%\TMO` and can be changed with `TMO_WORKSPACE`. [Snapshot operations](SNAPSHOT_OPERATIONS.md) explain trusted target-bound inputs. Arbitrary future website images cannot be reconstructed from a URL alone. Seven-day physical endurance and certified 4 GB hardware validation remain untested.
