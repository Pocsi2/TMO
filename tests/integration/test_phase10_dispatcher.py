"""Phase 10 production dispatcher acceptance on an isolated loopback fixture."""
import socket
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from integration.test_playwright_capture import _TestOnlyLocalGuard, _TestOnlyLocalProxy
from tmo.application.capture import CaptureFailed
from tmo.infrastructure.access_resilience import AccessFailure
from tmo.application.projection_service import ProjectionService
from tmo.application.reconciliation import ReconciliationService
from tmo.domain.temporal import CaptureRequest
from tmo.gui.dispatcher import DesktopDispatcher
from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict
from tmo.domain.clocks import SystemPhysicalClock
from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/reset":
            self.connection.shutdown(socket.SHUT_RDWR)
            self.connection.close()
            return
        if self.path == "/slow":
            import time
            time.sleep(3)
        status = 403 if self.path == "/denied" else 200
        body = b"<!doctype html><h1>Local acceptance fixture</h1>"
        self.send_response(status)
        self.send_header("Content-Type", "text/html")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *args):
        pass


class DispatcherAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop)
        port = self.server.server_port

        # The exception is confined to this test and allows only its allocated port.
        class LocalCapture(ScopedPlaywrightCapture):
            def __init__(self, media_store, authorize, **kwargs):
                super().__init__(media_store, authorize, timeout_ms=1500, **kwargs)

            def _proxy(self):
                return _TestOnlyLocalProxy(port)

            def _request_guard(self):
                return _TestOnlyLocalGuard(port)

        self.capture_patch = patch("tmo.infrastructure.observation_providers.browser.ScopedPlaywrightCapture", LocalCapture)
        self.capture_patch.start()
        self.addCleanup(self.capture_patch.stop)
        self.store = SQLiteEventStore(self.root / "events.sqlite3")

    def stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def request(self, path):
        target = datetime.now(timezone.utc)
        req = CaptureRequest.create(f"http://127.0.0.1:{self.server.server_port}{path}",
                                    target - timedelta(days=1), target)
        projection = ProjectionService(self.store).commit_request(req).projection
        return str(req.request_id), projection

    def test_capture_reconcile_reopen_and_reject_duplicate(self):
        cid, projection = self.request("/ok")
        dispatcher = DesktopDispatcher(self.store, self.root)
        try:
            result = dispatcher.capture(cid, projection)
            self.assertIn(result.outcome, {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"})
            reopened = SQLiteEventStore(self.root / "events.sqlite3")
            self.assertEqual(reopened.get_projection_for_request(cid).logical_digest, projection.logical_digest)
            artifacts = ProviderArtifactStore(self.root / "artifacts")
            again = ReconciliationService(reopened, artifact_store=artifacts).reconcile(cid)
            self.assertEqual(again.reconciliation_id, result.reconciliation_id)
            fence = CaptureFence(reopened, SystemPhysicalClock())
            self.assertEqual(fence.inspect(cid)["state"], "COMPLETED")
            from tmo.domain.temporal import CaptureWindow
            with self.assertRaises(FenceConflict):
                fence.claim(cid, "browser", CaptureWindow(projection.window_start_utc, projection.window_end_utc))
            events = [e.envelope for e in reopened.list_events() if e.envelope.aggregate_id == cid]
            self.assertEqual(sum(e.event_type == "FactualCaptureFenceClaimed" for e in events), 1)
            self.assertEqual(sum(e.event_type == "CaptureCompleted" for e in events), 1)
            self.assertEqual(sum(e.event_type == "ProviderEvidenceStaged" for e in events), 1)
        finally:
            dispatcher.close()

    def test_denial_persists_failure_without_success(self):
        cid, projection = self.request("/denied")
        dispatcher = DesktopDispatcher(self.store, self.root)
        try:
            with self.assertRaises((CaptureFailed, AccessFailure)):
                dispatcher.capture(cid, projection)
            reopened = SQLiteEventStore(self.root / "events.sqlite3")
            self.assertEqual(reopened.get_projection_for_request(cid).target_utc, projection.target_utc)
            events = [e.envelope for e in reopened.list_events() if e.envelope.aggregate_id == cid]
            self.assertFalse(any(e.event_type in {"CaptureCompleted", "ProviderEvidenceStaged"} for e in events))
            self.assertTrue(any(e.event_type == "FactualCaptureFenceFinished" for e in events))
            result = ReconciliationService(reopened, artifact_store=ProviderArtifactStore(self.root / "artifacts")).reconcile(cid)
            self.assertNotIn(result.outcome, {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"})
        finally:
            dispatcher.close()

    def test_timeout_and_reset_do_not_reconcile_or_repeat(self):
        for path in ("/slow", "/reset"):
            with self.subTest(path=path):
                cid, projection = self.request(path)
                dispatcher = DesktopDispatcher(self.store, self.root)
                try:
                    with self.assertRaises((CaptureFailed, AccessFailure)):
                        dispatcher.capture(cid, projection)
                    reopened = SQLiteEventStore(self.root / "events.sqlite3")
                    fence = CaptureFence(reopened, SystemPhysicalClock())
                    self.assertIn(fence.inspect(cid)["state"], {"FAILED", "UNCERTAIN"})
                    from tmo.domain.temporal import CaptureWindow
                    with self.assertRaises(FenceConflict):
                        fence.claim(cid, "browser", CaptureWindow(projection.window_start_utc, projection.window_end_utc))
                    result = ReconciliationService(reopened, artifact_store=ProviderArtifactStore(self.root / "artifacts")).reconcile(cid)
                    self.assertNotIn(result.outcome, {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"})
                    events = [e.envelope for e in reopened.list_events() if e.envelope.aggregate_id == cid]
                    self.assertFalse(any(e.event_type == "CaptureCompleted" for e in events))
                    self.assertTrue(any(e.event_type.startswith("Forensic") for e in events))
                finally:
                    dispatcher.close()

    def test_corrupt_capture_file_cannot_reconcile(self):
        cid, projection = self.request("/ok")
        dispatcher = DesktopDispatcher(self.store, self.root)
        try:
            dispatcher.capture(cid, projection)
            reopened = SQLiteEventStore(self.root / "events.sqlite3")
            events = [e.envelope for e in reopened.list_events() if e.envelope.aggregate_id == cid]
            staged = next(e for e in events if e.event_type == "ProviderEvidenceStaged")
            artifacts = ProviderArtifactStore(self.root / "artifacts")
            manifest = staged.payload["evidence"]["media_manifest"]
            completed = next(e for e in events if e.event_type == "CaptureCompleted")
            observation = reopened.get_observation(cid, completed.payload["attempt_id"])
            Path(observation.media_path).write_bytes(b"corrupt")
            result = ReconciliationService(reopened, artifact_store=artifacts).reconcile(cid)
            self.assertEqual(result.outcome, "INTEGRITY_FAILURE")
        finally:
            dispatcher.close()

    def test_corrupt_staged_provider_copy_cannot_reconcile(self):
        cid, projection = self.request("/ok")
        dispatcher = DesktopDispatcher(self.store, self.root)
        try:
            dispatcher.capture(cid, projection)
            reopened = SQLiteEventStore(self.root / "events.sqlite3")
            events = [e.envelope for e in reopened.list_events() if e.envelope.aggregate_id == cid]
            staged = next(e for e in events if e.event_type == "ProviderEvidenceStaged")
            manifest = staged.payload["evidence"]["media_manifest"]
            artifacts = ProviderArtifactStore(self.root / "artifacts")
            artifacts._path(manifest["artifact_reference"]).write_bytes(b"corrupt")
            result = ReconciliationService(reopened, artifact_store=artifacts).reconcile(cid)
            self.assertEqual(result.outcome, "INTEGRITY_FAILURE")
        finally:
            dispatcher.close()
