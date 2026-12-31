from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from tmo.application.history_reader import HistoryReader
from tmo.domain.events import EventEnvelope
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class HistoryReaderTests(unittest.TestCase):
    def test_seek_and_replay_are_read_only(self):
        with TemporaryDirectory() as root:
            store = SQLiteEventStore(Path(root) / "events.sqlite")
            now = datetime.now(timezone.utc)
            store.append(EventEnvelope(uuid4(), "CaptureRequested", "capture", 1, now, {}, "capture"))
            first = store.list_events()[0]
            store.append(EventEnvelope(uuid4(), "ProjectionGeneratedForTest", "capture", 1, now, {}, "capture"))
            reader = HistoryReader(store)
            before = store.list_events()
            self.assertEqual(reader.seek("capture", first.recorded_at_utc - timedelta(microseconds=1)), ())
            self.assertEqual(reader.seek("capture", first.recorded_at_utc)[0], first)
            self.assertEqual(reader.replay("capture"), before)
            self.assertEqual(store.list_events(), before)
            with self.assertRaises(ValueError):
                reader.seek("capture", datetime.now())
