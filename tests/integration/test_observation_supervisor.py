"""Isolated subprocess checks for the durable observation supervisor.

The child-only fixture adapter permits exactly the loopback test server.
No production workspace, startup task or external website is accessed.
"""
from datetime import datetime, timedelta, timezone
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import threading
import time
import unittest

from tmo.application.observation_supervisor import (
    _owner, ensure_supervisor, request_supervisor_stop,
)
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class _Page(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"<!doctype html><html><body><h1>Isolated observation</h1></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class ObservationSupervisorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self._stop)

    def _stop(self):
        # On Windows lock release precedes process exit and log handle closure.
        handles = []
        kernel = None
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
            kernel.OpenProcess.restype = wintypes.HANDLE
            kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
            kernel.WaitForSingleObject.restype = wintypes.DWORD
            kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
            for kind in ("supervisor", "worker"):
                owner = _owner(self.root, kind)
                if owner:
                    handle = kernel.OpenProcess(0x00100000, False, owner["pid"])
                    if handle:
                        handles.append(handle)
        try:
            request_supervisor_stop(self.root)
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                if not _owner(self.root, "supervisor") and not _owner(self.root, "worker"):
                    break
                time.sleep(.1)
            else:
                self.fail("Test supervisor or worker did not release its lock")
            for handle in handles:
                self.assertEqual(kernel.WaitForSingleObject(handle, 20000), 0,
                                 "test process did not exit")
        finally:
            for handle in handles:
                kernel.CloseHandle(handle)

    def test_start_reuse_and_restart_owned_worker(self):
        first = ensure_supervisor(self.root)
        again = ensure_supervisor(self.root)
        self.assertEqual(first["supervisor"]["instance_id"], again["supervisor"]["instance_id"])
        self.assertEqual(first["worker"]["instance_id"], again["worker"]["instance_id"])
        pid = first["worker"]["pid"]
        self.assertNotEqual(pid, os.getpid())
        # Only terminate the worker whose OS lock belongs to this test workspace.
        self.assertEqual(_owner(self.root, "worker")["instance_id"], first["worker"]["instance_id"])
        os.kill(pid, 15)
        deadline = time.monotonic() + 30
        replacement = None
        while time.monotonic() < deadline:
            worker = _owner(self.root, "worker")
            if worker and worker["instance_id"] != first["worker"]["instance_id"]:
                replacement = worker
                break
            time.sleep(.1)
        self.assertIsNotNone(replacement, "supervisor did not replace the killed test worker")
        self.assertEqual(_owner(self.root, "supervisor")["instance_id"], first["supervisor"]["instance_id"])

    def test_gui_close_does_not_stop_local_factual_capture(self):
        self._gui_close_case(project=False)

    def test_gui_close_preserves_projection_and_factual_capture(self):
        self._gui_close_case(project=True)

    def _gui_close_case(self, *, project):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Page)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        # The shim is loaded only by the isolated child Python processes. It
        # installs the existing test-only loopback Playwright adapter.
        shim = self.root / "test-python"
        shim.mkdir()
        (shim / "sitecustomize.py").write_text("""
import os, time
from pathlib import Path
from urllib.parse import urlsplit
from tmo.application.v5_observation import ObservationService
from tmo.infrastructure.media_store import MediaStore
from integration.test_playwright_capture import _LocalFixtureCapture
port = int(os.environ["TMO_TEST_FIXTURE_PORT"])
def fixture_browser(self, cid, request):
    url = urlsplit(request["url"])
    if url.scheme != "http" or url.hostname != "127.0.0.1" or url.port != port:
        raise PermissionError("Only this test fixture is authorized")
    if os.environ.get("TMO_TEST_WAIT_GUI_CLOSE"):
        deadline = time.monotonic() + 20
        while not (self.pipeline.root / "gui-closed-at.txt").exists():
            if time.monotonic() >= deadline:
                raise TimeoutError("GUI did not close")
            time.sleep(.05)
    return _LocalFixtureCapture(MediaStore(self.pipeline.root / "media"), port)
ObservationService.browser = fixture_browser
""", encoding="utf-8")
        env = os.environ.copy()
        repo = Path(__file__).resolve().parents[2]
        env["PYTHONPATH"] = os.pathsep.join((str(shim), str(repo / "src"), str(repo / "tests"),
                                              env.get("PYTHONPATH", "")))
        env["TMO_TEST_FIXTURE_PORT"] = str(server.server_port)
        env["QT_QPA_PLATFORM"] = "offscreen"
        if project:
            env["TMO_TEST_WAIT_GUI_CLOSE"] = "1"
        code = """
from datetime import datetime, timedelta, timezone
from pathlib import Path
import os, sys, traceback
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from tmo.gui.v5_workspace import FilesystemWorkspace, main
root = Path(sys.argv[1])
os.environ["TMO_WORKSPACE"] = str(root)
app = QApplication([])
def submit_and_close():
    try:
        window = next(w for w in app.topLevelWidgets() if isinstance(w, FilesystemWorkspace))
        project = sys.argv[3] == "project"
        cid = window.pipeline.submit(sys.argv[2], datetime.now(timezone.utc) + timedelta(seconds=30 if project else 8),
            authorize_observation=True, request_reconstruction=project,
            projection_strategy="CARRY_FORWARD_LAST_OBSERVATION" if project else None)
        (root / "submitted-id.txt").write_text(cid, encoding="utf-8")
        window.close()
    except Exception:
        traceback.print_exc()
        app.exit(1)
QTimer.singleShot(0, submit_and_close)
result = main()
(root / "gui-closed-at.txt").write_text(datetime.now(timezone.utc).isoformat(), encoding="utf-8")
raise SystemExit(result)
"""
        url = f"http://127.0.0.1:{server.server_port}/"
        result = subprocess.run([sys.executable, "-c", code, str(self.root), url, "project" if project else "observe"], env=env,
                                capture_output=True, text=True, timeout=25)
        self.assertEqual(result.returncode, 0, result.stderr)
        cid = (self.root / "submitted-id.txt").read_text(encoding="utf-8")
        # The GUI process exited. Worker and supervisor remain detached.
        pipeline = CapturePipeline(SQLiteEventStore(self.root / "tmo.sqlite3"), self.root)
        deadline = time.monotonic() + 45
        kinds = set()
        while time.monotonic() < deadline:
            kinds = {event.event_type for event in pipeline.events(cid)}
            if kinds & {"V5ObservationCompleted", "V5ObservationFailed",
                        "V5ObservationUncertain", "V5ObservationBlocked", "V5CaptureMissed"}:
                break
            time.sleep(.15)
        self.assertIn("V5ObservationCompleted", kinds)
        self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in pipeline.events(cid)), 1)
        from tmo.application.v5_observation import ObservationService
        folder = ObservationService(pipeline).folder(cid)
        manifest = json.loads((folder / "observation.json").read_text(encoding="utf-8"))
        image = Path(manifest["media_path"])
        self.assertGreaterEqual(datetime.fromisoformat(manifest["captured_at_utc"]),
                                datetime.fromisoformat((self.root / "gui-closed-at.txt").read_text(encoding="utf-8")))
        from tmo.infrastructure.v5_snapshots import inspect_png
        self.assertTrue(image.is_file())
        self.assertEqual(hashlib.sha256(image.read_bytes()).hexdigest(), manifest["sha256"])
        self.assertEqual(inspect_png(image.read_bytes()), (manifest["image_width"], manifest["image_height"]))
        if project:
            composition = json.loads((folder / "composition_manifest.json").read_text(encoding="utf-8"))
            source = folder / "projection" / "source.png"
            projection = folder / "projection" / "projection.png"
            self.assertTrue(source.is_file())
            self.assertTrue(projection.is_file())
            self.assertEqual(inspect_png(source.read_bytes()), tuple(composition["source_dimensions"]))
            self.assertEqual(inspect_png(projection.read_bytes()), tuple(composition["projection_dimensions"]))
            self.assertLess(datetime.fromisoformat(composition["projection_created_at_utc"]),
                            datetime.fromisoformat(composition["target_utc"]))
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(), composition["source_sha256"])
            self.assertEqual(hashlib.sha256(projection.read_bytes()).hexdigest(), composition["projection_sha256"])
            self.assertGreaterEqual(datetime.fromisoformat(composition["source_observed_at_utc"]),
                datetime.fromisoformat((self.root / "gui-closed-at.txt").read_text(encoding="utf-8")))
            self.assertIn("V5ReconstructionCompleted", kinds)
            self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in pipeline.events(cid)), 1)



if __name__ == "__main__":
    unittest.main()
