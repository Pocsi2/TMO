"""TMO desktop workspace."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QApplication, QWidget, QMainWindow, QHBoxLayout, QVBoxLayout,
    QLabel, QPushButton, QListWidget, QStackedWidget, QTableWidget, QTableWidgetItem,
    QHeaderView, QLineEdit, QTextEdit, QMessageBox, QFrame, QCheckBox, QInputDialog, QListWidgetItem, QComboBox)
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
               "status", "state", "category", "disposition", "media_path", "target_timestamp_utc",
               "actual_capture_timestamp_utc", "temporal_deviation_seconds", "observation_integrity_status",
               "projection_id", "failure_reason", "target_utc", "window_end_utc"}
    result = {k:v for k,v in payload.items() if k in allowed and isinstance(v,(str,int,float,bool))}
    if isinstance(payload.get("original_url"), str):
        result["original_url"] = origin_only(payload["original_url"])
    return result

def label(text, name=None):
    item = QLabel(text)
    if name: item.setObjectName(name)
    return item

class CompositionPreviewLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.original_pixmap = None
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumSize(300, 160)

    def set_preview(self, image):
        self.original_pixmap = QPixmap.fromImage(image)
        self.update_preview()

    def update_preview(self):
        if self.original_pixmap:
            self.setPixmap(self.original_pixmap.scaled(self.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_preview()


class Workspace(QMainWindow):
    pages = ("Overview", "Capture request", "Timeline", "Projections", "Observations",
             "Reconciliation", "Diagnostics", "Recovery", "System monitor", "Compositions")
    def __init__(self, store, dispatcher=None):
        super().__init__()
        self.store = store
        self.dispatcher = dispatcher
        from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore
        self.compositions = SQLiteCompositionStore(store)
        self.last_event_id = None
        self.refresh_ticks = 0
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
        self.nav.setAccessibleName("Workspace navigation")
        self.nav.setAccessibleDescription("Select a workspace page with arrow keys.")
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
        url_label = label("Public URL"); f.addWidget(url_label); self.url = QLineEdit(); url_label.setBuddy(self.url)
        self.url.setAccessibleName("Public URL")
        self.url.setAccessibleDescription("HTTP or HTTPS URL without credentials, query or fragment.")
        self.url.setPlaceholderText("https://example.org/page"); f.addWidget(self.url)
        target_label = label("Target UTC · ISO 8601"); f.addWidget(target_label); self.target = QLineEdit()
        target_label.setBuddy(self.target)
        self.target.setAccessibleName("Target UTC")
        self.target.setAccessibleDescription("Timezone-aware ISO 8601, one to seven days from submission.")
        self.target.setText((datetime.now(timezone.utc)+timedelta(days=1,minutes=1)).isoformat(timespec="seconds")); f.addWidget(self.target)
        f.addWidget(label("Production targets must be between 1 and 7 days from submission.","muted"))
        self.capture_optin = QCheckBox("Authorize physical capture of this public URL at the target time")
        self.capture_optin.setAccessibleName("Authorize physical capture")
        self.capture_optin.setAccessibleDescription("Allow a browser capture of this URL at the target.")
        self.capture_optin.setChecked(False); f.addWidget(self.capture_optin)
        submit = QPushButton("Create projection"); submit.setObjectName("primary"); submit.clicked.connect(self.submit); f.addWidget(submit)
        self.stack.addWidget(form); self.views = []
        for _ in self.pages[2:-1]:
            panel = QWidget(); v = QVBoxLayout(panel); v.setContentsMargins(0,0,0,0)
            table = self.make_table(); table.setAccessibleName(_ + " events")
            table.setAccessibleDescription("Select a row to inspect the recorded evidence.")
            v.addWidget(table,1)
            detail = QTextEdit(); detail.setAccessibleName(_ + " details"); detail.setReadOnly(True); detail.setMaximumHeight(180); v.addWidget(detail)
            table.itemSelectionChanged.connect(lambda t=table,d=detail: self.show_detail(t,d))
            if _ == "Recovery":
                inspect = QPushButton("Inspect selected capture state")
                inspect.setAccessibleDescription("Read the durable capture fence state without retrying.")
                inspect.clicked.connect(lambda checked=False,t=table,d=detail: self.inspect_recovery(t,d))
                v.addWidget(inspect)
                verify = QPushButton("Verify staged evidence")
                verify.setAccessibleDescription("Verify stored evidence integrity without opening a browser.")
                verify.clicked.connect(lambda checked=False,t=table,d=detail: self.verify_recovery(t,d))
                v.addWidget(verify)
                recover = QPushButton("Authorize eligible recovery")
                recover.setAccessibleDescription("Request an explicitly authorized retry of a classified failure within its original window.")
                recover.clicked.connect(lambda checked=False,t=table,d=detail: self.authorize_recovery(t,d))
                v.addWidget(recover)
            self.views.append((table,detail)); self.stack.addWidget(panel)
            if _ == "Observations":
                self.image_preview = label("")
                self.image_preview.setAccessibleName("Verified observation preview")
                self.image_preview.setAccessibleDescription("Displays a screenshot after SHA-256 verification.")
                self.image_preview.setAlignment(Qt.AlignCenter)
                self.image_preview.setMaximumHeight(220); v.addWidget(self.image_preview)
                table.itemSelectionChanged.connect(lambda t=table: self.preview_image(t))
        composition_panel = QWidget(); cv = QVBoxLayout(composition_panel)
        self.composition_list = QListWidget()
        self.composition_list.setAccessibleName("Temporal compositions")
        self.composition_list.setMaximumHeight(110)
        cv.addWidget(self.composition_list)
        self.version_selector = QComboBox()
        self.version_selector.setAccessibleName("Composition branch and version")
        cv.addWidget(self.version_selector)
        self.resolution_detail = QTextEdit()
        self.resolution_detail.setReadOnly(True)
        self.resolution_detail.setAccessibleName("Media dependency graph")
        self.resolution_detail.setMaximumHeight(110)
        cv.addWidget(self.resolution_detail)
        self.version_selector.currentIndexChanged.connect(lambda *_: self.show_selected_version())
        self.composition_image = CompositionPreviewLabel()
        self.composition_image.setAccessibleName("Temporal composition preview")
        self.composition_image.setAlignment(Qt.AlignCenter)
        self.composition_image.setMinimumSize(300, 160)
        cv.addWidget(self.composition_image, 1)
        self.composition_list.currentItemChanged.connect(lambda *_: self.show_composition())
        self.stack.addWidget(composition_panel)
        layout.addWidget(body,1); self.setCentralWidget(root)
        QWidget.setTabOrder(self.url, self.target)
        QWidget.setTabOrder(self.target, self.capture_optin)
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
        if self.dispatcher: self.dispatcher.poll()
        self.refresh_ticks += 1
        if self.refresh_ticks % 5 == 0:
            events = self.store.list_events()
            latest = str(events[-1].envelope.event_id) if events else ""
            if latest != self.last_event_id:
                self.refresh()

    def closeEvent(self, event):
        self.timer.stop()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if not self.timer.isActive():
            self.timer.start(1000)
    def fill(self,t,rows):
        t.setRowCount(len(rows))
        for i,row in enumerate(rows):
            for j,value in enumerate(row): t.setItem(i,j,QTableWidgetItem(str(value)))
    def show_detail(self,t,d):
        if t.currentRow() >= 0 and t.item(t.currentRow(),2):
            item = t.item(t.currentRow(),0)
            cid = item.data(Qt.UserRole) if item else None
            projection = self.store.get_projection_for_request(cid) if cid else None
            detail = t.item(t.currentRow(),2).text()
            if projection:
                detail = f"Projection target: {projection.target_utc.isoformat()}\nProjection digest: {projection.logical_digest}\nEvidence: {detail}"
            d.setPlainText(detail)
    def inspect_recovery(self, table, detail):
        row = table.currentRow()
        if row < 0: return
        item = table.item(row, 0)
        cid = item.data(Qt.UserRole) if item else None
        if not cid: return
        from tmo.infrastructure.capture_fence import CaptureFence
        from tmo.domain.clocks import SystemPhysicalClock
        states = [{"capture_id":cid, **CaptureFence(self.store, SystemPhysicalClock()).inspect(cid)}]
        detail.setPlainText(json.dumps(states, indent=2))
    def authorize_recovery(self, table, detail):
        row = table.currentRow()
        item = table.item(row, 0) if row >= 0 else None
        cid = item.data(Qt.UserRole) if item else None
        if not cid or not self.dispatcher: return
        reference, ok = QInputDialog.getText(self, "Authorize recovery",
            "Non-secret authorization reference for this failed capture")
        if not ok:
            self.sender().setFocus() if self.sender() else None
            return
        try:
            self.dispatcher.authorize_recovery(cid, reference)
            detail.setPlainText("Authorized recovery submitted within the original window.")
        except (ValueError, RuntimeError) as error:
            detail.setPlainText("Recovery unavailable: " + type(error).__name__)
    def verify_recovery(self, table, detail):
        row = table.currentRow()
        item = table.item(row, 0) if row >= 0 else None
        cid = item.data(Qt.UserRole) if item else None
        if not cid: return
        from tmo.infrastructure.capture_fence import CaptureFence
        from tmo.domain.clocks import SystemPhysicalClock
        from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
        if not self.dispatcher:
            detail.setPlainText("Desktop dispatcher unavailable"); return
        try:
            fence = CaptureFence(self.store, SystemPhysicalClock())
            manifest = fence.recover_media(cid, ProviderArtifactStore(self.dispatcher.root/"artifacts"))
            detail.setPlainText("Verified staged SHA-256: " + manifest["artifact_sha256"])
        except (ValueError, OSError, KeyError):
            detail.setPlainText("No verifiable staged evidence. No capture was retried.")
    def preview_image(self, table):
        import hashlib
        self.image_preview.clear()
        row = table.currentRow()
        if row < 0 or not table.item(row,2): return
        try:
            payload = json.loads(table.item(row,2).text())
            path = payload["media_path"]
            digest = payload["sha256"]
            # Only display an artifact referenced by a completed stored capture.
            match = any(e.envelope.event_type == "CaptureCompleted"
                and e.envelope.payload.get("media_path") == path
                and e.envelope.payload.get("sha256") == digest for e in self.store.list_events())
            if not match:
                self.image_preview.setText("Unverified artifact"); return
            with Path(path).open("rb") as stream:
                data = stream.read(32 * 1024 * 1024 + 1)
            if len(data) > 32 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != digest:
                self.image_preview.setText("Integrity check failed"); return
            image = QPixmap()
            if image.loadFromData(data, "PNG"):
                self.image_preview.setPixmap(image.scaled(600, 200, Qt.KeepAspectRatio, Qt.SmoothTransformation))
            else:
                self.image_preview.setText("Invalid PNG")
        except (KeyError, ValueError, TypeError, OSError):
            self.image_preview.setText("Artifact unavailable")
    def navigate(self,index):
        if index < 0: return
        self.heading.setText(self.pages[index]); self.stack.setCurrentIndex(index); self.refresh()
        if self.pages[index] == "Compositions":
            self.refresh_compositions()
    def refresh(self):
        stored = self.store.list_events()
        self.last_event_id = str(stored[-1].envelope.event_id) if stored else ""
        events = [e.envelope for e in stored]
        projections = [e for e in events if e.event_type == "ProjectionGenerated"]
        for label_widget, kinds in zip(self.metrics, ({"ProjectionGenerated"},{"CaptureCompleted"},{"ProjectionReconciled"})):
            label_widget.setText(str(sum(e.event_type in kinds for e in events)))
        self.summary.setText(f"{len(projections)} projections     ·     {len(events)} recorded events     ·     Local event store")
        self.fill(self.table, [(e.payload.get("target_utc",""),"Projected",origin_only(e.payload.get("original_url",""))) for e in reversed(projections)])
        filters = [None, {"ProjectionGenerated"}, {"MediaCaptured","CaptureCompleted"}, {"ProjectionReconciled"},
                   {"AccessFailureClassified","AccessRecoveryRequired","ForensicSessionCompleted","DesktopDispatchOutcome"},
                   {"CaptureFailed","DualCaptureRecoveryUnresolved","FactualCaptureFenceFinished","DesktopDispatchOutcome"},
                   {"FactualCaptureFenceClaimed","FactualCaptureFenceFinished","CaptureScheduled"}]
        for (table,_), kinds in zip(self.views,filters):
            current = table.item(table.currentRow(),0) if table.currentRow() >= 0 else None
            selected_id = current.data(Qt.UserRole + 1) if current else None
            selected = reversed(events) if kinds is None else (e for e in reversed(events) if e.event_type in kinds)
            selected = list(selected)
            self.fill(table, [(e.occurred_at_utc.isoformat(),e.event_type,json.dumps(display_payload(e.payload),ensure_ascii=False)) for e in selected])
            for row, event in enumerate(selected):
                table.item(row,0).setData(Qt.UserRole, event.aggregate_id)
                table.item(row,0).setData(Qt.UserRole + 1, str(event.event_id))
                if selected_id == str(event.event_id):
                    table.selectRow(row)
    def submit(self):
        try:
            url = self.url.text().strip(); p = urlsplit(url)
            if p.scheme not in ("https","http") or not p.hostname or p.username or p.password or p.query or p.fragment:
                raise ValueError("Enter an HTTP(S) URL without credentials, query or fragment.")
            request = CaptureRequest.create(url, datetime.now(timezone.utc), datetime.fromisoformat(self.target.text().strip()))
            ProjectionService(self.store).commit_request(request, evidence_references=
                ("tmc:required", "desktop:physical-capture-opt-in") if self.capture_optin.isChecked()
                else ("tmc:required",))
            from tmo.application.composition_service import CompositionService
            composition = CompositionService(self.compositions).create(request)
        except (ValueError, TypeError) as error:
            QMessageBox.warning(self,"Request could not be created",str(error)); return
        self.nav.setCurrentRow(len(self.pages) - 1)
        self.refresh_compositions(composition.composition_id)

    def refresh_compositions(self, selected=None):
        from tmo.application.composition_service import CompositionService
        failures = CompositionService(self.compositions).recover_pending_projections()
        if failures:
            self.composition_image.setText("Some compositions could not be recovered.")
        if selected is None and self.composition_list.currentItem():
            selected = self.composition_list.currentItem().data(Qt.UserRole)
        self.composition_list.blockSignals(True)
        self.composition_list.clear()
        index = 0
        for cid in self.compositions.composition_ids():
            versions = self.compositions.versions(cid)
            if not versions:
                continue
            latest = versions[-1]
            item = QListWidgetItem(
                f"{latest.source_url} · {latest.target_utc.isoformat()}")
            item.setData(Qt.UserRole, cid)
            self.composition_list.addItem(item)
            if cid == selected:
                index = self.composition_list.count() - 1
        if self.composition_list.count():
            self.composition_list.setCurrentRow(index)
        self.composition_list.blockSignals(False)
        self.show_composition()

    def show_composition(self):
        item = self.composition_list.currentItem()
        if not item:
            self.composition_image.setText("No temporal compositions yet.")
            return
        versions = self.compositions.versions(item.data(Qt.UserRole))
        if not versions:
            self.composition_image.setText("Composition unavailable.")
            return
        self.version_selector.blockSignals(True)
        self.version_selector.clear()
        for version in versions:
            self.version_selector.addItem(f"{version.branch} · v{version.version}", version)
        self.version_selector.setCurrentIndex(0)
        self.version_selector.blockSignals(False)
        self.show_selected_version()

    def show_selected_version(self):
        version = self.version_selector.currentData()
        if not version:
            return
        resolution = version.resolve()
        lines = [f"{node} · {state.value}" for node, state in resolution.states]
        lines.extend(f"{edge.prerequisite} → {edge.dependent}" for edge in version.dependencies)
        lines.extend(f"Alternative {group} → {node or 'pending'}" for group, node in resolution.selections)
        self.resolution_detail.setPlainText("\n".join(lines))
        from tmo.gui.composition_preview import render_preview
        self.composition_image.set_preview(render_preview(version))


def main():
    import os
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TMO"
    root.mkdir(parents=True,exist_ok=True)
    app = QApplication.instance() or QApplication([])
    app.setStyleSheet(STYLE)
    from tmo.gui.dispatcher import DesktopDispatcher
    store = SQLiteEventStore(root/"tmo.sqlite3")
    dispatcher = DesktopDispatcher(store, root)
    app.aboutToQuit.connect(dispatcher.close)
    window = Workspace(store, dispatcher); window.show()
    return app.exec()
