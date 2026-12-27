"""Fresh local verification for the HTTP access resilience corrective gate."""
import json
import platform
import sqlite3
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def main():
    report_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/phase-gates/PHASE_06_1_HTTP_TESTS.json"
    started = datetime.now(timezone.utc).isoformat()
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py",
                                               top_level_dir=str(ROOT / "tests"))
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    passed = result.wasSuccessful() and not result.skipped and not result.expectedFailures and result.testsRun > 0
    report = {
        "run_id": "PHASE_06_1_HTTP_RESILIENCE", "status": "PASS" if passed else "FAIL",
        "git_head": commit, "working_tree": status, "started_at_utc": started,
        "finished_at_utc": datetime.now(timezone.utc).isoformat(),
        "command": "python scripts/run_phase06_1_http_tests.py" + (f" {sys.argv[1]}" if len(sys.argv) > 1 else ""),
        "python_version": platform.python_version(), "platform": platform.platform(),
        "sqlite_version": sqlite3.sqlite_version, "tests_run": result.testsRun,
        "failures": len(result.failures), "errors": len(result.errors),
        "skipped": len(result.skipped), "expected_failures": len(result.expectedFailures),
        "failure_details": [{"test": t.id(), "detail": d} for t, d in result.failures + result.errors],
        "external_network": "NOT_USED", "evidence_type": "fresh local tests including mocked policy tests",
    }
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
