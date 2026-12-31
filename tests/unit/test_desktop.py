import os
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
try:
    import PySide6
except ImportError:
    PySide6 = None

@unittest.skipIf(PySide6 is None, "desktop extra not installed")
class DesktopTests(unittest.TestCase):
    def test_workspace_timer_stops_on_close_and_restarts_on_show(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from tmo.gui.workspace import Workspace
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            window = Workspace(SQLiteEventStore(Path(tmp)/"tmo.sqlite3"))
            self.assertTrue(window.timer.isActive())
            window.show()
            window.close()
            self.assertFalse(window.timer.isActive())
            window.show()
            app.processEvents()
            self.assertTrue(window.timer.isActive())
            window.close()
            self.assertFalse(window.timer.isActive())
        app.processEvents()

    def test_workspace_navigation_and_redaction(self):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from PySide6.QtWidgets import QApplication
        from tmo.gui.workspace import Workspace, display_payload
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            window = Workspace(SQLiteEventStore(Path(tmp)/"tmo.sqlite3"))
            for i in range(len(window.pages)):
                window.nav.setCurrentRow(i)
                self.assertEqual(window.stack.currentIndex(), i)
            self.assertNotIn("token", display_payload({"token":"secret"}))
            self.assertEqual(display_payload({"original_url":"https://example.org/?token=secret"})["original_url"],"https://example.org")
            window.close()
    def test_preview_rejects_corruption_and_clears_stale_image(self):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        import hashlib,json
        from PySide6.QtWidgets import QApplication, QTableWidgetItem
        from PySide6.QtGui import QImage, QColor
        from tmo.gui.workspace import Workspace
        from types import SimpleNamespace
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"capture.png"
            image = QImage(4,4,QImage.Format_RGB32); image.fill(QColor("teal")); image.save(str(path))
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            payload = {"media_path":str(path),"sha256":digest}
            event = SimpleNamespace(event_type="CaptureCompleted",payload=payload)
            store = SimpleNamespace(list_events=lambda: [SimpleNamespace(envelope=event)])
            # Build with a real store, then substitute only the preview lookup.
            from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
            window = Workspace(SQLiteEventStore(Path(tmp)/"tmo.sqlite3"))
            window.store = store
            table = window.make_table(); table.setRowCount(1)
            table.setItem(0,2,QTableWidgetItem(json.dumps(payload))); table.setCurrentCell(0,2)
            window.preview_image(table)
            self.assertFalse(window.image_preview.pixmap().isNull())
            path.write_bytes(b"corrupt")
            window.preview_image(table)
            self.assertEqual(window.image_preview.text(),"Integrity check failed")
            table.setItem(0,2,QTableWidgetItem("{}")); window.preview_image(table)
            self.assertEqual(window.image_preview.text(),"Artifact unavailable")
            window.close()
    def test_live_refresh_and_accessible_fields(self):
        os.environ.setdefault("QT_QPA_PLATFORM","offscreen")
        from datetime import datetime, timedelta, timezone
        from PySide6.QtWidgets import QApplication
        from tmo.gui.workspace import Workspace
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        from tmo.application.projection_service import ProjectionService
        from tmo.domain.temporal import CaptureRequest
        app = QApplication.instance() or QApplication([])
        with TemporaryDirectory() as tmp:
            store = SQLiteEventStore(Path(tmp)/"tmo.sqlite3")
            window = Workspace(store)
            self.assertEqual(window.url.accessibleName(),"Public URL")
            self.assertEqual(window.target.accessibleName(),"Target UTC")
            window.nav.setCurrentRow(2)
            now = datetime.now(timezone.utc)
            ProjectionService(store).commit_request(CaptureRequest.create("https://example.org/",now,now+timedelta(days=2)))
            for _ in range(5): window.tick()
            self.assertGreater(window.views[0][0].rowCount(),0)
            window.close()
