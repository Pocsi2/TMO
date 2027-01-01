"""TMO NEXT Windows entry point and offline packaged acceptance smoke."""
import os
from pathlib import Path
import sys
import json
import tempfile

if getattr(sys, "frozen", False):
    os.environ["PLAYWRIGHT_BROWSERS_PATH"] = str(Path(sys._MEIPASS) / "ms-playwright")


def smoke(output):
    from datetime import datetime, timedelta, timezone
    import hashlib
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication
    from tmo.gui.v5_workspace import FilesystemWorkspace
    from tmo.application.v5_pipeline import CapturePipeline
    from tmo.application.v5_reconstruction import SnapshotReconstruction
    from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
    from playwright.sync_api import sync_playwright
    app = QApplication.instance() or QApplication([])
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"trusted_operators.json").write_text('["smoke-fixture"]', encoding="utf-8")
        image = QImage(32, 24, QImage.Format_RGB32)
        image.fill(QColor("teal"))
        png = root/"fixture.png"
        assert image.save(str(png), "PNG")
        pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
        service = SnapshotReconstruction(pipeline)
        target = datetime.now(timezone.utc)+timedelta(days=1)
        digest = hashlib.sha256(png.read_bytes()).hexdigest()
        service.registry.register(url="https://example.org/fixture", target=target.isoformat(),
            png=png, expected_sha256=digest, version="smoke-v1", operator="smoke-fixture",
            provenance="Packaged local test fixture", viewport=(32, 24))
        window = FilesystemWorkspace(pipeline)
        window.show()
        app.processEvents()
        cid = pipeline.submit("https://example.org/fixture", target)
        pipeline.transition(cid, "Resolving")
        service.perform(cid)
        assert pipeline.state(cid) == "RECONSTRUCTED"
        assert hashlib.sha256((service.folder(cid)/"Reconstructed.png").read_bytes()).hexdigest() == digest
        pipeline.recover()
        window.select_file(window.model.index(str(service.folder(cid))))
        window.temporal_navigation.click()
        app.processEvents()
        navigator = window.temporal_dialog
        assert navigator and navigator.version.count() == 1
        assert navigator.image.pixmap() and not navigator.image.pixmap().isNull()
        navigator.cutoff.setText("2000-01-01T00:00:00+00:00")
        navigator.seek()
        assert navigator.version.count() == 0
        navigator.latest()
        assert navigator.version.count() == 1
        navigator.close()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_content("<h1>Local packaged smoke</h1>")
            screenshot = page.screenshot(type="png")
            browser_version = browser.version
            browser.close()
        window.close()
    Path(output).write_text(json.dumps({"status": "PASS", "filesystem_ui": "PASS",
        "reconstruction": "PASS", "persistence": "PASS", "chromium": "PASS", "temporal_navigation": "PASS",
        "chromium_version": browser_version, "screenshot_bytes": len(screenshot),
        "frozen": bool(getattr(sys, "frozen", False))}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in {"--observation-supervisor", "--observation-worker"}:
        from tmo.application.observation_supervisor import main
        raise SystemExit(main(sys.argv[1:]))
    if len(sys.argv) == 3 and sys.argv[1] == "--smoke":
        smoke(sys.argv[2])
    else:
        from tmo.gui.v5_workspace import main
        raise SystemExit(main())
