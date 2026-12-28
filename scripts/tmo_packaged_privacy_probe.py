"""Packaged privacy probe with synthetic canaries and temporary sanitized exports."""
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from uuid import uuid4


def run(output):
    from tmo.domain.events import EventEnvelope
    from tmo.infrastructure.access_forensics.export import ForensicExports, ExportRetention, forensic_document
    from tmo.infrastructure.access_forensics.privacy import clean_evidence

    canary = "TMO_PRIVATE_CANARY_723"
    capture, session = str(uuid4()), str(uuid4())
    now = datetime.now(timezone.utc)
    evidence = clean_evidence({"origin": f"https://user:{canary}@example.com/private?token={canary}",
        "cookie": canary, "authorization": canary, "status": 403})
    assert evidence == {"origin": "https://example.com", "status": 403}
    event = EventEnvelope(uuid4(), "DiagnosticEvidenceRecorded", capture, 1, now, {
        "diagnostic_session_id": session, "stage": "navigation", "outcome": "FAILURE",
        "error_class": canary, "evidence": {"origin": f"https://example.com/?token={canary}", "cookie": canary},
        "started_at_utc": now.isoformat(), "finished_at_utc": now.isoformat(), "duration_ms": 1}, capture)
    events = [SimpleNamespace(envelope=event)]
    document = forensic_document(events, capture, session)
    assert canary not in json.dumps(document)
    with TemporaryDirectory() as tmp:
        paths = ForensicExports(tmp, ExportRetention(max_age_days=1, max_exports=2)).export(
            events, capture, session, now)
        assert paths and all(canary not in path.read_text(encoding="utf-8") for path in paths)
    Path(output).write_text(json.dumps({"status": "PASS", "scope": "packaged synthetic redaction and export",
        "frozen": bool(getattr(__import__("sys"), "frozen", False)), "canary_absent": True}, indent=2), encoding="utf-8")
