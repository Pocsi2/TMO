"""Offline packaged browser failure and artifact integrity probes."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def run(output):
    from playwright.sync_api import sync_playwright, TimeoutError
    from tmo.infrastructure.media_store import MediaStore, MediaIntegrityError

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/timeout":
                import time
                time.sleep(1)
            self.send_response(403 if self.path == "/denied" else 200)
            self.end_headers()
            try:
                self.wfile.write(b"<h1>Local fixture</h1>")
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    results = {}
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            try:
                page = browser.new_page()
                base = f"http://127.0.0.1:{server.server_port}"
                response = page.goto(base + "/denied")
                assert response.status == 403
                results["main_document_denial"] = response.status
                try:
                    page.goto(base + "/timeout", timeout=100)
                except TimeoutError:
                    results["navigation_timeout"] = "PASS"
                else:
                    raise AssertionError("timeout did not occur")
                response = page.goto(base + "/ok")
                assert response.status == 200
                png = page.screenshot(type="png")
                assert png.startswith(b"\x89PNG\r\n\x1a\n")
                results["local_png"] = "PASS"
            finally:
                browser.close()
                assert not browser.is_connected()
                results["browser_closed"] = "PASS"
        with TemporaryDirectory() as directory:
            store = MediaStore(directory)
            path, size, digest = store.store("fixture", "attempt", png)
            assert digest == hashlib.sha256(png).hexdigest()
            store.verify(path, size, digest)
            path.write_bytes(b"corrupt")
            try:
                store.verify(path, size, digest)
            except MediaIntegrityError:
                results["corruption_rejected"] = "PASS"
            else:
                raise AssertionError("corruption accepted")
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    Path(output).write_text(json.dumps({"status": "PASS", "scope": "local browser and media primitives",
        "results": results}, indent=2), encoding="utf-8")
