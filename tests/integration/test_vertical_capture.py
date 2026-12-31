"""Real Chromium vertical captures on a controlled local document."""
import hashlib
import json
import os
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import unittest
from unittest.mock import patch

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.v5_snapshots import inspect_png
from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture, ScopedBrowserGuard
from .test_playwright_capture import _TestOnlyLocalGuard, _TestOnlyLocalProxy
from .test_runtime_execution import AdvancingTestClock


class VerticalPage(BaseHTTPRequestHandler):
    short = False
    wide = False
    broken = False
    virtual = False

    def do_GET(self):
        if self.path == "/lazy.svg" and self.broken:
            self.send_error(404)
            return
        if self.path == "/lazy.svg":
            body = b'<svg xmlns="http://www.w3.org/2000/svg" width="120" height="100"><rect width="120" height="100" fill="#ff0000"/></svg>'
            content_type = "image/svg+xml"
        else:
            height = 200 if self.short else 3500
            body = ("""<!doctype html><html><head><style>
              body {margin:0;background:#ffffff} main {position:relative;height:%dpx;background:#e0e0e0}
              #lazy {position:absolute;top:2000px;left:0;width:120px;height:100px;background:#888}
              h1 {margin:0}
              </style></head><body><main><h1>Vertical capture fixture</h1>%s</main>
              <script>const el=document.querySelector('#lazy'); if(el) {
                new IntersectionObserver(entries => {if(entries[0].isIntersecting && !el.src)
                  el.src='/lazy.svg';}).observe(el);
              }</script></body></html>""" % (height, "" if self.short else '<img id="lazy">')).encode()
            if self.virtual:
                body = body.replace(b"</body>", b"<script>addEventListener('scroll',()=>{if(scrollY>1000) document.querySelector('h1').style.visibility='hidden'})</script></body>")
            if self.wide:
                body = body.replace(b"height:3500px", b"height:900px;width:1800px").replace(
                    b"top:2000px;left:0", b"top:100px;left:1550px")
            content_type = "text/html"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class VerticalCaptureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(os.environ.get("TMO_VERTICAL_EVIDENCE", self.tmp.name))
        self.root.mkdir(parents=True, exist_ok=True)
        self.assertFalse((self.root/"tmo.sqlite3").exists())
        self.clock = AdvancingTestClock()
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        VerticalPage.short = False
        VerticalPage.wide = False
        VerticalPage.broken = False
        VerticalPage.virtual = False
        server = ThreadingHTTPServer(("127.0.0.1", 0), VerticalPage)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        port = server.server_port
        guard = _TestOnlyLocalGuard(port)
        proxy = patch.object(ScopedPlaywrightCapture, "_proxy", lambda _: _TestOnlyLocalProxy(port))
        validate = patch.object(ScopedBrowserGuard, "validate_url", staticmethod(guard.validate_url))
        proxy.start()
        validate.start()
        self.addCleanup(proxy.stop)
        self.addCleanup(validate.stop)
        self.url = f"http://127.0.0.1:{port}/"

    def capture(self, mode, height=2400):
        import asyncio
        from tmo.application.v5_observation import ObservationService
        from tmo.domain.temporal import CaptureWindow
        from uuid import uuid4
        target = self.clock.now_utc()+timedelta(minutes=5)
        cid = self.pipeline.submit(self.url, target, authorize_observation=True,
            projection_strategy="CARRY_FORWARD_LAST_OBSERVATION", capture_mode=mode, extended_height=height)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        try:
            worker.run(cid)
        finally:
            worker.close(wait=True)
        # Pixel composition accepts the actual rendered browser frame without a DOM adapter.
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED",
            [(e.event_type,e.payload.get("reason")) for e in self.pipeline.events(cid)])
        folder = self.pipeline.materialize(cid)
        manifest = json.loads((folder/"manifest.json").read_text(encoding="utf-8"))
        projection = (folder/"projection/projection.png").read_bytes()
        self.assertEqual(inspect_png(projection), inspect_png((folder/"projection/source.png").read_bytes()))
        self.assertEqual(hashlib.sha256(projection).hexdigest(), manifest["projection"]["sha256"])
        self.assertEqual(manifest["observation"], "SCHEDULED")
        self.assertIsNotNone(self.pipeline.registered_job(cid))
        # Validate physical vertical rendering independently of composition.
        service = ObservationService(self.pipeline)
        browser = service.browser(cid, service.request(cid).payload)
        browser.capture_mode, browser.extended_height = mode, height
        async def started(_):
            pass
        now = self.clock.now_utc()
        artifact = asyncio.run(browser.capture(cid, str(uuid4()), self.url,
            CaptureWindow(now, now+timedelta(minutes=1)), started))
        png = Path(artifact.media_path)
        data = png.read_bytes()
        entry = {"sha256": artifact.sha256, "source": {"rendering": browser.last_render_metadata,
                 "viewport": [artifact.viewport_width, artifact.viewport_height]}}
        self.assertEqual(hashlib.sha256(data).hexdigest(), entry["sha256"])
        return png, inspect_png(data), entry, folder

    def test_modes_lazy_integrity_and_ui(self):
        from PySide6.QtGui import QImage, QFontDatabase, QFont
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        app = QApplication.instance() or QApplication([])
        evidence = []
        for mode, expected in (("VIEWPORT",(1280,800)), ("EXTENDED_VIEWPORT",(1280,2400)),
                               ("FULL_PAGE",(1280,3500))):
            png, dims, entry, folder = self.capture(mode)
            self.assertEqual(dims, expected)
            rendering = entry["source"]["rendering"]
            self.assertEqual(rendering["capture_mode"], mode)
            self.assertEqual(rendering["document_scroll_height"],3500)
            self.assertEqual(entry["source"]["viewport"],[1280,800])
            if mode != "VIEWPORT":
                image = QImage(str(png))
                self.assertEqual(image.pixelColor(20,2050).name(),"#ff0000")
                self.assertGreater(rendering["lazy_scroll_steps"],0)
            window = FilesystemWorkspace(self.pipeline)
            try:
                window.timer.stop()
                window.show()
                app.processEvents()
                window.select_file(window.model.index(str(folder)))
                self.assertIsNotNone(window.image.pixmap())
                self.assertFalse(window.image.pixmap().isNull())
                self.assertIn("MATERIALIZED", window.status.text())
                if os.environ.get("TMO_VERTICAL_EVIDENCE"):
                    window.grab().save(str(self.root/(mode+"-ui.png")),"PNG")
            finally:
                window.close()
            evidence.append({"mode":mode,"path":str(png),"dimensions":dims,"sha256":entry["sha256"],
                             "rendering":rendering,"projection_ui_verified":True})
        if os.environ.get("TMO_VERTICAL_EVIDENCE"):
            (self.root/"proof.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")

    def test_short_document_does_not_extend(self):
        VerticalPage.short = True
        for mode in ("EXTENDED_VIEWPORT","FULL_PAGE"):
            _, dims, entry, _ = self.capture(mode)
            self.assertEqual(dims,(1280,800))
            self.assertEqual(entry["source"]["rendering"]["document_scroll_height"],800)

    def test_full_page_loads_horizontal_editorial_content(self):
        from PySide6.QtGui import QImage
        VerticalPage.wide = True
        png, dims, _, _ = self.capture("FULL_PAGE")
        self.assertEqual(dims, (1800, 900))
        self.assertEqual(QImage(str(png)).pixelColor(1570, 150).name(), "#ff0000")

    def test_broken_horizontal_resource_preserves_browser_pixels_and_diagnostics(self):
        VerticalPage.wide = VerticalPage.broken = True
        cid = self.pipeline.submit(self.url, self.clock.now_utc()+timedelta(minutes=5),
            authorize_observation=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION", capture_mode="FULL_PAGE")
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        try:
            worker.run(cid)
        finally:
            worker.close(wait=True)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED")
        completed = next(e for e in self.pipeline.events(cid) if e.event_type == "V5ReconstructionSourceCompleted")
        self.assertTrue(any(r["failed"] and "/lazy.svg" in r["url"] for r in completed.payload["resources"]))
        folder = self.pipeline.materialize(cid)
        self.assertEqual(inspect_png((folder/"projection/projection.png").read_bytes()), (1800, 900))
        from tmo.application.pixel_decomposition import decode, pixel_digest
        self.assertEqual(pixel_digest(decode((folder/"projection/source.png").read_bytes())),
                         pixel_digest(decode((folder/"projection/projection.png").read_bytes())))
        self.assertIsNotNone(self.pipeline.registered_job(cid))


    def test_virtualized_editorial_content_is_not_silently_omitted(self):
        VerticalPage.virtual = True
        cid = self.pipeline.submit(self.url, self.clock.now_utc()+timedelta(minutes=5),
            authorize_observation=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION", capture_mode="FULL_PAGE")
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        try:
            worker.run(cid)
        finally:
            worker.close(wait=True)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")
        event = next(e for e in self.pipeline.events(cid) if e.event_type == "V5ReconstructionBlocked")
        self.assertIn("removed previously visible", event.payload["reason"])
        self.assertFalse((self.pipeline.materialize(cid)/"projection/projection.png").exists())
