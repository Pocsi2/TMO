"""Runtime verification using the production worker and browser on loopback only."""
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_observation import ObservationWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture, ScopedBrowserGuard
from tmo.infrastructure.v5_snapshots import inspect_png
from .test_playwright_capture import _Handler, _TestOnlyLocalGuard, _TestOnlyLocalProxy


class AdvancingTestClock:
    def __init__(self):
        self.anchor = datetime.now(timezone.utc)
        self.monotonic_anchor = time.monotonic()

    def now_utc(self):
        return self.anchor + timedelta(seconds=time.monotonic() - self.monotonic_anchor)


class RecordingHandler(_Handler):
    requests_seen = []
    def do_GET(self):
        self.requests_seen.append(self.path)
        super().do_GET()


class RuntimeExecutionTests(unittest.TestCase):
    def test_target_window_boundaries(self):
        class BoundaryClock:
            def __init__(self):
                self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
            def now_utc(self):
                return self.instant
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            clock = BoundaryClock()
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            target = clock.instant + timedelta(days=1)
            cid = pipeline.submit("https://example.org/", target, authorize_observation=True,
                                  request_reconstruction=False)
            def kinds():
                return [event.event_type for event in pipeline.events(cid)]
            clock.instant = target - timedelta(seconds=10)
            pipeline.poll_schedule()
            self.assertNotIn("V5CaptureDue", kinds())
            clock.instant = target - timedelta(microseconds=1)
            pipeline.poll_schedule()
            self.assertNotIn("V5CaptureDue", kinds())
            clock.instant = target
            pipeline.poll_schedule()
            self.assertEqual(kinds().count("V5CaptureDue"), 1)
            clock.instant = target + timedelta(seconds=30)
            pipeline.poll_schedule()
            self.assertNotIn("V5CaptureMissed", kinds())
            clock.instant += timedelta(microseconds=1)
            pipeline.poll_schedule()
            self.assertIn("V5CaptureMissed", kinds())

    def test_real_scheduled_browser_and_artifact(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), RecordingHandler)
        RecordingHandler.requests_seen = []
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with TemporaryDirectory() as temporary:
            root = Path(os.environ.get("TMO_RUNTIME_EVIDENCE", temporary))
            root.mkdir(parents=True, exist_ok=True)
            self.assertFalse((root/"tmo.sqlite3").exists(), "Evidence directory must be fresh")
            clock = AdvancingTestClock()
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            url = f"http://127.0.0.1:{server.server_port}/"
            target = clock.now_utc() + timedelta(seconds=3)
            cid = pipeline.submit(url, target, authorize_observation=True, request_reconstruction=False)
            job = pipeline.registered_job(cid)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            self.assertEqual(pipeline.registered_job(cid), job)
            worker = ObservationWorker(pipeline)
            # Only the network boundary is adapted for the local fixture. The production
            # ScopedPlaywrightCapture, authorization callback, worker and fence remain real.
            local_guard = _TestOnlyLocalGuard(server.server_port)
            with patch.object(ScopedPlaywrightCapture, "_proxy", lambda _: _TestOnlyLocalProxy(server.server_port)), \
                 patch.object(ScopedBrowserGuard, "validate_url", staticmethod(local_guard.validate_url)), \
                 patch.object(pipeline, "observation_authorized", wraps=pipeline.observation_authorized) as auth:
                try:
                    pipeline.poll_schedule()
                    worker.poll()
                    self.assertIsNone(worker.future)
                    time.sleep(max(0, (target-clock.now_utc()).total_seconds()) + .05)
                    deadline = time.monotonic() + 30
                    while time.monotonic() < deadline:
                        pipeline.poll_schedule()
                        worker.poll()
                        if any(e.event_type == "V5ObservationCompleted" for e in pipeline.events(cid)):
                            break
                        time.sleep(.05)
                finally:
                    worker.close(wait=True)
                self.assertGreater(auth.call_count, 0)
            events = pipeline.events(cid)
            kinds = [e.event_type for e in events]
            for kind in ("V5CaptureDue", "V5CaptureClaimed", "V5CaptureStarted",
                         "V5ObservedArtifactVerified", "V5ObservationCompleted"):
                self.assertEqual(kinds.count(kind), 1, (kind, kinds, worker.errors))
            self.assertIn("/", RecordingHandler.requests_seen)
            folder = pipeline.folder(cid, events[0].occurred_at_utc)
            png = folder/"Observed.png"
            content = png.read_bytes()
            manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
            observation = json.loads((folder/"observation.json").read_text(encoding="utf-8"))
            self.assertEqual(inspect_png(content), (observation["image_width"], observation["image_height"]))
            self.assertEqual(hashlib.sha256(content).hexdigest(), observation["sha256"])
            self.assertEqual(manifest["artifacts"]["Observed.png"]["sha256"], observation["sha256"])
            self.assertEqual(manifest["observation"], "OBSERVED")
            self.assertEqual(observation["target_utc"], target.isoformat())
            self.assertGreaterEqual(datetime.fromisoformat(observation["captured_at_utc"]), target)
            # Repeated delivery must not launch a second capture.
            worker.service.dispatch(cid)
            self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in pipeline.events(cid)), 1)
            os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
            from PySide6.QtWidgets import QApplication
            from tmo.gui.v5_workspace import FilesystemWorkspace
            app = QApplication.instance() or QApplication([])
            window = FilesystemWorkspace(pipeline)
            ui_path = None
            try:
                window.timer.stop()
                window.show()
                app.processEvents()
                index = window.model.index(str(png))
                self.assertTrue(index.isValid())
                window.tree.setCurrentIndex(index)
                app.processEvents()
                window.select_file(index)
                self.assertIn("OBSERVED", window.status.text())
                self.assertIsNotNone(window.image.pixmap())
                self.assertFalse(window.image.pixmap().isNull())
                if os.environ.get("TMO_RUNTIME_EVIDENCE"):
                    ui_path = root/"filesystem-ui.png"
                    self.assertTrue(window.grab().save(str(ui_path), "PNG"))
            finally:
                window.timer.stop()
                window.hide()
            if os.environ.get("TMO_RUNTIME_EVIDENCE"):
                (root/"runtime-proof.json").write_text(json.dumps({
                    "capture_id": cid, "job_id": job.payload["job_id"],
                    "target_utc": target.isoformat(), "captured_at_utc": observation["captured_at_utc"],
                    "png": str(png), "bytes": len(content), "dimensions": list(inspect_png(content)),
                    "sha256": observation["sha256"], "manifest": str(folder/"manifest.json"),
                    "browser_version": observation["browser_version"], "events": kinds,
                    "authorization_checks": auth.call_count, "fixture_requests": RecordingHandler.requests_seen,
                    "ui_pixmap_verified": True, "ui_screenshot": str(ui_path)}, indent=2), encoding="utf-8")
