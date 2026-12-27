"""TMO desktop workspace."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QListWidget, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QLineEdit, QTextEdit, QMessageBox, QFrame)
from tmo.domain.temporal import CaptureRequest
from tmo.application.projection_service import ProjectionService
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.access_forensics.privacy import origin_only

STYLE = """
QWidget { background:#101722; color:#e4ebf5; font-family:'Segoe UI'; font-size:13px; }
QFrame#rail { background:#141e2c; border-right:1px solid #293548; }
QLabel#brand { color:#f4f7fc; font-size:30px; font-weight:700; }
QLabel#eyebrow { color:#55ddcb; font-size:11px; font-weight:700; letter-spacing:2px; }
QLabel#heading { font-size:32px; font-weight:600; color:#f5f8ff; }
QLabel#muted { color:#9babc0; }
QFrame#card { background:#192435; border:1px solid #2b3a50; border-radius:12px; }
QPushButton { background:#223147; border:1px solid #33445c; border-radius:8px; padding:10px 15px; }
QPushButton:hover { background:#30435d; }
QPushButton:focus, QLineEdit:focus { border:1px solid #55ddcb; }
QPushButton#primary { background:#55ddcb; color:#102724; font-weight:700; }
QListWidget, QTableWidget, QTextEdit, QLineEdit { background:#192435; border:1px solid #2b3a50; border-radius:8px; padding:7px; selection-background-color:#285c65; }
QListWidget#nav { border:0; background:#141e2c; padding:0; }
QListWidget#nav::item { padding:12px; margin:2px 0; border-radius:7px; }
QListWidget#nav::item:selected { background:#25474e; color:#75eadb; }
QHeaderView::section { background:#223147; color:#aabbd1; border:0; padding:10px; }
QTableWidget { gridline-color:#2b3a50; }
"""

def display_payload(payload):
    # Allowlist presentation fields to avoid exposing credentials or raw diagnostics.
    allowed = {"target_utc", "projection_id", "observation_id", "sha256", "outcome",
               "status", "state", "category", "disposition", "media_path"}
    result = {k:v for k,v in payload.items() if k in allowed and isinstance(v,(str,int,float,bool))}
    if isinstance(payload.get("original_url"), str):
        result["original_url"] = origin_only(payload["original_url"])
    return result

def label(text, name=None):
    item = QLabel(text)
    if name: item.setObjectName(name)
    return item

class Workspace(QMainWindow):
    pages = ("Overview", "Capture request", "Timeline", "Projections", "Observations",
             "Reconciliation", "Diagnostics", "Recovery", "System monitor")
    def __init__(self, store):
        super().__init__()
        self.store = store
        self.setWindowTitle("TMO — Temporal Media Oracle")
        self.resize(1180, 760)
        self.setMinimumSize(850, 560)
        root = QWidget(); layout = QHBoxLayout(root)
        layout.setContentsMargins(0,0,0,0); layout.setSpacing(0)
        rail = QFrame(); rail.setObjectName("rail"); rail.setFixedWidth(222)
        side = QVBoxLayout(rail); side.setContentsMargins(20,27,20,20)
        side.addWidget(label("TMO", "brand"))
        side.addWidget(label("TEMPORAL MEDIA ORACLE", "eyebrow")); side.addSpacing(24)
        self.nav = QListWidget(); self.nav.setObjectName("nav")
        self.nav.addItems(self.pages); side.addWidget(self.nav,1)
        side.addWidget(label("●  LOCAL WORKSPACE", "eyebrow")); layout.addWidget(rail)
        body = QWidget(); main = QVBoxLayout(body); main.setContentsMargins(30,24,30,24)
        top = QHBoxLayout(); top.addWidget(label("WORKSPACE / TEMPORAL OPERATIONS", "eyebrow"))
        top.addStretch(); self.time = label("", "muted"); top.addWidget(self.time); main.addLayout(top)
        self.heading = label("Overview","heading"); main.addWidget(self.heading)
        self.stack = QStackedWidget(); main.addWidget(self.stack,1)
        overview = QWidget(); ov = QVBoxLayout(overview); ov.setContentsMargins(0,0,0,0)
        hero = QFrame(); hero.setObjectName("card"); h = QVBoxLayout(hero)
        h.setContentsMargins(22,20,22,20)
        h.addWidget(label("TEMPORAL WORKSPACE","eyebrow"))
        h.addWidget(label("From request to evidence","heading"))
        h.addWidget(label("Track projections, physical observations and reconciliation in one timeline.","muted"))
        button = QPushButton("＋  New capture request"); button.setObjectName("primary")
        button.clicked.connect(lambda: self.nav.setCurrentRow(1)); h.addWidget(button,0,Qt.AlignLeft)
        ov.addWidget(hero)
        self.summary = label("","muted"); ov.addWidget(self.summary)
        metrics = QHBoxLayout()
        self.metrics = []
        for title in ("PROJECTIONS", "OBSERVATIONS", "RECONCILIATIONS"):
            card = QFrame(); card.setObjectName("card")
            box = QVBoxLayout(card); box.setContentsMargins(16,12,16,12)
            box.addWidget(label(title,"eyebrow")); number = label("0","heading")
            box.addWidget(number); self.metrics.append(number); metrics.addWidget(card)
        ov.addLayout(metrics)
        self.table = self.make_table(); ov.addWidget(self.table,1); self.stack.addWidget(overview)
        form = QWidget(); f = QVBoxLayout(form); f.setAlignment(Qt.AlignTop)
        f.addWidget(label("Request a future observation","eyebrow"))
        f.addWidget(label("Public URL")); self.url = QLineEdit(); self.url.setPlaceholderText("https://example.org/page"); f.addWidget(self.url)
        f.addWidget(label("Target UTC · ISO 8601")); self.target = QLineEdit()
        self.target.setText((datetime.now(timezone.utc)+timedelta(days=1,minutes=1)).isoformat(timespec="seconds")); f.addWidget(self.target)
        f.addWidget(label("Production targets must be between 1 and 7 days from submission.","muted"))
        submit = QPushButton("Create projection"); submit.setObjectName("primary"); submit.clicked.connect(self.submit); f.addWidget(submit)
        self.stack.addWidget(form); self.views = []
        for _ in self.pages[2:]:
            panel = QWidget(); v = QVBoxLayout(panel); v.setContentsMargins(0,0,0,0)
            table = self.make_table(); v.addWidget(table,1)
            detail = QTextEdit(); detail.setReadOnly(True); detail.setMaximumHeight(180); v.addWidget(detail)
            table.itemSelectionChanged.connect(lambda t=table,d=detail: self.show_detail(t,d))
            self.views.append((table,detail)); self.stack.addWidget(panel)
            if _ == "Observations":
                self.image_preview = label("")
                self.image_preview.setAlignment(Qt.AlignCenter)
                self.image_preview.setMaximumHeight(220); v.addWidget(self.image_preview)
                table.itemSelectionChanged.connect(lambda t=table: self.preview_image(t))
        layout.addWidget(body,1); self.setCentralWidget(root)
        self.nav.currentRowChanged.connect(self.navigate); self.nav.setCurrentRow(0)
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(1000); self.tick()
    @staticmethod
    def make_table():
        t = QTableWidget(0,3); t.setHorizontalHeaderLabels(["UTC / ID","Event","Source / detail"])
        t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        t.verticalHeader().hide(); t.setEditTriggers(QTableWidget.NoEditTriggers)
        t.setSelectionBehavior(QTableWidget.SelectRows); return t
    def tick(self):
        self.time.setText(datetime.now(timezone.utc).strftime("%H:%M:%S UTC"))
    def fill(self,t,rows):
        t.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row): t.setItem(i,j,QTableWidgetItem(str(value)))
    def show_detail(self,t,d):
        if t.currentRow() >= 0 and t.item(t.currentRow(),2): d.setPlainText(t.item(t.currentRow(),2).text())
    def preview_image(self, table):
        row = table.currentRow()
        if row < 0 or not table.item(row,2): return
        try:
            payload = json.loads(table.item(row,2).text())
            path = Path(payload["media_path"])
            if not path.is_file(): return
            image = QPixmap(str(path))
            if not image.isNull():
                self.image_preview.setPixmap(image.scaled(600, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except (KeyError, ValueError, TypeError, OSError):
            self.image_preview.clear()
    def navigate(self,index):
        if index < 0: return
        self.heading.setText(self.pages[index]); self.stack.setCurrentIndex(index); self.refresh()
    def refresh(self):
        events = [e.envelope for e in self.store.list_events()]
        projections = [e for e in events if e.event_type == "ProjectionGenerated"]
        for label_widget, kinds in zip(self.metrics, ({"ProjectionGenerated"},{"CaptureCompleted"},{"ProjectionReconciled"})):
            label_widget.setText(str(sum(e.event_type in kinds for e in events)))
        self.summary.setText(f"{len(projections)} projections     ·     {len(events)} recorded events     ·     Local event store")
        self.fill(self.table, [(e.payload.get("target_utc",""),"Projected",origin_only(e.payload.get("original_url",""))) for e in reversed(projections)])
        filters = [None, {"ProjectionGenerated"}, {"MediaCaptured","CaptureCompleted"}, {"ProjectionReconciled"},
                   {"AccessFailureClassified","AccessRecoveryRequired","ForensicSessionCompleted"},
                   {"CaptureFailed","DualCaptureRecoveryUnresolved","FactualCaptureFenceFinished"},
                   {"FactualCaptureFenceClaimed","FactualCaptureFenceFinished","CaptureScheduled"}]
        for (table,_), kinds in zip(self.views,filters):
            selected = reversed(events) if kinds is None else (e for e in reversed(events) if e.event_type in kinds)
            self.fill(table, [(e.occurred_at_utc.isoformat(),e.event_type,json.dumps(display_payload(e.payload),ensure_ascii=False)) for e in selected])
    def submit(self):
        try:
            url = self.url.text().strip(); p = urlsplit(url)
            if p.scheme not in ("https","http") or not p.hostname or p.username or p.password:
                raise ValueError("Enter an HTTP(S) URL without credentials.")
            request = CaptureRequest.create(url, datetime.now(timezone.utc), datetime.fromisoformat(self.target.text().strip()))
            ProjectionService(self.store).commit_request(request)
        except (ValueError, TypeError) as error:
            QMessageBox.warning(self,"Request could not be created",str(error)); return
        self.nav.setCurrentRow(0)

def main():
    import os
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TMO"
    root.mkdir(parents=True,exist_ok=True)
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    window = Workspace(SQLiteEventStore(root/"tmo.sqlite3")); window.show()
    return app.exec()
