from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4
import unittest
from tmo.application.daily_series import schedule_daily_series
from tmo.application.scheduler import TemporalScheduler, ScheduleDecision
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore

class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.now

class DailySeriesTests(unittest.TestCase):
    def test_persist_reopen_and_evaluate_seven_days(self):
        with TemporaryDirectory() as tmp:
            clock = Clock()
            path = Path(tmp) / "tmo.sqlite3"
            store = SQLiteEventStore(path, clock=clock)
            anchor, series = clock.now, uuid4()
            requests = schedule_daily_series(store, clock, series, "https://example.org/", anchor)
            reopened = SQLiteEventStore(path, clock=clock)
            self.assertEqual(requests, schedule_daily_series(reopened, clock, series, "https://example.org/", anchor))
            self.assertEqual(len(reopened.list_events()), 21)
            scheduler = TemporalScheduler(clock)
            for day, request in enumerate(requests, 1):
                self.assertEqual(request.target_utc, anchor + timedelta(days=day))
                self.assertEqual(reopened.get_projection_for_request(str(request.request_id)).target_utc, request.target_utc)
                clock.now = request.target_utc
                self.assertEqual(scheduler.evaluate(request).decision, ScheduleDecision.DUE)
                clock.now = request.window.end_utc + timedelta(seconds=1)
                self.assertEqual(scheduler.evaluate(request).decision, ScheduleDecision.MISSED)
