"""Check that the Phase 1 architecture record is complete and internally traceable."""

from __future__ import annotations

import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
FILES = (
    "README.md",
    "AGENTS.md",
    ".gitignore",
    "docs/ARCHITECTURE.md",
    "docs/DECISIONS.md",
    "docs/TEMPORAL_MODEL.md",
    "docs/EVENT_CATALOG.md",
    "docs/DATA_PROVENANCE.md",
    "docs/TEST_STRATEGY.md",
    "docs/REQUIREMENTS_TRACEABILITY.md",
    "docs/KNOWN_LIMITATIONS.md",
    "docs/PHASE_01_BACKLOG.md",
    "docs/phase-gates/PHASE_01_ARCHITECTURE_GATE.md",
)
REQUIRED_TERMS = {
    "docs/ARCHITECTURE.md": (
        "PhysicalClock",
        "MonotonicClock",
        "TestClock",
        "SQLite",
        "causal DAG",
        "ReplayService",
        "Playwright",
        "PySide6",
        "PyInstaller",
        "TIME_IS_RECONCILIATION_E2E",
        "One transaction appends",
        "recorded_at_cutoff",
        "application-owned local egress proxy",
        "IPv4-mapped IPv6",
        "subresource",
    ),
    "docs/TEST_STRATEGY.md": (
        "PASS",
        "FAIL",
        "BLOCKED",
        "NOT_RUN",
        "SKIPPED",
        "+150/+210 sec",
        "seven days",
    ),
    "docs/REQUIREMENTS_TRACEABILITY.md": (
        "| 2 |",
        "| 11 |",
        "Visual similarity",
    ),
}


def main() -> int:
    started = datetime.now(timezone.utc)
    checks: dict[str, bool] = {}
    for relative in FILES:
        path = ROOT / relative
        checks[f"file exists and is nonempty: {relative}"] = path.is_file() and path.stat().st_size > 0

    for relative, terms in REQUIRED_TERMS.items():
        path = ROOT / relative
        content = path.read_text(encoding="utf-8") if path.is_file() else ""
        for term in terms:
            checks[f"required traceability term in {relative}: {term}"] = term in content

    finished = datetime.now(timezone.utc)
    result = {
        "run_id": "PHASE_01_ARCHITECTURE_DOC_CHECK",
        "status": "PASS" if all(checks.values()) else "FAIL",
        "started_at_utc": started.isoformat(),
        "finished_at_utc": finished.isoformat(),
        "command": "python scripts/verify_architecture_docs.py",
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "checks_passed": sum(checks.values()),
        "checks_total": len(checks),
        "checks": checks,
    }
    report_text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    report_path = ROOT / "docs/phase-gates/PHASE_01_ARCHITECTURE_DOC_CHECK.json"
    report_path.write_text(report_text, encoding="utf-8")
    print(report_text, end="")
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
