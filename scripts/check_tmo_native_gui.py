"""Native Qt Windows smoke check; run with QT_SCALE_FACTOR for scale probes."""
import json, os
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import Qt
from PySide6.QtGui import QAccessible
from PySide6.QtTest import QTest
from tmo.gui.workspace import Workspace, STYLE
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore

app = QApplication([])
app.setStyleSheet(STYLE)
with TemporaryDirectory() as tmp:
    window = Workspace(SQLiteEventStore(Path(tmp)/"tmo.sqlite3"))
    window.show(); app.processEvents()
    window.nav.setFocus()
    for i in range(len(window.pages)):
        window.nav.setCurrentRow(i)
        app.processEvents()
        assert window.stack.currentIndex() == i
    window.nav.setCurrentRow(1); window.url.setFocus(); app.processEvents()
    assert QAccessible.queryAccessibleInterface(window.url).text(QAccessible.Name) == "Public URL"
    QTest.keyClick(window.url, Qt.Key_Tab); app.processEvents()
    assert window.target.hasFocus()
    QTest.keyClick(window.target, Qt.Key_Backtab); app.processEvents()
    assert window.url.hasFocus()
    window.resize(900, 600); app.processEvents()
    print(json.dumps({"platform": app.platformName(), "scale_factor": os.environ.get("QT_SCALE_FACTOR","1"),
        "device_pixel_ratio": window.devicePixelRatioF(), "pages":len(window.pages),
        "keyboard_tab_backtab":True, "accessible_name_verified":True, "width":window.width(), "height":window.height()}))
    window.close()
