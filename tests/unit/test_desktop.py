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
