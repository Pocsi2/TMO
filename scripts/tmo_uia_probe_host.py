"""Temporary native Qt host for Windows UI Automation inspection."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QApplication
from tmo.gui.workspace import Workspace, STYLE
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore

app = QApplication([])
app.setStyleSheet(STYLE)
with TemporaryDirectory() as tmp:
    window = Workspace(SQLiteEventStore(Path(tmp)/"tmo.sqlite3"))
    window.show(); window.nav.setCurrentRow(1); app.processEvents()
    Path(sys.argv[1]).write_text(str(int(window.winId())), encoding="ascii")
    QTimer.singleShot(30000, app.quit)
    app.exec()
