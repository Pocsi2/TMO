import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
import unittest
from uuid import uuid4

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore, IdempotencyConflict


class V5PipelineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root)
        self.target = datetime.now(timezone.utc) + timedelta(days=2)

    def test_submit_restart_and_duplicate(self):
        cid = str(uuid4())
        self.assertEqual(cid, self.pipeline.submit("https://example.org/", self.target, cid))
        folder = self.pipeline.folder(cid, datetime.fromisoformat(self.pipeline.events(cid)[0].payload["requested_at_utc"]))
        data = json.loads((folder/"request.json").read_text(encoding="utf-8"))
        self.assertEqual(data["capture_id"], cid)
        self.assertEqual(data["target_utc"], self.target.isoformat())
        self.assertEqual(cid, self.pipeline.submit("https://example.org/", self.target, cid))
        self.assertEqual(len(self.pipeline.events(cid)), 3)
        with self.assertRaises(IdempotencyConflict):
            self.pipeline.submit("https://example.org/other", self.target, cid)
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root)
        self.assertEqual(restored.recover(), [cid])
        self.assertEqual(restored.state(cid), "REQUESTED")
        self.assertEqual(json.loads((folder/"manifest.json").read_text())["request"]["target_utc"], self.target.isoformat())

    def test_validation_and_interrupted_job(self):
        with self.assertRaises(ValueError):
            self.pipeline.submit("https://example.org/", datetime.now())
        with self.assertRaises(ValueError):
            self.pipeline.submit("https://example.org/", self.target+timedelta(days=8))
        cid = self.pipeline.submit("https://example.org/", self.target)
        self.pipeline.transition(cid, "Resolving")
        self.pipeline.recover()
        self.assertEqual(self.pipeline.state(cid), "RETRY_WAIT")
        with self.assertRaises(ValueError):
            self.pipeline.transition(cid, "Blocked")

    def test_scheduler_persists_one_decision_without_changing_target(self):
        class Clock:
            instant = datetime.now(timezone.utc)
            def now_utc(self):
                return self.instant
        clock = Clock()
        pipeline = CapturePipeline(self.pipeline.store, self.root, clock)
        target = clock.instant + timedelta(seconds=60)
        cid = pipeline.submit("https://example.org/", target, authorize_observation=True)
        pipeline.poll_schedule()
        clock.instant = target
        pipeline.poll_schedule()
        pipeline.poll_schedule()
        events = pipeline.events(cid)
        self.assertEqual(sum(e.event_type == "V5CaptureDue" for e in events), 1)
        self.assertEqual(events[0].payload["target_utc"], target.isoformat())
        clock.instant = target + timedelta(seconds=31)
        pipeline.poll_schedule()
        self.assertEqual(sum(e.event_type == "V5CaptureMissed" for e in pipeline.events(cid)), 1)

    def test_folder_uses_requested_utc_date_across_midnight(self):
        class Clock:
            def now_utc(self):
                return datetime(2030, 1, 1, 23, 59, tzinfo=timezone.utc)
        pipeline = CapturePipeline(self.pipeline.store, self.root, Clock())
        cid = pipeline.submit("https://example.org/", Clock().now_utc()+timedelta(days=1))
        self.assertTrue((self.root/"captures"/"2030"/"01"/"01"/cid/"request.json").exists())

    def test_transient_retry_is_durable_and_bounded(self):
        class Clock:
            instant = datetime.now(timezone.utc)
            def now_utc(self):
                return self.instant
        clock = Clock()
        pipeline = CapturePipeline(self.pipeline.store, self.root, clock)
        cid = pipeline.submit("https://example.org/", self.target)
        def fail(_):
            raise OSError("temporary")
        worker = ReconstructionWorker(pipeline, fail)
        self.addCleanup(lambda: worker.close(wait=True))
        for delay in (1, 4, 0):
            worker.poll()
            worker.pending[cid].result(timeout=5)
            if delay:
                self.assertEqual(pipeline.state(cid), "RETRY_WAIT")
                self.assertFalse(pipeline.ready(cid))
                clock.instant += timedelta(seconds=delay)
            else:
                self.assertEqual(pipeline.state(cid), "FAILED")

    def test_failed_future_is_drained(self):
        from concurrent.futures import Future
        import sqlite3
        cid = self.pipeline.submit("https://example.org/", self.target)
        worker = ReconstructionWorker(self.pipeline)
        self.addCleanup(lambda: worker.close(wait=True))
        future = Future()
        future.set_exception(sqlite3.OperationalError("busy"))
        worker.pending[cid] = future
        worker.poll()
        self.assertIsNot(worker.pending.get(cid), future)
        self.assertIn("OperationalError", worker.errors)

    def test_preclaim_storage_failure_backs_off_and_pauses(self):
        import sqlite3
        from unittest.mock import patch
        cid = self.pipeline.submit("https://example.org/", self.target)
        worker = ReconstructionWorker(self.pipeline)
        self.addCleanup(lambda: worker.close(wait=True))
        with patch.object(self.pipeline, "transition", side_effect=sqlite3.OperationalError("busy")) as transition:
            for attempt in range(3):
                worker.poll()
                with self.assertRaises(sqlite3.OperationalError):
                    worker.pending[cid].result(timeout=5)
                worker.poll()
                self.assertNotIn(cid, worker.pending)
                count, deadline = worker.preclaim[cid]
                self.assertEqual(count, attempt+1)
                if attempt < 2:
                    worker.preclaim[cid] = (count, 0)
            for _ in range(5):
                worker.poll()
            self.assertEqual(transition.call_count, 3)
            worker.retry_storage()
            worker.poll()
            self.assertIn(cid, worker.pending)

    def test_worker_is_bounded_and_nonblocking(self):
        entered, release = Event(), Event()
        def resolve(cid):
            entered.set()
            release.wait(5)
            return "Missing snapshot"
        cid = self.pipeline.submit("https://example.org/", self.target)
        worker = ReconstructionWorker(self.pipeline, resolve)
        self.addCleanup(lambda: worker.close(wait=True))
        self.addCleanup(release.set)
        worker.poll()
        self.assertTrue(entered.wait(3))
        worker.poll()
        self.assertEqual(self.pipeline.state(cid), "RESOLVING")
        release.set()
        deadline = time.monotonic()+5
        while self.pipeline.state(cid) == "RESOLVING" and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")


try:
    from PySide6.QtWidgets import QApplication
except ImportError:
    QApplication = None


@unittest.skipIf(QApplication is None, "PySide6 required")
class V5GuiTests(unittest.TestCase):
    def test_create_and_browse_real_files(self):
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            window = FilesystemWorkspace(pipeline)
            window.url.setText("https://example.org/")
            window.target.setText((datetime.now(timezone.utc)+timedelta(days=2)).isoformat())
            window.save_draft()
            app.processEvents()
            ids = pipeline.recover()
            self.assertEqual(len(ids), 1)
            requested = datetime.fromisoformat(pipeline.events(ids[0])[0].payload["requested_at_utc"])
            folder = pipeline.folder(ids[0], requested)
            self.assertTrue((folder/"manifest.json").exists())
            self.assertFalse(list(folder.glob("*.png")))
            window.close()


if __name__ == "__main__":
    unittest.main()


class MetadataPublicationTests(unittest.TestCase):
    def test_transient_windows_sharing_violation_retries(self):
        from unittest.mock import patch
        from tmo.infrastructure.v5_workspace import publish_metadata
        with TemporaryDirectory() as temporary:
            destination = Path(temporary)/"request.json"
            original_replace = os.replace
            calls = []
            def replace_once(source, target):
                calls.append(source)
                if len(calls) == 1:
                    error = OSError("sharing violation")
                    error.winerror = 32
                    raise error
                return original_replace(source, target)
            with patch("tmo.infrastructure.v5_workspace.os.replace", side_effect=replace_once), \
                 patch("tmo.infrastructure.v5_workspace.time.sleep"):
                publish_metadata(destination, {"capture_id": "example"})
            self.assertEqual(len(calls), 2)
            self.assertEqual(json.loads(destination.read_text(encoding="utf-8"))["capture_id"], "example")

    def test_non_sharing_error_is_not_retried(self):
        from unittest.mock import patch
        from tmo.infrastructure.v5_workspace import publish_metadata
        with TemporaryDirectory() as temporary:
            with patch("tmo.infrastructure.v5_workspace.os.replace", side_effect=PermissionError("denied")) as replace:
                with self.assertRaises(PermissionError):
                    publish_metadata(Path(temporary)/"request.json", {})
            self.assertEqual(replace.call_count, 1)

    def test_sharing_violation_exhaustion_preserves_error(self):
        from unittest.mock import patch
        from tmo.infrastructure.v5_workspace import publish_metadata
        with TemporaryDirectory() as temporary:
            destination = Path(temporary)/"request.json"
            error = OSError("lock violation")
            error.winerror = 33
            with patch("tmo.infrastructure.v5_workspace.os.replace", side_effect=error) as replace, \
                 patch("tmo.infrastructure.v5_workspace.time.sleep") as sleep:
                with self.assertRaises(OSError) as raised:
                    publish_metadata(destination, {})
            self.assertIs(raised.exception, error)
            self.assertEqual(replace.call_count, 6)
            self.assertEqual(sleep.call_count, 5)
            self.assertFalse(destination.exists())
            self.assertEqual(list(Path(temporary).iterdir()), [])
