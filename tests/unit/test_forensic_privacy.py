import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from uuid import uuid4

from tmo.domain.events import EventEnvelope
from tmo.infrastructure.access_forensics.privacy import clean_evidence, origin_only
from tmo.infrastructure.access_forensics.export import ForensicExports, ExportRetention, forensic_document


class ForensicPrivacyTests(unittest.TestCase):
    def test_redaction_rejects_unrecognized_values_and_credentials(self):
        clean = clean_evidence({"origin": "https://user:secret@example.com/private?token=secret#secret",
            "authorization": "secret", "method": "secret", "state": "secret", "version": "secret",
            "sha256": "secret", "width": -1, "status": 403})
        self.assertEqual(clean, {"origin": "https://example.com", "status": 403})
        self.assertEqual(origin_only("https://example.com:bad/?secret"), "")

    def test_export_and_retention_do_not_touch_unrelated_files(self):
        capture, session = str(uuid4()), str(uuid4())
        now = datetime.now(timezone.utc)
        event = EventEnvelope(uuid4(), "DiagnosticEvidenceRecorded", capture, 1, now, {
            "diagnostic_session_id": session, "stage": "navigation", "outcome": "FAILURE",
            "error_class": "secret", "evidence": {"origin": "https://example.com/?token=secret", "cookie": "secret"},
            "started_at_utc": now.isoformat(), "finished_at_utc": now.isoformat(), "duration_ms": 1,
        }, capture)
        events = [SimpleNamespace(envelope=event)]
        doc = forensic_document(events, capture, session)
        self.assertNotIn("secret", json.dumps(doc))
        with tempfile.TemporaryDirectory() as root:
            exports = ForensicExports(root, ExportRetention(max_age_days=1, max_exports=2))
            files = exports.export(events, capture, session, now)
            unrelated = Path(root) / "forensic-unrelated.json"
            unrelated.write_text("keep", encoding="utf-8")
            self.assertTrue(all("secret" not in p.read_text(encoding="utf-8") for p in files))
            self.assertEqual(exports.prune(now + timedelta(days=2)), 1)
            self.assertTrue(unrelated.exists())
            self.assertTrue(all(not p.exists() for p in files))
