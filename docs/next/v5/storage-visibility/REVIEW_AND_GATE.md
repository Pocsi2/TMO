# Storage and provenance visibility

## Scope

Capture Workspace reads existing capture folders, manifests and verified artifact events. The storage architecture and capture workflows are unchanged. The panel displays actual existing paths, the capture date hierarchy, hashes and verification state. Missing projections have no displayed PNG path. Open actions revalidate existence and projection integrity. Copy uses the selected absolute path.

## Windows demonstration

Run from the repository root with PYTHONPATH=src;tests and python scripts/verify_storage_windows.py on an interactive Windows desktop. This creates an isolated fixture in work/ and opens Explorer and the default PNG viewer.

Evidence is in work/storage-windows-a6396f5d-cfd0-4070-8732-ff1dfa9ec327/workspace.png and results.json. The demo clicked the real Qt buttons, verified clipboard text, checked Explorer folder locations through Shell COM, and detected a visible Reconstructed.png viewer window after opening. The fixture is local and does not contain user browsing data. Local media and logs are excluded from Git.

## Review

Esteban independently APPROVED the UI and filesystem actions after inspecting the Windows screenshot and results. Independent focused test passed 1/1. The viewer window check identifies its title; installed file associations may vary. Final regression results are recorded separately below.
