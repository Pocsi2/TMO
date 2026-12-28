"""Local filesystem browser for v5 capture requests."""
from datetime import datetime, timedelta
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QLockFile
from PySide6.QtGui import QImageReader, QPixmap
from PySide6.QtWidgets import (QApplication, QFileSystemModel, QTreeView, QMainWindow,
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton, QTextEdit,
    QMessageBox, QSplitter)

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class FilesystemWorkspace(QMainWindow):
    def __init__(self, pipeline, worker=None):
        super().__init__()
        self.pipeline = pipeline
        self.selected_signature = None
        self.worker = worker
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
        self.target = QLineEdit((pipeline.clock.now_utc()+timedelta(days=1)).isoformat(timespec="seconds"))
        self.target.setAccessibleName("Target timestamp with timezone")
        submit = QPushButton("Create capture")
        submit.clicked.connect(self.submit)
        form.addWidget(QLabel("URL"))
        form.addWidget(self.url, 3)
        form.addWidget(QLabel("Target"))
        form.addWidget(self.target, 2)
        form.addWidget(submit)
        layout.addLayout(form)
        self.retry_storage = QPushButton("Retry storage")
        self.retry_storage.setToolTip("Resume paused pre-claim storage attempts")
        self.retry_storage.clicked.connect(lambda: self.worker.retry_storage() if self.worker else None)
        layout.addWidget(self.retry_storage, 0, Qt.AlignLeft)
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
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Capture metadata and provenance")
        self.details.setMaximumHeight(250)
        self.image = QLabel("No verified image selected")
        self.image.setAlignment(Qt.AlignCenter)
        self.image.setMinimumSize(260, 180)
        panel.addWidget(self.details)
        panel.addWidget(self.image, 1)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)
        self.setCentralWidget(central)
        self.tree.selectionModel().currentChanged.connect(self.select_file)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(500)

    def submit(self):
        try:
            cid = self.pipeline.submit(self.url.text().strip(), datetime.fromisoformat(self.target.text().strip()))
            folder = self.pipeline.materialize(cid)
            index = self.model.index(str(folder))
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)
            self.select_file(index)
        except (ValueError, OSError) as error:
            QMessageBox.warning(self, "Capture could not be created", str(error))

    def select_file(self, index, previous=None):
        self.image.clear()
        self.image.setText("No verified image selected")
        if not index.isValid():
            return
        path = Path(self.model.filePath(index)).resolve()
        if not path.is_relative_to(self.pipeline.root / "captures"):
            return
        folder = path if path.is_dir() else path.parent
        manifest = folder / "manifest.json"
        try:
            document = json.loads(manifest.read_text(encoding="utf-8"))
            self.details.setPlainText(json.dumps(document, indent=2, ensure_ascii=False))
            if path.suffix.lower() != ".png":
                return
            entry = document.get("artifacts", {}).get(path.name)
            cid = document.get("capture_id")
            committed = any(e.event_type == "V5ArtifactVerified"
                            and e.payload.get("filename") == path.name
                            and e.payload.get("sha256") == (entry or {}).get("sha256")
                            for e in self.pipeline.events(cid)) if cid else False
            if not entry or not committed or path.stat().st_size > 32*1024*1024:
                self.image.setText("Unverified artifact")
                return
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                self.image.setText("Integrity check failed")
                return
            reader = QImageReader(str(path))
            size = reader.size()
            if not size.isValid() or size.width()*size.height() > 16_000_000 or max(size.width(), size.height()) > 8192:
                self.image.setText("Image exceeds limits")
                return
            image = reader.read()
            if image.isNull():
                self.image.setText("Invalid PNG")
                return
            self.image.setPixmap(QPixmap.fromImage(image).scaled(self.image.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation))
        except (OSError, ValueError, KeyError, TypeError):
            self.details.setPlainText("Capture metadata unavailable")

    def poll(self):
        try:
            self.pipeline.poll_schedule()
            if self.worker:
                self.worker.poll()
        except (OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("Workspace unavailable: " + type(error).__name__)
            return
        self.statusBar().clearMessage()
        if self.worker and self.worker.errors:
            self.statusBar().showMessage("Worker diagnostic: " + self.worker.errors[-1])
        index = self.tree.currentIndex()
        if index.isValid():
            path = Path(self.model.filePath(index))
            manifest = (path if path.is_dir() else path.parent) / "manifest.json"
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
        super().closeEvent(event)


def main():
    root = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TMO"
    root.mkdir(parents=True, exist_ok=True)
    app = QApplication.instance() or QApplication([])
    lock = QLockFile(str(root / "v5-workspace.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None, "TMO NEXT", "This workspace is already open.")
        return 1
    pipeline = CapturePipeline(SQLiteEventStore(root / "tmo.sqlite3"), root)
    pipeline.recover()
    worker = ReconstructionWorker(pipeline)
    window = FilesystemWorkspace(pipeline, worker)
    window.show()
    return app.exec()

