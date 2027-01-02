"""Real Chromium projection and observation using an isolated loopback fixture."""
import hashlib
import json
import os
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.application.v5_observation import ObservationService
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.v5_snapshots import inspect_png
from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture, ScopedBrowserGuard
from .test_playwright_capture import _TestOnlyLocalGuard, _TestOnlyLocalProxy
from .test_runtime_execution import AdvancingTestClock


class Page(BaseHTTPRequestHandler):
    version = 1
    missing = False
    corrupt = False
    optional = False
    layer_png = b""

    def do_GET(self):
        if self.path == "/filtered":
            effect = "filter:invert(1);" if self.version == 2 else ""
            body = (f'<html><body style="margin:0;background:white"><img src="/constant.png" '
                    f'style="position:absolute;left:10px;top:10px;{effect}"></body></html>').encode()
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/static-vertical":
            body = (b'<html><body style="margin:0;background:white;height:3500px">'
                    b'<img src="/version.png" style="position:absolute;left:10px;top:2000px"></body></html>')
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/" and not (self.missing or self.corrupt or self.optional):
            body = (b'<html><body style="margin:0;background:white"><img src="/version.png" '
                    b'style="position:absolute;left:10px;top:10px"></body></html>')
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/version.png", "/constant.png"):
            from PySide6.QtGui import QImage, QColor
            from PySide6.QtCore import QBuffer, QIODevice
            image = QImage(240, 120, QImage.Format_RGB32)
            image.fill(QColor("#174f91" if self.version == 1 or self.path == "/constant.png" else "#a33020"))
            buffer = QBuffer()
            buffer.open(QIODevice.WriteOnly)
            image.save(buffer, "PNG")
            body = bytes(buffer.data())
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path in ("/static", "/layer.png"):
            body = (b'<html><body style="margin:0;background:white"><img src="/layer.png" '
                    b'style="position:absolute;left:10px;top:10px"><img src="/layer.png" '
                    b'style="position:absolute;left:50px;top:10px"></body></html>'
                    if self.path == "/static" else self.layer_png)
            self.send_response(200)
            self.send_header("Content-Type", "text/html" if self.path == "/static" else "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/corrupt.png":
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.end_headers()
            self.wfile.write(b"not an image")
            return
        if self.path in ("/missing.png", "/analytics.js"):
            self.send_error(404)
            return
        body = ("<!doctype html><html><body style='background:" +
                ("#174f91" if self.version == 1 else "#a33020") +
                ";color:white'><h1>Version " + str(self.version) + "</h1>" +
                ("<article><img width='240' height='120' src='/missing.png'></article>" if self.missing else "") +
                ("<article><img width='240' height='120' src='/corrupt.png'></article>" if self.corrupt else "") +
                ("<aside><img src='/missing.png'></aside><script src='/analytics.js'></script>" if self.optional else "") + "</body></html>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class TemporalProjectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(os.environ.get("TMO_PROJECTION_EVIDENCE", self.tmp.name))
        self.root.mkdir(parents=True, exist_ok=True)
        self.assertFalse((self.root/"tmo.sqlite3").exists())
        self.clock = AdvancingTestClock()
        self.pipeline = self.reopen()
        Page.version, Page.missing, Page.corrupt, Page.optional = 1, False, False, False
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Page)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        port = self.server.server_port
        guard = _TestOnlyLocalGuard(port)
        self.proxy = patch.object(ScopedPlaywrightCapture, "_proxy", lambda _: _TestOnlyLocalProxy(port))
        self.guard = patch.object(ScopedBrowserGuard, "validate_url", staticmethod(guard.validate_url))
        self.proxy.start()
        self.guard.start()
        self.addCleanup(self.proxy.stop)
        self.addCleanup(self.guard.stop)
        self.url = f"http://127.0.0.1:{port}/"

    def reopen(self):
        return CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)

    def submit(self, seconds=12):
        target = self.clock.now_utc()+timedelta(seconds=seconds)
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        return cid, target

    def advance_to_target(self, target):
        # Keep real browser execution bounded by a generous pre-target interval;
        # only the test clock advances to exercise dispatch.
        self.clock.anchor += target - self.clock.now_utc() + timedelta(milliseconds=100)

    def project(self, cid):
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        try:
            worker.run(cid)
        finally:
            worker.close(wait=True)
    def projection_diagnostics(self, cid):
        return [(event.event_type, event.payload) for event in self.pipeline.events(cid)
                if "Block" in event.event_type or "Fail" in event.event_type]

    def test_static_browser_layers_publish_and_recover(self):
        from PySide6.QtGui import QImage, QColor
        image = QImage(30, 20, QImage.Format_RGB32)
        image.fill(QColor("red"))
        path = self.root/"fixture-layer.png"
        self.assertTrue(image.save(str(path), "PNG"))
        Page.layer_png = path.read_bytes()
        target = self.clock.now_utc() + timedelta(days=1)
        cid = self.pipeline.submit(self.url+"static", target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED",
            [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
        folder = self.pipeline.materialize(cid)
        self.assertTrue((folder/"composition_manifest.json").is_file())
        restored = self.reopen()
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        SnapshotReconstruction(restored).verify_published(cid, manifest)
        composition_path = folder/"composition_manifest.json"
        original_composition = composition_path.read_bytes()
        composition = json.loads(composition_path.read_text(encoding="utf-8"))
        self.assertEqual(composition["manifest_schema"], "pixel-composition/1")
        self.assertEqual(composition["projection_artifact_id"], manifest["artifact_id"])
        self.assertEqual(composition["dimensions"], [1280, 800])
        self.assertEqual(composition["source_operation_id"], manifest["source_operation_id"])
        self.assertEqual(len(composition["selected_versions"]), 2)
        for version in composition["regions"]:
            region = version["region"]
            self.assertTrue(region["provenance"].startswith("RECTANGULAR_CROP_OF_SHA256:"))
            self.assertEqual(hashlib.sha256((self.root/region["artifact_path"]).read_bytes()).hexdigest(),
                             region["artifact_sha256"])
        self.assertEqual(hashlib.sha256((folder/"projection/source.png").read_bytes()).hexdigest(), composition["source_sha256"])
        self.assertEqual(hashlib.sha256((folder/"projection/projection.png").read_bytes()).hexdigest(), composition["projection_sha256"])
        composition["regions"][0]["region"]["provenance"] = "invalid"
        composition_path.write_text(json.dumps(composition), encoding="utf-8")
        with self.assertRaises(ValueError):
            SnapshotReconstruction(restored).verify_published(cid, manifest)
        composition_path.write_bytes(original_composition)
        manifest["artifact_id"] = "changed"
        with self.assertRaises(ValueError):
            SnapshotReconstruction(restored).verify_published(cid, manifest)
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        manifest["format"] = "JPEG"
        with self.assertRaises(ValueError):
            SnapshotReconstruction(restored).verify_published(cid, manifest)
        self.assertIsNotNone(restored.registered_job(cid))

    def test_static_vertical_composition_preserves_document_coordinates(self):
        from PySide6.QtGui import QImage
        for mode, height in (("EXTENDED_VIEWPORT", 2400), ("FULL_PAGE", 3500)):
            with self.subTest(mode=mode):
                cid = self.pipeline.submit(self.url+"static-vertical", self.clock.now_utc()+timedelta(days=1),
                    authorize_observation=True, request_reconstruction=True,
                    projection_strategy="CARRY_FORWARD_LAST_OBSERVATION", capture_mode=mode)
                self.project(cid)
                self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED",
                    [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
                folder = self.pipeline.materialize(cid)
                image = QImage(str(folder/"projection/projection.png"))
                self.assertEqual((image.width(), image.height()), (1280, height))
                self.assertEqual(image.pixelColor(20, 2010).name(), "#174f91")
                self.assertIsNotNone(self.pipeline.registered_job(cid))

    def test_seven_day_projection_is_immediate_and_job_is_immutable(self):
        target = self.clock.now_utc() + timedelta(days=7, seconds=-1)
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        job = self.pipeline.registered_job(cid)
        self.project(cid)
        self.assertLess(self.clock.now_utc(), target)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["target_utc"], target.isoformat())
        self.assertEqual(job.payload["target_utc"], target.isoformat())
        self.assertEqual(self.reopen().registered_job(cid), job)
        self.assertFalse((folder/"observation/observed.png").exists())

    def test_pixel_projection_on_text_page_replays_without_dom_adapter(self):
        from tmo.infrastructure.browser_layer_adapter import BrowserLayerAdapter
        target = self.clock.now_utc() + timedelta(seconds=120)
        cid = self.pipeline.submit(self.url+"text", target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        with patch.object(BrowserLayerAdapter, "attach", side_effect=AssertionError("DOM adapter invoked")):
            self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED",
                         [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        composition = json.loads((folder/"composition_manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["renderer_version"], "pixel-temporal/1")
        self.assertEqual(composition["manifest_schema"], "pixel-composition/1")
        self.assertEqual(len(composition["selected_versions"]), 2)
        source = (folder/"projection/source.png").read_bytes()
        projection = (folder/"projection/projection.png").read_bytes()
        self.assertEqual(hashlib.sha256(source).hexdigest(), composition["source_sha256"])
        self.assertEqual(hashlib.sha256(projection).hexdigest(), composition["projection_sha256"])
        self.assertEqual(composition["source_byte_size"], len(source))
        self.assertEqual(composition["projection_byte_size"], len(projection))
        self.assertEqual(composition["temporal_coordinates"]["target_utc"], target.isoformat())
        self.assertEqual(composition["temporal_coordinates"]["target_timezone"], "UTC")
        self.assertTrue(composition["pixel_comparison"]["equal"])
        self.assertEqual(composition["source_pixel_sha256"], composition["projection_pixel_sha256"])
        SnapshotReconstruction(self.reopen()).verify_published(cid, manifest)
        self.assertEqual(self.reopen().registered_job(cid).payload["target_utc"], target.isoformat())

    def test_pixel_render_failure_preserves_scheduled_job(self):
        from tmo.application.temporal_compositor import CompositionBlocked
        cid, _ = self.submit(120)
        job = self.pipeline.registered_job(cid)

        with patch("tmo.application.pixel_projection.create_pixel_projection",
                   side_effect=CompositionBlocked("Pixel rendering unavailable")):
            self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")
        self.assertEqual(self.pipeline.registered_job(cid), job)
        self.assertIsNotNone(job)

    def test_reconcile_compares_real_browser_resource_versions(self):
        from tmo.application.v5_observation import ObservationService
        cid, target = self.submit(120)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        folder = self.pipeline.materialize(cid)
        source = (folder/"projection/source.png").read_bytes()
        projection = (folder/"projection/projection.png").read_bytes()
        Page.version = 2
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        service.reconcile(cid)
        result = json.loads((folder/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual(result["pixel_details"]["status"], "PIXEL_DIFFERENT")
        self.assertGreater(result["pixel_details"]["changed_pixels"], 0)
        self.assertTrue(any(r["change"] == "CHANGED" for r in result["pixel_region_comparison"]["regions"]))
        self.assertEqual(result["resource_comparison"]["status"], "UNKNOWN")
        self.assertEqual(result["rendering_comparison"]["differences"], {})
        diff = (folder/result["difference_artifact"]["path"]).read_bytes()
        self.assertEqual(hashlib.sha256(diff).hexdigest(), result["difference_artifact"]["sha256"])
        self.assertEqual((folder/"projection/source.png").read_bytes(), source)
        self.assertEqual((folder/"projection/projection.png").read_bytes(), projection)
        self.assertEqual(self.reopen().state(cid), "RECONSTRUCTED")
        from PySide6.QtWidgets import QApplication
        from tmo.gui.temporal_navigator import TemporalNavigator
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        with patch.object(ScopedPlaywrightCapture, "capture", side_effect=AssertionError("Navigation captured")) as browser:
            navigator = TemporalNavigator(self.pipeline, cid)
            try:
                navigator.show()
                app.processEvents()
                navigator.version.setCurrentIndex(0)
                self.assertIn("INFERRED: 2", navigator.info.text())
                resolution = json.loads(navigator.evidence.toPlainText())["temporal_resolution"]
                self.assertEqual(resolution["region_counts"], {"KNOWN": 0, "INFERRED": 2, "UNKNOWN": 0})
                self.assertEqual(resolution["target_utc"], target.isoformat())
                self.assertEqual(resolution["rule_version"], "carry-forward/1")
                if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                    app.processEvents()
                    self.assertTrue(navigator.grab().save(str(self.root/"projection-navigator.png"), "PNG"))
                self.assertTrue(navigator.source_button.isEnabled())
                navigator.source_button.click()
                self.assertIn("Fuente T0", navigator.info.text())
                self.assertIsNotNone(navigator.image.pixmap())
                navigator.version.setCurrentIndex(2)
                self.assertTrue(navigator.difference_button.isEnabled())
                navigator.difference_button.click()
                self.assertIn("Mapa de diferencias", navigator.info.text())
                self.assertIn("CHANGED", navigator.evidence.toPlainText())
                navigator.version_button.click()
                self.assertIn("RECONCILED", navigator.info.text())
                if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                    navigator.evidence.show()
                    app.processEvents()
                    navigator.grab().save(str(self.root/"phase5-navigator.png"), "PNG")
                navigator.cutoff.setText(navigator.versions[0]["recorded_at_utc"])
                navigator.seek()
                self.assertEqual(navigator.version.count(), 1)
                self.assertFalse(navigator.difference_button.isEnabled())
                browser.assert_not_called()
            finally:
                # Avoid Qt's offscreen Windows close/last-window shutdown path.
                navigator.render_timer.stop()
                navigator.hide()
                navigator.deleteLater()
        diff_path = folder/result["difference_artifact"]["path"]
        diff_path.write_bytes(b"corrupted")
        try:
            with self.assertRaises(ValueError):
                service.reconcile(cid)
        finally:
            diff_path.write_bytes(diff)

    def test_reconciliation_preserves_factual_viewport_for_full_page_projection(self):
        from tmo.application.v5_observation import ObservationService
        cid = self.pipeline.submit(self.url+"static-vertical", self.clock.now_utc()+timedelta(seconds=120),
            authorize_observation=True, request_reconstruction=True, capture_mode="FULL_PAGE",
            projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        target = datetime.fromisoformat(self.pipeline.events(cid)[0].payload["target_utc"])
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        result = json.loads((self.pipeline.materialize(cid)/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual(result["pixel_details"]["status"], "DIFFERENT_DIMENSIONS")
        self.assertIsNone(result["difference_artifact"])
        self.assertIn("size", result["rendering_comparison"]["differences"])

    def test_factual_css_change_does_not_claim_resource_equivalence(self):
        from tmo.application.v5_observation import ObservationService
        cid = self.pipeline.submit(self.url+"filtered", self.clock.now_utc()+timedelta(seconds=120),
            authorize_observation=True, request_reconstruction=True,
            projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        target = datetime.fromisoformat(self.pipeline.events(cid)[0].payload["target_utc"])
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        Page.version = 2
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        result = json.loads((self.pipeline.materialize(cid)/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual(result["pixel_details"]["status"], "PIXEL_DIFFERENT")
        self.assertEqual(result["resource_comparison"]["status"], "UNKNOWN")
        self.assertTrue(any(r["change"] == "CHANGED" for r in result["pixel_region_comparison"]["regions"]))

    def test_immediate_projection_then_factual_observation_and_replay(self):
        cid, target = self.submit(30)
        self.assertEqual(self.pipeline.state(cid), "REQUESTED")
        job = self.pipeline.registered_job(cid)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["projection"]["status"], "MATERIALIZED")
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertEqual(manifest["reconciliation"], "WAITING_FOR_OBSERVATION")
        projection = (folder/"projection/projection.png").read_bytes()
        source = manifest["projection"]["source"]
        self.assertEqual(source["strategy"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertEqual(source["assumptions"], ["SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET"])
        self.assertLess(self.clock.now_utc(), target)
        self.assertEqual(inspect_png(projection), tuple(source["viewport"]))
        self.assertEqual(hashlib.sha256((folder/"projection/source.png").read_bytes()).hexdigest(), source["sha256"])
        self.assertEqual(hashlib.sha256(projection).hexdigest(), manifest["projection"]["sha256"])
        self.assertTrue(source["resolved_resources"])
        from PySide6.QtGui import QImage
        self.assertEqual(QImage.fromData(projection, "PNG").convertToFormat(QImage.Format_RGBA8888),
                         QImage(str(folder/"projection/source.png")).convertToFormat(QImage.Format_RGBA8888))
        self.assertTrue((folder/"composition_manifest.json").is_file())
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        window = FilesystemWorkspace(self.pipeline)
        try:
            window.timer.stop()
            window.show()
            app.processEvents()
            window.select_file(window.model.index(str(folder)))
            self.assertFalse(window.image.pixmap().isNull())
            self.assertIn("T0", window.artifact_label.text())
            if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                window.grab().save(str(self.root/"projection-ui.png"), "PNG")
        finally:
            # Avoid the Windows offscreen last-window shutdown path.
            window.timer.stop()
            window.hide()
            window.deleteLater()
        self.pipeline = self.reopen()
        self.assertEqual(self.pipeline.registered_job(cid), job)
        self.assertEqual((folder/"projection/projection.png").read_bytes(), projection)
        Page.version = 2
        # Advance the test clock after exercising the GUI so UI latency does
        # not consume the capture window.
        self.clock.monotonic_anchor -= (target-self.clock.now_utc()).total_seconds()
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        service.dispatch(cid)
        document = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(document["observation"], "OBSERVED")
        self.assertEqual(document["reconciliation"], "RECONCILED")
        observed = (folder/"observation/observed.png").read_bytes()
        self.assertNotEqual(projection, observed)
        self.assertEqual((folder/"reconciliation/reconciled.png").read_bytes(), observed)
        self.assertEqual((folder/"projection/projection.png").read_bytes(), projection)
        self.assertEqual(document["request"]["target_utc"], target.isoformat())
        self.assertGreaterEqual(document["observation_details"]["captured_at_utc"], target.isoformat())
        events = [e.event_type for e in self.pipeline.events(cid)]
        self.assertEqual(events.count("V5CaptureClaimed"), 1)
        self.assertEqual(events.count("V5Reconciled"), 1)
        self.assertEqual(events.count("V5ReconciliationStarted"), 1)
        self.assertLess(events.index("V5ObservationCompleted"), events.index("V5ReconciliationStarted"))
        self.assertLess(events.index("V5ReconciliationStarted"), events.index("V5Reconciled"))
        self.assertIn("V5ReconstructionSourceCompleted", events)
        from tmo.application.capture_timeline import CaptureTimeline
        timeline = CaptureTimeline(self.pipeline.store, self.pipeline.folder)
        latest = timeline.view(cid)
        self.assertEqual([v["role"] for v in latest["versions"]], ["PROJECTED", "OBSERVED", "RECONCILED"])
        projected_at = latest["versions"][0]["recorded_at_utc"]
        from datetime import datetime
        historical = timeline.view(cid, datetime.fromisoformat(projected_at))
        self.assertEqual([v["role"] for v in historical["versions"]], ["PROJECTED"])
        self.assertEqual(historical["observation"], "SCHEDULED")
        started = next(e for e in latest["events"] if e["type"] == "V5ReconciliationStarted")
        self.assertEqual(timeline.view(cid, datetime.fromisoformat(started["recorded_at_utc"]))["reconciliation"], "RUNNING")
        relations = [edge["relationship"] for edge in latest["edges"]]
        self.assertEqual(relations.count("CARRY_FORWARD"), 1)
        self.assertEqual(relations.count("COMPARES"), 2)
        count = len(self.pipeline.store.list_events())
        with patch.object(ScopedPlaywrightCapture, "capture", side_effect=AssertionError("Navigation captured")) as browser:
            workspace = FilesystemWorkspace(self.pipeline)
            workspace.timer.stop()
            workspace.select_file(workspace.model.index(str(folder)))
            self.assertTrue(workspace.temporal_navigation.isEnabled())
            workspace.temporal_navigation.click()
            dialog = workspace.temporal_dialog
            self.assertIsNotNone(dialog)
            try:
                dialog.cutoff.setText(projected_at)
                dialog.seek()
                self.assertEqual(dialog.version.count(), 1)
                self.assertFalse(dialog.image.pixmap().isNull())
                dialog.latest()
                self.assertEqual(dialog.version.count(), 3)
                if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                    dialog.show()
                    from PySide6.QtWidgets import QApplication
                    QApplication.instance().processEvents()
                    dialog.grab().save(str(self.root/"timeline-ui.png"), "PNG")
                for index in range(3):
                    dialog.version.setCurrentIndex(index)
                    self.assertFalse(dialog.image.pixmap().isNull())
            finally:
                dialog.hide()
                dialog.deleteLater()
                workspace.timer.stop()
                workspace.hide()
                workspace.deleteLater()
            from tmo.gui.temporal_navigator import TemporalNavigator
            closing = TemporalNavigator(self.pipeline, cid)
            from PySide6.QtGui import QCloseEvent
            closing.show()
            app.sendEvent(closing, QCloseEvent())
            closing.hide()
            closing.deleteLater()
            with patch.object(closing.timeline, "read_version", side_effect=AssertionError("Read after close")) as read:
                app.processEvents()
                read.assert_not_called()
            browser.assert_not_called()
        self.assertEqual(len(self.pipeline.store.list_events()), count)
        if os.environ.get("TMO_PROJECTION_EVIDENCE"):
            (self.root/"proof.json").write_text(json.dumps({"capture_id":cid, "folder":str(folder),
                "target":target.isoformat(), "source":source, "events":events,
                "projection_sha256":hashlib.sha256(projection).hexdigest(),
                "observation_sha256":hashlib.sha256(observed).hexdigest(),
                "comparison":json.loads((folder/"reconciliation/reconciled.json").read_text())["comparison"]
                }, indent=2), encoding="utf-8")

    def test_missing_web_resource_preserves_observed_pixels_and_job(self):
        Page.missing = True
        cid, target = self.submit(60)
        job = self.pipeline.registered_job(cid)
        self.project(cid)
        document = json.loads((self.pipeline.materialize(cid)/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(document["projection"]["status"], "MATERIALIZED")
        completed = next(e for e in self.pipeline.events(cid) if e.event_type == "V5ReconstructionSourceCompleted")
        self.assertTrue(any(r["failed"] and "/missing.png" in r["url"] for r in completed.payload["resources"]))
        self.assertEqual(document["observation"], "SCHEDULED")
        self.assertEqual(self.pipeline.registered_job(cid), job)
        self.assertTrue((self.pipeline.materialize(cid)/"projection/projection.png").is_file())

    def test_legacy_disabled_request_never_acquires_source(self):
        cid = self.pipeline.submit(self.url, self.clock.now_utc()+timedelta(seconds=60),
            authorize_observation=True, request_reconstruction=False)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "NOT_REQUESTED")
        self.assertFalse(any(e.event_type == "V5ReconstructionSourceStarted" for e in self.pipeline.events(cid)))

    def test_target_already_reached_blocks_without_source_navigation(self):
        cid, target = self.submit(1)
        self.clock.monotonic_anchor -= 2
        self.project(cid)
        document = json.loads((self.pipeline.materialize(cid)/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(document["projection"]["reason_code"], "PROJECTION_SOURCE_AFTER_TARGET")
        self.assertFalse(any(e.event_type == "V5ReconstructionSourceStarted" for e in self.pipeline.events(cid)))
        self.assertIsNotNone(self.pipeline.registered_job(cid))

    def test_cancellation_while_waiting_for_browser_prevents_source(self):
        from tmo.application.browser_execution import browser_execution_lock
        cid, target = self.submit(60)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        browser_execution_lock.acquire()
        try:
            worker.poll()
            deadline = time.monotonic()+5
            while time.monotonic() < deadline:
                if self.pipeline.state(cid) == "RESOLVING":
                    break
                time.sleep(.01)
            self.pipeline.cancel_observation(cid, operator_confirmed=True)
        finally:
            browser_execution_lock.release()
            worker.close(wait=True)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")
        self.assertFalse(any(e.event_type == "V5ReconstructionSourceStarted" for e in self.pipeline.events(cid)))

    def test_source_provenance_tampering_is_rejected(self):
        cid, target = self.submit()
        self.project(cid)
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        manifest["source"]["source_observed_at_utc"] = target.isoformat()
        with self.assertRaises(ValueError):
            SnapshotReconstruction(self.pipeline).verify_published(cid, manifest)

    def test_real_browser_worker_keeps_ui_responsive_and_measures_memory(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(time.monotonic()))
        timer.start(20)
        cid, target = self.submit(60)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        peak = None
        try:
            try:
                import psutil
                process = psutil.Process()
            except ImportError:
                process = None
            deadline = time.monotonic()+35
            while time.monotonic() < deadline:
                worker.poll()
                app.processEvents()
                if process:
                    try:
                        rss = sum(p.memory_info().rss for p in [process]+process.children(recursive=True)
                                  if p.is_running())
                        peak = max(peak or 0, rss)
                    except psutil.Error:
                        pass
                if self.pipeline.state(cid) in ("RECONSTRUCTED", "BLOCKED", "FAILED"):
                    break
                time.sleep(.02)
            self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
            self.assertGreater(len(ticks), 3)
            if peak is not None:
                self.assertLess(peak, 2 * 1024**3)
            if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                (self.root/"resource-proof.json").write_text(json.dumps(
                    {"peak_process_tree_rss_bytes":peak, "ui_timer_ticks":len(ticks),
                     "measurement":"sum of process-tree RSS; shared pages may be counted twice"}), encoding="utf-8")
        finally:
            timer.stop()
            worker.close(wait=True)

    def test_cancellation_refused_during_physical_source_capture(self):
        cid, target = self.submit(60)
        service = SnapshotReconstruction(self.pipeline)
        self.pipeline.transition(cid, "Resolving")
        service.source_event(cid, "SourceStarted", {"source_operation_id": "fixture-operation"})
        with self.assertRaisesRegex(ValueError, "in progress"):
            self.pipeline.cancel_observation(cid, operator_confirmed=True)
        self.assertTrue(self.pipeline.observation_authorized(cid))
        service.source_event(cid, "SourceStopped", {"source_operation_id": "fixture-operation"})
        self.pipeline.cancel_observation(cid, operator_confirmed=True)
        self.assertFalse(self.pipeline.observation_authorized(cid))

    def test_optional_failures_are_classified_without_dom_layout(self):
        Page.optional = True
        cid, target = self.submit(60)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        doc = json.loads((self.pipeline.materialize(cid)/"manifest.json").read_text(encoding="utf-8"))
        completed = next(e for e in self.pipeline.events(cid) if e.event_type == "V5ReconstructionSourceCompleted")
        resources = completed.payload["resources"]
        self.assertEqual(doc["projection"]["status"], "MATERIALIZED")
        self.assertTrue(any(r["failed"] and r["importance"] == "NON_BLOCKING" for r in resources))
        self.assertEqual(doc["observation"], "SCHEDULED")

    def test_corrupt_http_200_image_is_not_invented_in_pixel_projection(self):
        Page.corrupt = True
        cid, target = self.submit(60)
        self.project(cid)
        doc = json.loads((self.pipeline.materialize(cid)/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(doc["projection"]["status"], "MATERIALIZED")
        self.assertTrue((self.pipeline.materialize(cid)/"projection/source.png").is_file())
        self.assertEqual(doc["projection"]["requested_strategy"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertEqual(doc["projection"]["effective_strategy"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertEqual(doc["observation"], "SCHEDULED")

    def gui_submit_tomorrow(self, workflow, model_id=None):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        window = FilesystemWorkspace(self.pipeline)
        window.timer.stop()
        self.addCleanup(window.close)
        target = self.clock.now_utc() + timedelta(days=1)
        window.url.setText(self.url)
        window.target.setText(target.isoformat())
        # Switch both ways to catch stale selection state.
        window.workflow.setCurrentIndex(1)
        window.workflow.setCurrentIndex(0)
        window.workflow.setCurrentIndex(workflow)
        if model_id:
            window.temporal_model.setCurrentIndex(window.temporal_model.findData(model_id))
            window.rule_reference.setText("fixture:gui-rule")
            window.rule_effective.setText(target.isoformat())
            window.rule_recorded.setText(self.clock.now_utc().isoformat())
        summary = window.workflow_summary.text()
        button = next(b for b in window.findChildren(QPushButton) if b.text() == "PROGRAMAR CAPTURA")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes) as confirm:
            button.click()
        self.assertIn(summary, confirm.call_args.args[2])
        if workflow == 0:
            self.assertIn(window.model_description.text(), confirm.call_args.args[2])
        requests = [e for e in self.pipeline.events() if e.event_type == "V5CaptureRequested"]
        self.assertEqual(len(requests), 1)
        return requests[0], target, window

    def test_gui_tomorrow_projection_materializes_and_schedules(self):
        request, target, window = self.gui_submit_tomorrow(0)
        payload, cid = request.payload, request.aggregate_id
        self.assertTrue(payload["request_reconstruction"])
        self.assertTrue(payload["source_observation_authorized"])
        self.assertEqual(payload["temporal_interpretation"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertTrue(payload["observation_authorized"])
        self.assertEqual(payload["projection_strategy"], "CARRY_FORWARD_LAST_OBSERVATION")
        self.assertEqual(self.pipeline.registered_job(cid).payload["target_utc"], target.isoformat())
        self.project(cid)
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["projection"]["status"], "MATERIALIZED",
                         [(e.event_type, e.payload.get("reason")) for e in self.pipeline.events(cid)])
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertEqual(manifest["reconciliation"], "WAITING_FOR_OBSERVATION")
        png = (folder/"projection/projection.png").read_bytes()
        self.assertEqual(inspect_png(png), (1280, 800))
        self.assertEqual(hashlib.sha256(png).hexdigest(), manifest["projection"]["sha256"])
        window.select_file(window.model.index(str(folder)))
        self.assertFalse(window.image.pixmap().isNull())
        if os.environ.get("TMO_PROJECTION_EVIDENCE"):
            window.show()
            from PySide6.QtWidgets import QApplication
            QApplication.instance().processEvents()
            window.grab().save(str(self.root/"workspace.png"), "PNG")
            (self.root/"intent-proof.json").write_text(json.dumps({
                "capture_id": cid, "request": payload, "job_id": self.pipeline.registered_job(cid).payload["job_id"],
                "projection_status": manifest["projection"]["status"], "observation": manifest["observation"],
                "target": target.isoformat(), "png": str(folder/"projection/projection.png"),
                "sha256": hashlib.sha256(png).hexdigest()
            }, indent=2, default=dict), encoding="utf-8")

    def test_gui_selected_model_displays_verified_projection_provenance(self):
        from tmo.application.temporal_models import TRANSFORMATION
        request, target, window = self.gui_submit_tomorrow(0, TRANSFORMATION)
        cid = request.aggregate_id
        self.assertEqual(request.payload["temporal_model"]["model_id"], TRANSFORMATION)
        self.assertIn("Refleja horizontalmente", window.model_description.text())
        job_id = self.pipeline.registered_job(cid).payload["job_id"]
        self.project(cid)
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        window.select_file(window.model.index(str(folder)))
        self.assertFalse(window.image.pixmap().isNull())
        metadata = window.artifact_metadata.text()
        for value in (TRANSFORMATION, "EXECUTED", "TRANSFORMED", "SHA-256 verificado",
                      manifest["projection"]["sha256"], target.isoformat(),
                      manifest["artifacts"]["projection/projection.png"]["reconstructed_at_utc"]):
            self.assertIn(value, metadata)
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertEqual(self.pipeline.registered_job(cid).payload["job_id"], job_id)
        self.assertEqual(self.pipeline.matching_submission(self.url, target, True,
            "CARRY_FORWARD_LAST_OBSERVATION", window.capture_mode.currentText(),
            window.extended_height.value(), request.payload["temporal_model"]), cid)
        if os.environ.get("TMO_GUI_GATE_EVIDENCE"):
            from PySide6.QtWidgets import QApplication
            destination = Path(os.environ["TMO_GUI_GATE_EVIDENCE"])
            destination.mkdir(parents=True, exist_ok=True)
            window.show()
            QApplication.instance().processEvents()
            self.assertTrue(window.grab().save(str(destination / "workspace.png"), "PNG"))

    def test_gui_observation_only_preserves_choice(self):
        request, target, window = self.gui_submit_tomorrow(1)
        payload, cid = request.payload, request.aggregate_id
        self.assertFalse(payload["request_reconstruction"])
        self.assertEqual(payload["temporal_interpretation"], "OBSERVE_AT_TARGET")
        self.assertTrue(payload["observation_authorized"])
        self.assertFalse(payload.get("source_observation_authorized", False))
        self.assertIsNone(payload.get("projection_strategy"))
        self.assertIsNotNone(self.pipeline.registered_job(cid))
        self.project(cid)
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["projection"]["status"], "NOT_REQUESTED")
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertFalse((folder/"projection/projection.png").exists())
        self.assertFalse(window.capture_mode.isEnabled())
        if os.environ.get("TMO_PROJECTION_EVIDENCE"):
            (self.root/"observation-only-proof.json").write_text(json.dumps({
                "capture_id": cid, "request": payload,
                "job_id": self.pipeline.registered_job(cid).payload["job_id"],
                "projection_status": manifest["projection"]["status"],
                "observation": manifest["observation"], "reconciliation": manifest["reconciliation"],
                "events": [e.event_type for e in self.pipeline.events(cid)]
            }, indent=2, default=dict), encoding="utf-8")

    def test_explicit_carry_forward_does_not_use_target_snapshot(self):
        cid, target = self.submit(60)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        try:
            with patch("tmo.infrastructure.v5_snapshots.SnapshotRegistry.resolve",
                       side_effect=AssertionError("Carry-forward used target snapshot")) as resolver:
                worker.run(cid)
            resolver.assert_not_called()
        finally:
            worker.close(wait=True)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))

    def test_model_export_preserves_scheduled_observation_and_reconciles(self):
        from tmo.application.capture_timeline import CaptureTimeline
        from tmo.application.projection_export import export_projection
        from tmo.application.temporal_models import TRANSFORMATION
        target = self.clock.now_utc()+timedelta(seconds=120)
        spec = {"model_id": TRANSFORMATION, "version": "1",
                "effective_at_utc": (target-timedelta(seconds=60)).isoformat(),
                "rule_recorded_at_utc": self.clock.now_utc().isoformat(),
                "rule_reference": "fixture:horizontal-reflection"}
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION",
            temporal_model=spec)
        job = self.pipeline.registered_job(cid)
        self.assertIsNotNone(job)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        timeline = CaptureTimeline(self.pipeline.store, self.pipeline.folder)
        view = timeline.view(cid)
        self.assertEqual(view["observation"], "SCHEDULED")
        version = view["versions"][0]
        details = timeline.version_details(cid, version)
        self.assertEqual(details["composition"]["temporal_model"]["execution"], "EXECUTED")
        before = len(self.pipeline.store.list_events())
        destination = self.root/"exported.png"
        export_projection(timeline, cid, version, destination)
        _, content, _ = timeline.read_version(cid, version)
        self.assertEqual(destination.read_bytes(), content)
        reopened = self.reopen()
        self.assertEqual(reopened.registered_job(cid).event_id, job.event_id)
        self.assertEqual(reopened.registered_job(cid).payload["target_utc"], target.isoformat())
        self.assertEqual(timeline.view(cid)["observation"], "SCHEDULED")
        self.assertEqual(len(self.pipeline.store.list_events()), before)
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        result = json.loads((self.pipeline.materialize(cid)/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual(result["pixel_region_comparison"]["status"], "COMPARED")
        self.assertTrue(any(r["change"] == "CHANGED" for r in result["pixel_region_comparison"]["regions"]))

    def test_causal_scene_browser_projection_replays_and_observes(self):
        from tmo.application.capture_timeline import CaptureTimeline
        from tmo.application.scene_evolution import SCENE_MODEL
        target = self.clock.now_utc()+timedelta(seconds=120)
        spec = {"model_id": SCENE_MODEL, "version": "1", "scene_id": "fixture-scene",
                "elements": [{"id": "top", "source_index": 0}, {"id": "bottom", "source_index": 1}],
                "rules": [{"id": "hide-top", "element_id": "top", "operation": "SET_VISIBILITY",
                           "valid_from_utc": target.isoformat(), "valid_until_utc": None,
                           "depends_on": [], "trigger": None, "parameters": {"visible": False}}],
                "allow_partial": True}
        from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        window = FilesystemWorkspace(self.pipeline)
        window.timer.stop()
        self.addCleanup(window.close)
        window.url.setText(self.url)
        window.target.setText(target.isoformat())
        window.temporal_model.setCurrentIndex(window.temporal_model.findData(SCENE_MODEL))
        window.scene_spec.setPlainText(json.dumps(spec))
        button = next(b for b in window.findChildren(QPushButton) if b.text() == "PROGRAMAR CAPTURA")
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            button.click()
        cid = next(e.aggregate_id for e in self.pipeline.events() if e.event_type == "V5CaptureRequested")
        job = self.pipeline.registered_job(cid)
        self.assertIsNotNone(job)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        folder = self.pipeline.materialize(cid)
        window.select_file(window.model.index(str(folder)))
        self.assertFalse(window.image.pixmap().isNull())
        self.assertIn("PROJECTED_PARTIAL", window.artifact_metadata.text())
        if os.environ.get("TMO_SCENE_UI_EVIDENCE"):
            destination = Path(os.environ["TMO_SCENE_UI_EVIDENCE"])
            destination.mkdir(parents=True, exist_ok=True)
            from PySide6.QtGui import QFont, QFontDatabase
            font_id = QFontDatabase.addApplicationFont("C:/Windows/Fonts/arial.ttf")
            if font_id >= 0:
                app.setFont(QFont(QFontDatabase.applicationFontFamilies(font_id)[0], 10))
            window.resize(1200, 900)
            window.show()
            app.processEvents()
            window.image_scroll.verticalScrollBar().setValue(window.image_scroll.verticalScrollBar().maximum())
            app.processEvents()
            self.assertTrue(window.grab().save(str(destination / "workspace.png"), "PNG"))
        manifest = json.loads((folder/"composition_manifest.json").read_text(encoding="utf-8"))
        diagnostic = manifest["semantic_evolution_diagnostic"]
        self.assertEqual(diagnostic["evolution_status"], "PARTIAL_EVOLUTION")
        self.assertIn("PARTIAL_EVOLUTION", window.artifact_metadata.text())
        # The viewer uses the verified event binding, not an untrusted disk manifest.
        composition_path = folder / "composition_manifest.json"
        original_composition = composition_path.read_bytes()
        try:
            forged = dict(manifest)
            forged["semantic_evolution_diagnostic"] = {"evaluated": True, "evolution_status": "FORGED"}
            composition_path.write_text(json.dumps(forged), encoding="utf-8")
            window.select_file(window.model.index(str(folder)))
            self.assertIn("PARTIAL_EVOLUTION", window.artifact_metadata.text())
            self.assertNotIn("FORGED", window.artifact_metadata.text())
        finally:
            composition_path.write_bytes(original_composition)
        scene = manifest["temporal_model"]["scene"]
        self.assertEqual(scene["status"], "PROJECTED_PARTIAL")
        self.assertEqual(manifest["temporal_model"]["authority"], self.pipeline.scene_authority(cid))
        self.assertEqual(scene["decisions"][0]["decision"], "EXECUTED")
        timeline = CaptureTimeline(self.pipeline.store, self.pipeline.folder)
        version = timeline.view(cid)["versions"][0]
        original = timeline.read_version(cid, version)[1]
        self.assertEqual(self.reopen().registered_job(cid).event_id, job.event_id)
        self.assertEqual(timeline.view(cid)["observation"], "SCHEDULED")
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        result = json.loads((folder/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual(result["pixel_region_comparison"]["status"], "COMPARED")
        self.assertEqual(timeline.read_version(cid, version)[1], original)
        if os.environ.get("TMO_SCENE_UI_EVIDENCE"):
            import shutil
            destination = Path(os.environ["TMO_SCENE_UI_EVIDENCE"])
            for source in self.root.rglob("*"):
                if source.is_file() and source.suffix.lower() in (".png", ".json"):
                    relative = source.relative_to(self.root)
                    target_path = destination / "store" / relative
                    target_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(source, target_path)
            (destination / "events.json").write_text(json.dumps([
                {"event_id": str(e.event_id), "type": e.event_type, "payload": dict(e.payload),
                 "causation_id": str(e.causation_id) if e.causation_id else None}
                for e in self.pipeline.events(cid)], indent=2, default=str), encoding="utf-8")

    def test_causal_missing_rule_persists_blocked_diagnostic_without_cancelling_job(self):
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        target = self.clock.now_utc() + timedelta(seconds=120)
        spec = {"model_id": "CAUSAL_SCENE_MODEL", "version": "1", "scene_id": "missing-rule",
                "elements": [{"id": "top", "source_index": 0}, {"id": "bottom", "source_index": 1}],
                "rules": [], "rule_refs": ["missing"], "allow_partial": False}
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION",
            temporal_model=spec)
        job = self.pipeline.registered_job(cid)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        diagnostic = manifest["reconstruction_details"]["semantic_evolution_diagnostic"]
        self.assertEqual(diagnostic["evolution_status"], "BLOCKED")
        self.assertFalse(diagnostic["evaluated"])
        self.assertFalse((folder / "projection/projection.png").exists())
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertEqual(self.reopen().registered_job(cid).event_id, job.event_id)
        window = FilesystemWorkspace(self.pipeline)
        window.timer.stop()
        self.addCleanup(window.close)
        window.select_file(window.model.index(str(folder)))
        self.assertIn("BLOCKED", window.provenance.text())

    def test_explicit_observation_cancellation_is_separate(self):
        cid, target = self.submit(120)
        job = self.pipeline.registered_job(cid)
        self.assertIsNotNone(job)
        with self.assertRaises(ValueError):
            self.pipeline.cancel_observation(cid)
        self.assertEqual(self.pipeline.registered_job(cid).event_id, job.event_id)
        self.pipeline.cancel_observation(cid, operator_confirmed=True)
        self.assertIsNone(self.pipeline.registered_job(cid))
        self.assertEqual(self.pipeline.events(cid)[0].payload["target_utc"], target.isoformat())

    def test_declared_swap_browser_projection_and_observation(self):
        from tmo.application.temporal_models import SWAP
        from tmo.application.capture_timeline import CaptureTimeline
        target = self.clock.now_utc()+timedelta(seconds=120)
        spec = {"model_id": SWAP, "version": "1", "rule_reference": "fixture:swap",
                "rule_recorded_at_utc": self.clock.now_utc().isoformat(),
                "effective_at_utc": (target-timedelta(seconds=60)).isoformat()}
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION",
            temporal_model=spec)
        job = self.pipeline.registered_job(cid)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        timeline = CaptureTimeline(self.pipeline.store, self.pipeline.folder)
        view = timeline.view(cid)
        self.assertEqual(view["observation"], "SCHEDULED")
        version = view["versions"][0]
        details = timeline.version_details(cid, version)["composition"]
        self.assertTrue(all(op["operation"] == "PLACE_REGION" for op in details["temporal_model"]["operations"]))
        _, projection, _ = timeline.read_version(cid, version)
        self.assertEqual(self.reopen().registered_job(cid).event_id, job.event_id)
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        self.assertEqual(timeline.view(cid)["reconciliation"], "RECONCILED")
        self.assertEqual(timeline.read_version(cid, version)[1], projection)

    def test_verified_browser_media_recovers_after_commit_interruption(self):
        cid, target = self.submit(60)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        folder = self.pipeline.materialize(cid)
        original = (folder/"projection/projection.png").read_bytes()
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline)
        commit = service.commit_observation
        attempts = []
        def interrupted(*args):
            attempts.append(1)
            if len(attempts) == 1:
                raise OSError("fixture interruption after media persistence")
            return commit(*args)
        with patch.object(service, "commit_observation", side_effect=interrupted):
            service.dispatch(cid)
        self.assertEqual(len(attempts), 2)
        restored = self.reopen()
        recovered = ObservationService(restored)
        recovered.dispatch(cid, recover=True)
        history = restored.events(cid)
        self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in history), 1)
        self.assertEqual(sum(e.event_type == "V5ObservationCompleted" for e in history), 1)
        self.assertEqual((folder/"projection/projection.png").read_bytes(), original)
        manifest = json.loads((folder/"observation.json").read_text(encoding="utf-8"))
        self.assertEqual(hashlib.sha256((folder/"observation/observed.png").read_bytes()).hexdigest(),
                         manifest["sha256"])

    def test_worker_automatically_reconciles_factual_capture(self):
        from tmo.application.v5_observation import ObservationWorker
        cid, target = self.submit(60)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        folder = self.pipeline.materialize(cid)
        projection = (folder/"projection/projection.png").read_bytes()
        Page.version = 2
        self.advance_to_target(target)
        self.pipeline.poll_schedule()
        worker = ObservationWorker(self.pipeline)
        worker.start_recovery()
        try:
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                worker.poll()
                events = self.pipeline.events(cid)
                if any(e.event_type == "V5Reconciled" for e in events):
                    break
                time.sleep(.05)
            kinds = [e.event_type for e in events]
            self.assertIn("V5Reconciled", kinds, worker.errors)
        finally:
            worker.close(wait=True)
        self.assertEqual(kinds.count("V5Reconciled"), 1)
        self.assertLess(kinds.index("V5ObservationCompleted"), kinds.index("V5ReconciliationStarted"))
        self.assertLess(kinds.index("V5ReconciliationStarted"), kinds.index("V5Reconciled"))
        observed = (folder/"observation/observed.png").read_bytes()
        reconciled = (folder/"reconciliation/reconciled.png").read_bytes()
        manifest = json.loads((folder/"reconciliation/reconciled.json").read_text(encoding="utf-8"))
        self.assertEqual((folder/"projection/projection.png").read_bytes(), projection)
        self.assertEqual(reconciled, observed)
        self.assertEqual(manifest["output_policy"], "OBSERVED_IMAGE_VERBATIM")
        self.assertEqual(manifest["reconstruction_sha256"], hashlib.sha256(projection).hexdigest())
        self.assertEqual(manifest["observation_sha256"], hashlib.sha256(observed).hexdigest())
        self.assertEqual(manifest["target_utc"], target.isoformat())
        self.assertTrue(manifest["pixel_details"])
        self.assertTrue((folder/manifest["difference_artifact"]["path"]).is_file())
        self.assertEqual(hashlib.sha256((folder/manifest["difference_artifact"]["path"]).read_bytes()).hexdigest(),
                         manifest["difference_artifact"]["sha256"])

    def test_gui_timer_runs_during_local_observation_and_reconciliation(self):
        from PySide6.QtCore import QTimer
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        from tmo.application.v5_observation import ObservationWorker
        app = QApplication.instance() or QApplication([])
        cid, target = self.submit(60)
        self.project(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED", self.projection_diagnostics(cid))
        worker = ObservationWorker(self.pipeline)
        worker.start_recovery()
        window = FilesystemWorkspace(self.pipeline, observer=worker)
        window.show()
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(time.monotonic()))
        timer.start(20)
        try:
            app.processEvents()
            self.assertEqual(self.pipeline.registered_job(cid).payload["target_utc"], target.isoformat())
            self.advance_to_target(target)
            self.pipeline.poll_schedule()
            deadline = time.monotonic()+30
            while time.monotonic() < deadline:
                worker.poll()
                app.processEvents()
                kinds = {e.event_type for e in self.pipeline.events(cid)}
                if "V5Reconciled" in kinds:
                    break
                time.sleep(.02)
            self.assertIn("V5Reconciled", kinds, worker.errors)
            self.assertGreater(len(ticks), 3)
            if os.environ.get("TMO_PROJECTION_EVIDENCE"):
                (self.root/"gui-responsiveness.json").write_text(json.dumps({
                    "timer_ticks":len(ticks), "max_tick_gap_ms":max(
                        ((b-a)*1000 for a,b in zip(ticks,ticks[1:])),default=0),
                    "scope":"offscreen Qt, local browser observation and reconciliation"
                }), encoding="utf-8")
        finally:
            timer.stop()
            window.timer.stop()
            window.observer = None
            worker.close(wait=True)
            window.hide()
            window.deleteLater()
