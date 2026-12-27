import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

from integration.test_playwright_capture import _seed_scheduled_request
from tmo.application.capture import CaptureFailed, CaptureWorker, FactualCaptureWorkflow
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.access_forensics import ForensicSession, Outcome
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class ReliabilityTests(unittest.IsolatedAsyncioTestCase):
    async def test_record_and_persistence_failures_preserve_original_exception(self):
        failure = CaptureFailed("original capture failure")
        class Failing:
            viewport = (1280, 800)
            async def capture(self, request, attempt, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                with ForensicSession("a", "b", "c", url, SystemPhysicalClock()).span("navigation"):
                    raise failure
        with tempfile.TemporaryDirectory() as root:
            store = SQLiteEventStore(Path(root) / "events.sqlite")
            now = datetime.now(timezone.utc)
            request = str(uuid4())
            _seed_scheduled_request(store, request, "https://example.com/", CaptureWindow(
                now - timedelta(seconds=5), now + timedelta(seconds=35)))
            with patch.object(ForensicSession, "record", side_effect=OSError("diagnostic failure")), \
                 patch.object(ForensicSession, "writes", side_effect=OSError("persistence failure")):
                with self.assertWarns(RuntimeWarning), self.assertRaises(CaptureFailed) as raised:
                    await FactualCaptureWorkflow(CaptureWorker(Failing()), store).capture_when_due(request, str(uuid4()))
            self.assertIs(raised.exception, failure)
            events = [e.envelope.event_type for e in store.list_events()]
            self.assertIn("CaptureFailed", events)
            self.assertNotIn("CaptureCompleted", events)

    def test_buffer_is_bounded_and_reports_drops(self):
        session = ForensicSession(str(uuid4()), str(uuid4()), str(uuid4()), "https://example.com", SystemPhysicalClock(), limit=8)
        for _ in range(1000):
            session.record_safely("resource_requested", Outcome.SUCCESS)
        self.assertEqual(len(session.records), 8)
        self.assertEqual(session.dropped, 992)
        self.assertEqual(len(session.writes(None)), 10)
