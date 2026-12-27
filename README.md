# Temporal Media Oracle (TMO)

TMO is a Windows desktop project for deterministic temporal request projections, factual browser captures, and evidence-based reconciliation.

## Current status

Phase 0 discovery, Phase 1 architecture, and Phase 2 temporal core are approved. Phase 3 persistence and recovery is in progress. The repository contains tested clock, temporal, SQLite event-store, migration, and recovery-inspection code. There is no Windows executable or end-to-end capture workflow yet; later gates must implement and validate those parts.

## Local non-live test suite

Run `python scripts/run_phase03_tests.py` from the repository root. The command executes all unit and local integration tests and writes a machine-readable report under `docs/phase-gates/`. Tests use workspace-local temporary databases and do not access external websites.

## Project records

- [Authoritative technical harness](docs/TMO_HARNESS.md)
- [Development guide](docs/TMO_Devguide.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Phase gates](docs/PHASE_GATE_REGISTER.md)
- [Known limitations](docs/KNOWN_LIMITATIONS.md)
- [Development handoff](docs/DEVELOPMENT_HANDOFF.md)

The application must distinguish `PROJECTION → OBSERVATION → RECONCILIATION`; replay is read-only. See the phase register before continuing engineering work.
