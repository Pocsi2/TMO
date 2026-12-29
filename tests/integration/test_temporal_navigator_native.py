"""Exercise native Windows Qt dialog lifecycle in an isolated process."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows native Qt platform required")
class NativeNavigatorTests(unittest.TestCase):
    def test_native_dialog_close_without_capture(self):
        env = os.environ.copy()
        env["QT_QPA_PLATFORM"] = "windows"
        env.pop("QT_QPA_FONTDIR", None)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2]/"src")
        code = r'''
import tempfile
from pathlib import Path
from uuid import uuid4
from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtWidgets import QApplication
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.gui.temporal_navigator import TemporalNavigator
app = QApplication([])
app.setQuitOnLastWindowClosed(False)
assert app.platformName() == "windows", app.platformName()
with tempfile.TemporaryDirectory() as directory:
    root = Path(directory)
    pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
    navigator = TemporalNavigator(pipeline, str(uuid4()))
    navigator.setAttribute(Qt.WA_DontShowOnScreen, True)
    navigator.show()
    app.processEvents()
    assert int(navigator.winId()) != 0
    assert navigator.close()
    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
    app.processEvents()
    assert not pipeline.events()
print("native Windows dialog closed without capture", flush=True)
'''
        result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                                text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("closed without capture", result.stdout)
