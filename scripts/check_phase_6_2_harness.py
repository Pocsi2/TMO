"""Validate Phase 6.2 documentation integration without network access."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
PHASES = (
    "Discovery and Environment Validation", "Architecture Freeze", "Temporal Core",
    "Persistence and Recovery", "Deterministic Projection", "Factual Observation",
    "Reconciliation", "HTTP Access Resilience", "Access Forensics and Deep Observability", "Multi-Provider Observation and Capture",
    "Authorized External Time Reference Integration", "Long-Horizon Scheduling and Recovery",
    "GUI", "Packaging", "Release Certification",
)
NUMBERS = ("0", "1", "2", "3", "4", "5", "6", "6.1", "6.2", "6.3", "7", "8", "9", "10", "11")


def main():
    harness = (ROOT / "docs/TMO_HARNESS.md").read_text(encoding="utf-8")
    plan = harness.split("# 15. PHASED DEVELOPMENT PLAN", 1)[1].split("# 16.", 1)[0]
    rows = re.findall(r"^\|\s*([\d.]+)\s*\|\s*([^|]+?)\s*\|", plan, re.MULTILINE)
    expected = list(zip(NUMBERS, PHASES))
    checks = {"phase_sequence": rows == expected}
    required = ("AGENTS.md", "README.md", "docs/ARCHITECTURE.md", "docs/DEVELOPMENT_HANDOFF.md",
                "docs/PHASE_GATE_REGISTER.md", "docs/PHASE_6_2_ACCESS_FORENSICS.md",
                "docs/decisions/ADR_PHASE_6_2_ACCESS_FORENSICS.md",
                "docs/audits/PHASE_6_2_BASELINE_AUDIT.md", "docs/phase-gates/PHASE_6_2_GATE.md")
    for name in required:
        path = ROOT / name
        checks[name] = path.is_file() and ("6.2" in path.read_text(encoding="utf-8") or
                                         "PHASE_6_2" in path.read_text(encoding="utf-8"))
    checks["single_harness"] = (ROOT / "docs/TMO_HARNESS.md").is_file()
    checks["phase7_dependency"] = "Phase 6.2" in harness and "permission" in harness and "Phase 8" in harness
    for name, passed in checks.items():
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
