"""Check current Phase 6.3 documentation and gate dependencies offline."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
LINKS = {
    "README.md": ["docs/PHASE_GATE_REGISTER.md", "docs/ARCHITECTURE.md", "docs/TMO_HARNESS.md",
                  "docs/phase-gates/PHASE_6_3_GATE.md"],
    "docs/TMO_HARNESS.md": ["phase-gates/PHASE_6_3_GATE.md", "PHASE_GATE_REGISTER.md"],
    "docs/ARCHITECTURE.md": ["phase-gates/PHASE_6_3_GATE.md"],
    "docs/DEVELOPMENT_HANDOFF.md": ["phase-gates/PHASE_6_3_GATE.md"],
    "docs/PHASE_GATE_REGISTER.md": ["phase-gates/PHASE_6_3_GATE.md"],
    "docs/PHASE_6_3_MULTI_PROVIDER_OBSERVATION.md": ["phase-gates/PHASE_6_3_GATE.md"],
}
REQUIRED = ["AGENTS.md", "docs/TMO_Devguide.md", "docs/phase-gates/PHASE_6_3_GATE.md",
            "docs/phase-gates/PHASE_6_3_MOVEMENT_11_MATRIX.json",
            "docs/phase-gates/PHASE_6_3_MOVEMENT_12_BENCHMARK.json",
            "docs/phase-gates/PHASE_6_3_MOVEMENT_13_SOURCE_MATRIX.json"]


def checks(root=ROOT):
    results = {name: (root / name).is_file() for name in REQUIRED}
    for name, targets in LINKS.items():
        path = root / name
        text = path.read_text(encoding="utf-8") if path.is_file() else ""
        for target in targets:
            results[f"{name} -> {target}"] = bool(
                re.search(r"\]\(" + re.escape(target) + r"\)", text) and (path.parent / target).is_file())
    register = (root / "docs/PHASE_GATE_REGISTER.md").read_text(encoding="utf-8")
    gate = (root / "docs/phase-gates/PHASE_6_3_GATE.md").read_text(encoding="utf-8")
    harness = (root / "docs/TMO_HARNESS.md").read_text(encoding="utf-8")
    results["phase_7_gated"] = bool(re.search(r"^\| 7 \|.*`(?:BLOCKED|PENDING_REVIEW|PASS)`", register, re.M))
    results["phase_6_3_pass"] = bool(re.search(r"^\| 6\.3 \|.*`PASS`", register, re.M))
    results["movement_14_approved"] = bool(re.search(r"^\| 14 .* PASS \| User APPROVED", gate, re.M))
    results["movement_15_reviewed"] = bool(re.search(r"^\| 15 .* PASS ", gate, re.M)) and (root / "docs/phase-gates/PHASE_6_3_INDEPENDENT_REVIEW.md").is_file()
    results["harness_external_boundary"] = all(x in harness for x in
        ("Phase 6.3 PASS", "independent APPROVED", "https://httpbin.org/html", "Phase 8", "no separate permission, formal policy review or retention plan"))
    return results


if __name__ == "__main__":
    result = checks()
    for name, passed in result.items():
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    raise SystemExit(0 if all(result.values()) else 1)
