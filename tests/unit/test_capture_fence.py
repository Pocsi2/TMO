import os
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Barrier
from uuid import uuid4

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class CaptureFenceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "events.sqlite"
        self.clock = SystemPhysicalClock()
        self.store = SQLiteEventStore(self.path)
        self.fence = CaptureFence(self.store, self.clock)
        now = self.clock.now_utc()
        self.window = CaptureWindow(now - timedelta(seconds=30), now + timedelta(minutes=2))

    def test_concurrent_claim_has_one_winner_across_connections(self):
        barrier = Barrier(8)
        def claim(i):
            fence = CaptureFence(SQLiteEventStore(self.path), self.clock)
            barrier.wait()
            try:
                return fence.claim("shared", str(i), self.window)
            except FenceConflict:
                return None
        with ThreadPoolExecutor(max_workers=8) as pool:
            winners = [token for token in pool.map(claim, range(8)) if token]
        self.assertEqual(len(winners), 1)
        self.assertTrue(self.fence.owns(winners[0]))

    def test_staging_and_completion_survive_reopen(self):
        token = self.fence.claim("capture", "browser", self.window)
        self.fence.stage(token, {"artifact_sha256": "test-reference"})
        self.fence.finish(token, "COMPLETED")
        reopened = CaptureFence(SQLiteEventStore(self.path), self.clock)
        self.assertEqual(reopened.inspect("capture")["state"], "COMPLETED")
        self.assertTrue(reopened.inspect("capture")["staged"])
        with self.assertRaises(FenceConflict):
            reopened.claim("capture", "http", self.window)

    def test_known_failure_requires_later_explicit_recovery(self):
        token = self.fence.claim("capture", "browser", self.window)
        now = self.clock.now_utc()
        failed = EventEnvelope(uuid4(), "CaptureFailed", "capture", 1, now,
                               {"attempt_id": "attempt-1"}, "capture", causation_id=token.claim_id)
        self.store.append(failed)
        self.fence.finish(token, "FAILED")
        with self.assertRaises(FenceConflict):
            self.fence.claim("capture", "browser", self.window)
        permit = EventEnvelope(uuid4(), "CaptureRetryScheduled", "capture", 1, now,
                               {"previous_attempt_id": "attempt-1"}, "capture", causation_id=failed.event_id)
        self.store.append(permit)
        with self.assertRaises(FenceConflict):
            self.fence.claim("capture", "http", self.window, recovery_event_id=permit.event_id)
        with self.assertRaises(FenceConflict):
            self.fence.claim("capture", "browser", CaptureWindow(self.window.start_utc,
                self.window.end_utc + timedelta(seconds=1)), recovery_event_id=permit.event_id)
        retry = self.fence.claim("capture", "browser", self.window, recovery_event_id=permit.event_id)
        self.assertTrue(self.fence.owns(retry))
        self.assertEqual(self.fence.inspect("capture")["generation"], 2)

    def test_process_exit_leaves_uncertain_and_never_reexecutes(self):
        code = """
import os, sys
from datetime import timedelta
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.capture_fence import CaptureFence
clock = SystemPhysicalClock()
now = clock.now_utc()
fence = CaptureFence(SQLiteEventStore(sys.argv[1]), clock)
fence.claim('interrupted', 'browser', CaptureWindow(now-timedelta(seconds=10), now+timedelta(minutes=2)))
os._exit(0)
"""
        env = os.environ.copy()
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
        subprocess.run([sys.executable, "-c", code, str(self.path)], check=True, timeout=30, env=env)
        reopened = CaptureFence(SQLiteEventStore(self.path), self.clock)
        self.assertEqual(reopened.inspect("interrupted")["state"], "EXECUTION_UNCERTAIN")
        with self.assertRaises(FenceConflict):
            reopened.claim("interrupted", "http", self.window)

    def test_uncertain_cannot_be_retried_with_a_permit(self):
        token = self.fence.claim("capture", "browser", self.window)
        self.fence.finish(token, "UNCERTAIN")
        permit = EventEnvelope(uuid4(), "AccessRecoveryAuthorized", "capture", 1,
                               self.clock.now_utc(), {"authorization_reference": "review-1"}, "capture")
        self.store.append(permit)
        with self.assertRaises(FenceConflict):
            self.fence.claim("capture", "http", self.window, recovery_event_id=permit.event_id)
