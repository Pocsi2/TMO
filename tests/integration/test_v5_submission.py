import hashlib
import json
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_observation import ObservationService, ObservationWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.v5_snapshots import inspect_png
from .test_playwright_capture import _Handler, _LocalFixtureCapture


class TestClock:
    def __init__(self):
        self.instant = datetime.now(timezone.utc)
    def now_utc(self):
        return self.instant


class SubmissionBrowserTests(unittest.TestCase):
    def test_T07_T08_scheduled_worker_captures_and_verifies_png(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            clock = TestClock()
            target = clock.instant + timedelta(seconds=2)
            url = f"http://127.0.0.1:{server.server_port}/"
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            cid = pipeline.submit(url, target, authorize_observation=True, request_reconstruction=False)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            service = ObservationService(pipeline, lambda *_: _LocalFixtureCapture(MediaStore(root/"media"), server.server_port))
            worker = ObservationWorker(pipeline, service)
            try:
                pipeline.poll_schedule()
                worker.poll()
                self.assertIsNone(worker.future)
                time.sleep(max(0, (target-datetime.now(timezone.utc)).total_seconds()) + .05)
                clock.instant = datetime.now(timezone.utc)
                deadline = time.monotonic()+30
                while time.monotonic() < deadline:
                    pipeline.poll_schedule()
                    worker.poll()
                    if service.latest(cid, "V5ObservationCompleted"):
                        break
                    time.sleep(.05)
                self.assertIsNotNone(service.latest(cid, "V5ObservationCompleted"), worker.errors)
            finally:
                worker.close(wait=True)
            folder = service.folder(cid)
            image = (folder/"Observed.png").read_bytes()
            metadata = json.loads((folder/"observation.json").read_text(encoding="utf-8"))
            self.assertEqual(inspect_png(image), (metadata["image_width"], metadata["image_height"]))
            self.assertEqual(hashlib.sha256(image).hexdigest(), metadata["sha256"])
            self.assertEqual(metadata["target_utc"], target.isoformat())
            self.assertGreaterEqual(datetime.fromisoformat(metadata["captured_at_utc"]), target)
            manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["observation"], "OBSERVED")
            self.assertEqual(manifest["reconciliation"], "NOT_APPLICABLE")
            service.dispatch(cid)
            service.reconcile(cid)
            self.assertFalse(any(e.event_type == "V5ObservedOnly" for e in pipeline.events(cid)))
            self.assertEqual(manifest["artifacts"]["Observed.png"]["sha256"], metadata["sha256"])
            self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in pipeline.events(cid)), 1)
            import os
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
            from tmo.gui.v5_workspace import FilesystemWorkspace
            app = QApplication.instance() or QApplication([])
            window = FilesystemWorkspace(pipeline)
            try:
                window.select_file(window.model.index(str(folder/"Observed.png")))
                self.assertIn("OBSERVED", window.status.text())
                self.assertIn(str(folder/"Observed.png"), window.storage_text.toPlainText())
                self.assertIn("SHA-256:", window.storage_text.toPlainText())
                self.assertFalse(window.open_projection.isEnabled())
                self.assertIsNotNone(window.image.pixmap())
                self.assertFalse(window.image.pixmap().isNull())
            finally:
                window.close()
