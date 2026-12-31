"""Windows desktop entry point, including packaged offline smoke validation."""
import os
from pathlib import Path
import sys
import json
import tempfile

if getattr(sys, "frozen", False):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(Path(sys._MEIPASS) / "ms-playwright")

def smoke(output):
    from PySide6.QtWidgets import QApplication
    from tmo.gui.workspace import Workspace, STYLE
    from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
    from playwright.sync_api import sync_playwright
    app = QApplication([])
    app.setStyleSheet(STYLE)
    with tempfile.TemporaryDirectory() as tmp:
        store = SQLiteEventStore(Path(tmp)/"tmo.sqlite3")
        window = Workspace(store); window.show(); app.processEvents()
        for i in range(len(window.pages)):
            window.nav.setCurrentRow(i); app.processEvents()
            assert window.stack.currentIndex() == i
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content("<h1>Local packaging verification</h1>")
            png = page.screenshot(type="png")
            version = browser.version
            browser.close()
        window.close()
    Path(output).write_text(json.dumps({"status":"PASS","gui":"PASS","sqlite":"PASS",
        "chromium":"PASS","chromium_version":version,"png_bytes":len(png),
        "frozen":bool(getattr(sys,"frozen",False))},indent=2),encoding="utf-8")

def verify_persistence(directory, output):
    from datetime import datetime, timedelta, timezone
    from uuid import UUID
    from tmo.domain.clocks import SystemPhysicalClock
    from tmo.domain.temporal import CaptureRequest
    from tmo.application.projection_service import ProjectionService
    from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
    from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    store = SQLiteEventStore(root/"tmo.sqlite3")
    cid = UUID("6264035e-831c-42ad-958b-25e0f29a865e")
    clock = SystemPhysicalClock()
    existing = store.get_projection_for_request(str(cid))
    if existing is None:
        now = clock.now_utc()
        request = CaptureRequest.create("https://example.org/", now-timedelta(days=1), now, request_id=cid)
        projection = ProjectionService(store, clock=clock).commit_request(request).projection
        fence = CaptureFence(store, clock)
        fence.claim(str(cid), "browser", request.window)
        phase = "CREATED_CLAIM"
    else:
        from tmo.domain.temporal import CaptureWindow
        projection = existing
        fence = CaptureFence(store, clock)
        state = fence.inspect(str(cid))
        assert state["state"] == "EXECUTION_UNCERTAIN"
        window = CaptureWindow(projection.window_start_utc, projection.window_end_utc)
        try:
            fence.claim(str(cid), "browser", window)
        except FenceConflict:
            pass
        else:
            raise AssertionError("duplicate claim accepted")
        phase = "REOPENED_UNCERTAIN"
    Path(output).write_text(json.dumps({"status":"PASS","phase":phase,
        "projection_digest":projection.logical_digest,"target_utc":projection.target_utc.isoformat(),
        "fence":fence.inspect(str(cid))["state"], "frozen":bool(getattr(sys,"frozen",False))},
        indent=2),encoding="utf-8")

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke":
        smoke(sys.argv[2])
    elif len(sys.argv) == 3 and sys.argv[1] == "--verify-privacy":
        from tmo_packaged_privacy_probe import run
        run(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "--verify-recovery":
        from tmo_packaged_recovery_probe import run
        run(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 3 and sys.argv[1] == "--verify-failures":
        from tmo_packaged_failure_probe import run
        run(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "--verify-persistence":
        verify_persistence(sys.argv[2], sys.argv[3])
    else:
        from tmo.gui.workspace import main
        raise SystemExit(main())
