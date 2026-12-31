"""Run the full non-live suite and save exact Phase 3 evidence."""

from __future__ import annotations

import json
import platform
import sqlite3
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main() -> int:
    started = datetime.now(timezone.utc)
    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"), pattern="test_*.py", top_level_dir=str(ROOT / "tests")
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    finished = datetime.now(timezone.utc)
    status = "PASS" if result.wasSuccessful() and result.testsRun > 0 else "FAIL"
    report = {
        "run_id": "PHASE_03_PERSISTENCE_RECOVERY",
        "status": status,
        "started_at_utc": started.isoformat(),
        "finished_at_utc": finished.isoformat(),
        "command": "python scripts/run_phase03_tests.py",
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sqlite_version": sqlite3.sqlite_version,
        "suite": "all tests discovered under tests/ (unit and integration; no live network)",
        "tests_run": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "failure_details": [
            {"test": test.id(), "detail": detail}
            for test, detail in result.failures + result.errors
        ],
        "external_network": "NOT_USED",
        "temporary_database_root": "work/phase03-tests",
        "evidence": "docs/phase-gates/PHASE_03_PERSISTENCE_TESTS.json",
    }
    destination = ROOT / report["evidence"]
    destination.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())

