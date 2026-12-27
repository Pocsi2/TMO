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
