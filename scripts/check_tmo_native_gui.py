"""Native Qt Windows smoke check; run with QT_SCALE_FACTOR for scale probes."""
import json, os
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtWidgets import QApplication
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
    window.resize(900, 600); app.processEvents()
    print(json.dumps({"platform": app.platformName(), "scale_factor": os.environ.get("QT_SCALE_FACTOR","1"),
        "device_pixel_ratio": window.devicePixelRatioF(), "pages":len(window.pages),
        "navigation_focus":window.nav.hasFocus(), "width":window.width(), "height":window.height()}))
    window.close()
