import json
from datetime import datetime, timezone
from pathlib import Path
import tempfile
import unittest
from uuid import uuid4

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.infrastructure.access_forensics import ForensicSession, Outcome
from tmo.infrastructure.access_forensics.reporting import build_report, ForensicReporter
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class ReportingTests(unittest.TestCase):
    def test_report_is_complete_sanitized_and_immutable(self):
        now = datetime.now(timezone.utc)
        capture, attempt = str(uuid4()), str(uuid4())
        session = ForensicSession(capture, attempt, capture, "https://user:secret@example.com/path?token=secret",
                                  SystemPhysicalClock())
        session.record("main_http_response", Outcome.SUCCESS, evidence={"status": 403})
        session.record("access_failure", Outcome.FAILURE, error_class="AccessFailure")
        session.failed = True
        with tempfile.TemporaryDirectory() as root:
            store = SQLiteEventStore(Path(root) / "events.sqlite")
            request = EventEnvelope(uuid4(), "CaptureRequested", capture, 1, now,
                                    {"original_url": "https://user:secret@example.com/path?token=secret",
                                     "target_utc": now.isoformat()}, capture)
            store.append_many((EventWrite(request),))
            store.append_many(session.writes(request.event_id, finish=True))
            events = store.list_events()
            report = build_report(events, capture, session.session_id, now)
            self.assertEqual(report["identity"]["original_origin"], "https://example.com")
            self.assertEqual(report["identity"]["original_target_utc"], now.isoformat())
            self.assertEqual(report["coverage"]["navigation"], "NOT_OBSERVED")
            self.assertEqual(report["coverage"]["main_http_response"], "OBSERVED")
            self.assertEqual(report["failure_analysis"]["first_observed"]["stage"], "main_http_response")
            self.assertEqual(report["root_cause"]["confidence"], "UNKNOWN")
            reporter = ForensicReporter(Path(root) / "reports")
            first = reporter.publish(events, capture, session.session_id, now)
            second = reporter.publish(events, capture, session.session_id, now)
            self.assertNotEqual(first, second)
            self.assertEqual({p.name for p in first.iterdir()}, {"forensic_report.json", "forensic_report.md",
                                                               "diagnostic_events.json", "failure_fingerprint.json"})
            for path in first.iterdir():
                self.assertNotIn("secret", path.read_text(encoding="utf-8"))
            self.assertEqual(json.loads((first / "forensic_report.json").read_text(encoding="utf-8")), report)

    def test_incomplete_session_cannot_be_published(self):
        capture, attempt = str(uuid4()), str(uuid4())
        session = ForensicSession(capture, attempt, capture, "https://example.com", SystemPhysicalClock())
        from types import SimpleNamespace
        events = [SimpleNamespace(envelope=session.event("ForensicSessionStarted", {}, None))]
        with self.assertRaisesRegex(ValueError, "completed"):
            build_report(events, capture, session.session_id, datetime.now(timezone.utc))
