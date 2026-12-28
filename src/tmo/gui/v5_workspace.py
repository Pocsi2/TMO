"""Local filesystem browser for v5 capture requests."""
from datetime import datetime, timedelta
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QLockFile, QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import (QApplication, QFileSystemModel, QTreeView, QMainWindow,
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton, QTextEdit,
    QMessageBox, QSplitter, QCheckBox, QComboBox, QSpinBox, QScrollArea)

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class FilesystemWorkspace(QMainWindow):
    def __init__(self, pipeline, worker=None, observer=None):
        super().__init__()
        self.pipeline = pipeline
        self.selected_signature = None
        self.worker = worker
        self.observer = observer
        self.setWindowTitle("TMO NEXT · Capture workspace")
        self.resize(1150, 740)
        central = QWidget()
        layout = QVBoxLayout(central)
        title = QLabel("Capture workspace")
        title.setStyleSheet("font-size:24px; font-weight:600")
        layout.addWidget(title)
        form = QHBoxLayout()
        self.url = QLineEdit()
        self.url.setPlaceholderText("https://example.org/page")
        self.url.setAccessibleName("Capture URL")
        self.target = QLineEdit((pipeline.clock.now_utc()+timedelta(days=1)).astimezone().replace(tzinfo=None).isoformat(timespec="seconds"))
        self.target.setAccessibleName("Local target datetime or explicit UTC offset")
        self.target.setToolTip("Hora local del equipo; tambien acepta un offset explicito, por ejemplo +00:00")
        submit = QPushButton("PROGRAMAR CAPTURA")
        submit.clicked.connect(self.submit)
        form.addWidget(QLabel("URL"))
        form.addWidget(self.url, 3)
        form.addWidget(QLabel("Hora local"))
        form.addWidget(self.target, 2)
        form.addWidget(submit)
        layout.addLayout(form)
        modes = QHBoxLayout()
        modes.addWidget(QLabel("Proyeccion (observacion futura: viewport)"))
        self.capture_mode = QComboBox()
        self.capture_mode.addItems(["VIEWPORT", "FULL_PAGE", "EXTENDED_VIEWPORT"])
        self.capture_mode.setToolTip("Solo proyeccion inmediata. Observacion y reconciliacion futuras conservan el viewport configurado.")
        modes.addWidget(self.capture_mode)
        modes.addWidget(QLabel("Altura extendida (px)"))
        self.extended_height = QSpinBox()
        self.extended_height.setRange(1, 8192)
        self.extended_height.setValue(2400)
        self.extended_height.setEnabled(False)
        self.capture_mode.currentTextChanged.connect(
            lambda mode: self.extended_height.setEnabled(mode == "EXTENDED_VIEWPORT"))
        modes.addWidget(self.extended_height)
        modes.addStretch()
        layout.addLayout(modes)
        self.draft = QPushButton("Guardar borrador sin proyeccion")
        self.draft.clicked.connect(self.save_draft)
        layout.addWidget(self.draft)
        layout.addWidget(QLabel("La proyección inmediata conserva el estado observado ahora hasta el objetivo."))
        self.retry_storage = QPushButton("Retry storage")
        self.retry_storage.setToolTip("Resume paused pre-claim storage attempts")
        self.retry_storage.clicked.connect(self.retry_workers)
        actions = QHBoxLayout()
        actions.addWidget(self.retry_storage)
        self.revalidate = QPushButton("Revalidate reconstruction")
        self.revalidate.clicked.connect(self.revalidate_selected)
        actions.addWidget(self.revalidate)
        self.authorize = QPushButton("Authorize selected observation")
        self.authorize.clicked.connect(self.authorize_selected)
        actions.addWidget(self.authorize)
        self.retry_schedule = QPushButton("Reintentar programación")
        self.retry_schedule.clicked.connect(self.retry_selected_schedule)
        actions.addWidget(self.retry_schedule)
        self.cancel = QPushButton("Cancelar captura")
        self.cancel.clicked.connect(self.cancel_selected)
        actions.addWidget(self.cancel)
        actions.addStretch()
        layout.addLayout(actions)
        captures = pipeline.root / "captures"
        captures.mkdir(parents=True, exist_ok=True)
        self.model = QFileSystemModel(self)
        self.model.setReadOnly(True)
        self.model.setRootPath(str(captures))
        self.tree = QTreeView()
        self.tree.setAccessibleName("Capture files")
        self.tree.setModel(self.model)
        self.tree.setRootIndex(self.model.index(str(captures)))
        self.tree.setColumnHidden(2, True)
        splitter = QSplitter()
        splitter.addWidget(self.tree)
        right = QWidget()
        panel = QVBoxLayout(right)
        self.status = QLabel("Seleccione una captura")
        self.status.setAccessibleName("Estado de captura")
        panel.addWidget(self.status)
        self.provenance = QLabel("Seleccione una captura")
        self.provenance.setWordWrap(True)
        self.provenance.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.provenance.setAccessibleName("URL, target and projection provenance")
        panel.addWidget(self.provenance)
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Capture metadata and provenance")
        self.details.setMaximumHeight(110)
        self.artifact_label = QLabel("Ninguna imagen verificada seleccionada")
        panel.addWidget(self.artifact_label)
        self.image = QLabel("No verified image selected")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumSize(0, 0)
        self.image_scroll = QScrollArea()
        self.image_scroll.setWidget(self.image)
        self.image_scroll.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        self.image_scroll.setWidgetResizable(False)
        self.image.resize(260, 180)
        self.artifact_metadata = QLabel("Sin artefacto verificado")
        self.artifact_metadata.setWordWrap(True)
        self.artifact_metadata.setTextInteractionFlags(Qt.TextSelectableByMouse)
        panel.addWidget(self.artifact_metadata)
        panel.addWidget(self.image_scroll, 1)
        panel.addWidget(self.details)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(central)
        self.tree.selectionModel().currentChanged.connect(self.select_file)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(500)

    def submit(self):
        """Primary action requires explicit consent for the displayed URL and target."""
        try:
            url = self.url.text().strip()
            from tmo.domain.local_time import resolve_local_target
            target, local = resolve_local_target(self.target.text(), self.pipeline.clock.now_utc())
            if not url:
                raise ValueError("Ingrese una URL")
            answer = QMessageBox.question(self, "Autorizar captura futura",
                "TMO abrirá " + url + " ahora para crear una proyección y volverá a capturar en " + local["local_datetime"] + " (" + local["timezone"] + "), UTC " + target.isoformat() +
                ". ¿Autoriza ambas capturas y su almacenamiento local?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.create_request(url, target, authorized=True, local_target=local)
        except (ValueError, OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, "No se pudo programar", str(error))

    def save_draft(self):
        try:
            from tmo.domain.local_time import resolve_local_target
            target, local = resolve_local_target(self.target.text(), self.pipeline.clock.now_utc())
            self.create_request(self.url.text().strip(), target, authorized=False, draft=True, local_target=local)
        except (ValueError, OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, "No se pudo guardar el borrador", str(error))

    def create_request(self, url, target, *, authorized, draft=False, local_target=None):
        reconstruction = not draft
        strategy = "CARRY_FORWARD_LAST_OBSERVATION" if authorized and not draft else None
        mode = self.capture_mode.currentText() if reconstruction else None
        height = self.extended_height.value() if reconstruction else 2400
        cid = self.pipeline.matching_submission(url, target, reconstruction, strategy, mode, height) if authorized else None
        if cid is None:
            cid = self.pipeline.submit(url, target, authorize_observation=authorized,
                                       request_reconstruction=reconstruction, draft=draft, projection_strategy=strategy, local_target=local_target,
                                       capture_mode=mode, extended_height=height)
        elif not self.pipeline.registered_job(cid):
            self.pipeline.register_observation(cid)
        folder = self.pipeline.materialize(cid)
        index = self.model.index(str(folder))
        self.tree.setCurrentIndex(index)
        self.tree.scrollTo(index)
        self.select_file(index)
        return cid

    def selected_capture(self):
        index = self.tree.currentIndex()
        if not index.isValid():
            raise ValueError("Seleccione una captura")
        path = Path(self.model.filePath(index)).resolve()
        folder = path if path.is_dir() else path.parent
        while folder.is_relative_to(self.pipeline.root / "captures") and not (folder / "request.json").exists():
            folder = folder.parent
        cid = str(__import__("uuid").UUID(folder.name))
        events = self.pipeline.events(cid)
        if not events or self.pipeline.folder(cid, datetime.fromisoformat(
                events[0].payload["requested_at_utc"])).resolve() != folder:
            raise ValueError("Seleccione una captura")
        return cid, index

    def retry_selected_schedule(self):
        try:
            cid, index = self.selected_capture()
            self.pipeline.register_observation(cid)
            self.select_file(index)
        except (ValueError, OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("No se pudo reintentar: " + str(error))

    def cancel_selected(self):
        try:
            cid, index = self.selected_capture()
            answer = QMessageBox.question(self, "Cancelar captura", "¿Cancelar esta observación futura?",
                                          QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer == QMessageBox.Yes:
                self.pipeline.cancel_observation(cid, operator_confirmed=True)
                self.select_file(index)
        except (ValueError, OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("No se pudo cancelar: " + str(error))

    def retry_workers(self):
        if self.worker:
            self.worker.retry_storage()
        if self.observer:
            self.observer.retry_storage()

    def authorize_selected(self):
        index = self.tree.currentIndex()
        if not index.isValid():
            return
        path = Path(self.model.filePath(index)).resolve()
        folder = path if path.is_dir() else path.parent
        try:
            while folder.is_relative_to(self.pipeline.root / "captures") and not (folder / "request.json").exists():
                folder = folder.parent
            cid = str(__import__("uuid").UUID(folder.name))
            events = self.pipeline.events(cid)
            if not events or self.pipeline.folder(cid, datetime.fromisoformat(
                    events[0].payload["requested_at_utc"])).resolve() != folder:
                raise ValueError("Select a capture folder")
            request = events[0].payload
            if self.pipeline.observation_authorized(cid):
                self.statusBar().showMessage("Observation already authorized")
                return
            answer = QMessageBox.question(self, "Authorize browser observation",
                "Authorize a browser screenshot of " + request["url"] + " at " + request["target_utc"] + "?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer == QMessageBox.Yes:
                self.pipeline.authorize_observation(cid, operator_confirmed=True)
                self.select_file(index)
                self.statusBar().showMessage("Observation authorized")
        except (ValueError, OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("Authorization unavailable: " + str(error))

    def revalidate_selected(self):
        index = self.tree.currentIndex()
        if not index.isValid():
            return
        path = Path(self.model.filePath(index)).resolve()
        folder = path if path.is_dir() else path.parent
        try:
            cid = str(__import__("uuid").UUID(folder.name))
            events = self.pipeline.events(cid)
            if not events or self.pipeline.folder(cid, datetime.fromisoformat(
                    events[0].payload["requested_at_utc"])).resolve() != folder:
                raise ValueError("Select a capture folder")
            self.pipeline.revalidate(cid)
        except (ValueError, OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("Revalidation unavailable: " + str(error))

    def select_file(self, index, previous=None):
        self.image.clear()
        self.image.resize(260, 180)
        self.artifact_metadata.setText("Sin artefacto verificado")
        self.image.setText("No verified image selected")
        self.artifact_label.setText("Ninguna imagen verificada seleccionada")
        self.revalidate.setEnabled(False)
        if not index.isValid():
            return
        path = Path(self.model.filePath(index)).resolve()
        if not path.is_relative_to(self.pipeline.root / "captures"):
            return
        folder = path if path.is_dir() else path.parent
        while folder.is_relative_to(self.pipeline.root / "captures") and not (folder / "request.json").exists():
            folder = folder.parent
        manifest = folder / "manifest.json"
        try:
            document = json.loads(manifest.read_text(encoding="utf-8"))
            self.details.setPlainText(json.dumps(document, indent=2, ensure_ascii=False))
            self.revalidate.setEnabled(document.get("reconstruction") == "BLOCKED")
            projection = document.get("projection", {})
            request = document.get("request", {})
            source = projection.get("source") or {}
            self.provenance.setText("URL: " + request.get("url", "") +
                " | Objetivo UTC: " + request.get("target_utc", "") +
                " | Local: " + request.get("local_target", {}).get("local_datetime", "") +
                " " + request.get("local_target", {}).get("timezone", "") +
                "\nFuente: " + (source.get("source_observed_at_utc") or
                ("instantanea registrada" if source else "pendiente")) +
                " | Estrategia: " + (projection.get("strategy") or "sin materializar") +
                " | Supuesto: " + ", ".join(source.get("assumptions", [])))
            self.status.setText("Proyeccion: " + projection.get("status", "UNKNOWN") +
                                " | Observacion: " + document.get("observation", "UNKNOWN") +
                                " | Reconciliacion: " + document.get("reconciliation", "UNKNOWN"))
            if path == folder and projection.get("artifact_path"):
                path = folder / projection["artifact_path"]
            if path.suffix.lower() != ".png":
                return
            filename = path.relative_to(folder).as_posix()
            entry = document.get("artifacts", {}).get(filename)
            cid = document.get("capture_id")
            committed = any(e.event_type in {"V5ArtifactVerified", "V5ObservedArtifactVerified", "V5ReconciledArtifactVerified"}
                            and e.payload.get("filename") == filename
                            and e.payload.get("sha256") == (entry or {}).get("sha256")
                            for e in self.pipeline.events(cid)) if cid else False
            requests = [e for e in self.pipeline.events(cid) if e.event_type == "V5CaptureRequested"] if cid else []
            expected_folder = self.pipeline.folder(cid, datetime.fromisoformat(
                requests[0].payload["requested_at_utc"])) if requests else None
            if not entry or not committed or folder != expected_folder:
                self.image.setText("Unverified artifact")
                return
            from tmo.infrastructure.v5_snapshots import read_bounded
            content = read_bounded(path)
            if hashlib.sha256(content).hexdigest() != entry["sha256"]:
                self.image.setText("Integrity check failed")
                return
            buffer = QBuffer()
            buffer.setData(QByteArray(content))
            buffer.open(QIODevice.ReadOnly)
            reader = QImageReader(buffer, b"PNG")
            size = reader.size()
            if not size.isValid() or size.width()*size.height() > 16_000_000 or max(size.width(), size.height()) > 8192:
                self.image.setText("Image exceeds limits")
                return
            image = reader.read()
            if image.isNull():
                self.image.setText("Invalid PNG")
                return
            label = {"Reconstructed.png": "Imagen reconstruida",
                     "projection/projection.png": "Proyectada desde T0 - estado conservado",
                     "observation/observed.png": "Observada en T1",
                     "Observed.png": "Captura observada"}.get(filename, "Artefacto reconciliado")
            if document.get("reconstruction") == "NOT_REQUESTED" and filename != "Observed.png":
                label += " (historial)"
            self.artifact_label.setText(label)
            render = (entry.get("source") or {}).get("rendering") or {}
            source = entry.get("source") or {}
            viewport = source.get("viewport") or [entry.get("viewport_width"), entry.get("viewport_height")]
            self.artifact_metadata.setText(
                "Modo: " + str(render.get("capture_mode", "VIEWPORT")) +
                " | PNG: " + str(image.width()) + " x " + str(image.height()) +
                " | Viewport: " + str(viewport[0]) + " x " + str(viewport[1]) +
                " | Documento: " + str(render.get("document_scroll_height", "desconocido")) +
                " | UTC: " + str(source.get("source_observed_at_utc") or entry.get("captured_at_utc") or
                                  entry.get("reconstructed_at_utc") or entry.get("reconciled_at_utc")) +
                "\nArchivo: " + str(path) + " | SHA-256: " + entry["sha256"])
            pixmap = QPixmap.fromImage(image)
            available = self.image_scroll.viewport().width() if self.isVisible() else max(260, self.width()-350)
            if pixmap.width() > available:
                pixmap = pixmap.scaledToWidth(available, Qt.SmoothTransformation)
            self.image.setPixmap(pixmap)
            self.image.resize(pixmap.size())
        except (OSError, ValueError, KeyError, TypeError):
            self.details.setPlainText("Capture metadata unavailable")

    def poll(self):
        try:
            self.pipeline.poll_schedule()
            if self.worker:
                self.worker.poll()
            if self.observer:
                self.observer.poll()
        except (OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("Workspace unavailable: " + type(error).__name__)
            return
        self.statusBar().clearMessage()
        for worker in (self.worker, self.observer):
            if worker and worker.errors:
                self.statusBar().showMessage("Worker diagnostic: " + worker.errors[-1])
        index = self.tree.currentIndex()
        if index.isValid():
            path = Path(self.model.filePath(index))
            folder = path if path.is_dir() else path.parent
            while folder.is_relative_to(self.pipeline.root / "captures") and not (folder / "request.json").exists():
                folder = folder.parent
            manifest = folder / "manifest.json"
            try:
                signature = (str(path), manifest.stat().st_mtime_ns)
            except OSError:
                signature = (str(path), None)
            if signature != self.selected_signature:
                self.selected_signature = signature
                self.select_file(index)

    def closeEvent(self, event):
        self.timer.stop()
        if self.worker:
            self.worker.close()
        if self.observer:
            self.observer.close()
        super().closeEvent(event)


def main():
    from tmo.infrastructure.v5_workspace import workspace_root
    root = workspace_root()
    root.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    lock = QLockFile(str(root / "v5-workspace.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None, "TMO NEXT", "This workspace is already open.")
        return 1
    pipeline = CapturePipeline(SQLiteEventStore(root / "tmo.sqlite3"), root)
    from tmo.application.v5_reconstruction import SnapshotReconstruction
    reconstruction = SnapshotReconstruction(pipeline)
    worker = ReconstructionWorker(pipeline, reconstruction=reconstruction)
    worker.start_recovery()
    from tmo.application.v5_observation import ObservationWorker
    observer = ObservationWorker(pipeline)
    observer.start_recovery()
    window = FilesystemWorkspace(pipeline, worker, observer)
    window.show()
    try:
        return app.exec()
    finally:
        # Retain the workspace lock until physical execution has stopped.
        worker.close(wait=True)
        observer.close(wait=True)
        lock.unlock()

