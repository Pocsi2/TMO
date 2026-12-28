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

if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke":
        smoke(sys.argv[2])
    else:
        from tmo.gui.workspace import main
        raise SystemExit(main())
