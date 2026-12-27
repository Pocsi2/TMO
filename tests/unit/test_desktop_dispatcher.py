import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock
from tmo.domain.temporal import CaptureRequest
from tmo.application.projection_service import ProjectionService
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.gui.dispatcher import DesktopDispatcher

class DispatcherTests(unittest.TestCase):
    def test_only_opted_in_due_requests_are_dispatched(self):
        with TemporaryDirectory() as tmp:
            store = SQLiteEventStore(Path(tmp)/"tmo.sqlite3")
            now = datetime.now(timezone.utc)
            a = CaptureRequest.create("https://example.org/", now-timedelta(days=1), now)
            b = CaptureRequest.create("https://example.org/", now-timedelta(days=1), now)
            ProjectionService(store).commit_request(a)
            ProjectionService(store).commit_request(b, evidence_references=("desktop:physical-capture-opt-in",))
            dispatcher = DesktopDispatcher(store, tmp)
            dispatcher.pool.shutdown()
            dispatcher.pool = Mock()
            dispatcher.pool.submit.return_value.done.return_value = False
            dispatcher.poll()
            self.assertEqual(list(dispatcher.jobs), [str(b.request_id)])
            dispatcher.poll()
            dispatcher.pool.submit.assert_called_once()

    def test_missed_is_durable_and_not_repeated(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"tmo.sqlite3"
            store = SQLiteEventStore(path)
            now = datetime.now(timezone.utc)
            request = CaptureRequest.create("https://example.org/", now-timedelta(days=2), now-timedelta(days=1))
            ProjectionService(store).commit_request(request, evidence_references=("desktop:physical-capture-opt-in",))
            for _ in range(2):
                dispatcher = DesktopDispatcher(SQLiteEventStore(path), tmp)
                dispatcher.poll()
                self.assertFalse(dispatcher.jobs)
                dispatcher.close()
            outcomes = [e.envelope for e in store.list_events() if e.envelope.event_type == "DesktopDispatchOutcome"]
            self.assertEqual(len(outcomes), 1)
            self.assertEqual(outcomes[0].payload["disposition"], "WINDOW_MISSED")

    def test_recovery_rejects_unclaimed_capture(self):
        with TemporaryDirectory() as tmp:
            store = SQLiteEventStore(Path(tmp)/"tmo.sqlite3")
            now = datetime.now(timezone.utc)
            request = CaptureRequest.create("https://example.org/", now-timedelta(days=1), now)
            ProjectionService(store).commit_request(request, evidence_references=("desktop:physical-capture-opt-in",))
            dispatcher = DesktopDispatcher(store, tmp)
            try:
                with self.assertRaises(ValueError):
                    dispatcher.authorize_recovery(str(request.request_id), "operator-1")
            finally:
                dispatcher.close()
