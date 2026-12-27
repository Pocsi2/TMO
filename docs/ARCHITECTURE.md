# TMO Architecture — Discovery Snapshot

## Status

This is a discovery snapshot, not an approved design. Phase 1 is not authorized because Phase 0 has not passed its independent review gate. No application architecture or source modules were found in the local workspace or GitHub repository.

## Required boundaries from supplied specification

The implementation must preserve the flow `PROJECTION → OBSERVATION → RECONCILIATION`, with REPLAY read-only. The available specification requires UTC physical time for factual timestamps, monotonic time for durations, TestClock only in automated tests, immediate deterministic projection without browser launch, factual Playwright observations with SHA-256 verification, SQLite-backed event persistence, and a Windows PySide6/PyInstaller delivery. These are requirements, not evidence of existing components.

Detailed domain contracts, causal DAG, event schemas, service boundaries, provenance, and persistence design remain Phase 1 work.
