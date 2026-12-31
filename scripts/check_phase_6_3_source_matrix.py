"""Validate the offline external-source review matrix without network access."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MATRIX = ROOT / "docs/phase-gates/PHASE_6_3_MOVEMENT_13_SOURCE_MATRIX.json"


def validate_matrix(document):
    if document.get("schema_version") != 1 or document.get("execution") != "NOT_RUN":
        raise ValueError("unsupported matrix or external execution recorded")
    sources = document.get("sources", [])
    if {s["source_id"] for s in sources} != {"calendarr", "time-is"} or len(sources) != 2:
        raise ValueError("expected candidate sources are missing or duplicated")
    for source in sources:
        if source["status"] != "BLOCKED" or source["authorization"] == "AUTHORIZATION_VERIFIED":
            raise ValueError("candidate cannot be activated by a policy review")
        if not source["policy_evidence"] or source["authorization_reference"] is not None:
            raise ValueError("review must retain evidence and cannot invent a grant")
        if source["retention_seconds"] is not None or source["rate_limit_seconds"] is not None:
            raise ValueError("unverified limits must remain unknown")
        if any(value == "AUTHORIZATION_VERIFIED" for value in source["methods"].values()):
            raise ValueError("review cannot authorize a method")
    if not next(s for s in sources if s["source_id"] == "time-is").get("policy_prohibits_automation"):
        raise ValueError("Time.is automation restriction must remain recorded")
    return True


if __name__ == "__main__":
    validate_matrix(json.loads(MATRIX.read_text(encoding="utf-8")))
    print("PASS: offline source policy matrix; external execution NOT_RUN")
