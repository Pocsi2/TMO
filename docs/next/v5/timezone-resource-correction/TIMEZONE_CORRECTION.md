# Local time correction

Root cause: the GUI initialized its field from UTC and required an offset without identifying the field as local. A local wall time could be submitted with a UTC label.

Correction: src/tmo/domain/local_time.py resolves naive input using the machine's rules for the selected date. Explicit offsets remain supported. Ambiguous and nonexistent local times require an explicit offset. The GUI shows local time, zone and UTC before confirmation. The pipeline validates the instant and persists the original input and timezone alongside UTC. The permitted horizon remains future through seven days.

Tests: tests.unit.test_local_time_and_dependencies.LocalTimeTests covers +3 minutes, +10 minutes, +1 day, past and >7 days, equivalent instants, DST gaps and folds, and the actual machine local zone.

Live evidence: local `2026-12-28T17:12:04-06:00` (Central America Standard Time) became `2026-12-28T23:12:04+00:00`. The durable job was SCHEDULED at inspection.

