"""Read-only temporal navigator for existing v5 capture evidence."""
from datetime import datetime
import json

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QComboBox, QPlainTextEdit, QScrollArea)

from tmo.application.capture_timeline import CaptureTimeline


class TemporalNavigator(QDialog):
    def __init__(self, pipeline, capture_id, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WA_DeleteOnClose)
        self.setWindowTitle("Navegación temporal · solo lectura")
        self.resize(950, 700)
        self.timeline = CaptureTimeline(pipeline.store, pipeline.folder)
        self.capture_id = capture_id
        self.current_view = None
        self.versions = []
        self.render_timer = QTimer(self)
        self.render_timer.setSingleShot(True)
        self.render_timer.timeout.connect(self.render_visible_version)
        layout = QVBoxLayout(self)
        self.coordinate = QLabel()
        self.coordinate.setWordWrap(True)
        self.coordinate.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.coordinate)
        controls = QHBoxLayout()
        controls.addWidget(QLabel("Conocido hasta (UTC ISO)"))
        self.cutoff = QLineEdit()
        self.cutoff.setPlaceholderText("2026-12-29T20:00:00+00:00")
        controls.addWidget(self.cutoff, 1)
        seek = QPushButton("Consultar")
        seek.clicked.connect(self.seek)
        latest = QPushButton("Último estado")
        latest.clicked.connect(self.latest)
        controls.addWidget(seek)
        controls.addWidget(latest)
        layout.addLayout(controls)
        versions = QHBoxLayout()
        versions.addWidget(QLabel("Versión disponible"))
        self.version = QComboBox()
        self.version.currentIndexChanged.connect(self.show_version)
        versions.addWidget(self.version, 1)
        replay = QPushButton("Historial y dependencias")
        replay.setCheckable(True)
        versions.addWidget(replay)
        layout.addLayout(versions)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.info)
        self.image = QLabel("Sin artefacto disponible")
        self.image.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.image)
        layout.addWidget(self.scroll, 1)
        self.history = QPlainTextEdit()
        self.history.setReadOnly(True)
        self.history.setMaximumHeight(180)
        self.history.hide()
        replay.toggled.connect(self.history.setVisible)
        layout.addWidget(self.history)
        self.latest()

    def showEvent(self, event):
        super().showEvent(event)
        self.render_timer.start(0)

    def closeEvent(self, event):
        self.render_timer.stop()
        super().closeEvent(event)

    def render_visible_version(self):
        if self.isVisible():
            self.show_version(self.version.currentIndex())

    def seek(self):
        try:
            cutoff = datetime.fromisoformat(self.cutoff.text().strip().replace("Z", "+00:00"))
            self.load(cutoff)
        except (ValueError, OSError) as error:
            self.info.setText("Consulta inválida: " + str(error))

    def latest(self):
        self.cutoff.clear()
        self.load(None)

    def load(self, cutoff):
        view = self.timeline.view(self.capture_id, cutoff)
        self.current_view = view
        self.versions = view["versions"]
        self.version.blockSignals(True)
        self.version.clear()
        for v in self.versions:
            self.version.addItem(v["role"] + " | " + v["recorded_at_utc"])
        self.version.blockSignals(False)
        request = view.get("request")
        if request:
            self.coordinate.setText("Captura: " + self.capture_id + " | Objetivo UTC: " +
                request["target_utc"] + " | Interpretación: " +
                str(request.get("temporal_interpretation", request.get("projection_strategy") or "LEGACY")) + "\nFuente: " + request["url"] +
                "\nProyección: " + view["projection"] + " | Observación: " + view["observation"] +
                " | Reconciliación: " + view["reconciliation"])
        else:
            self.coordinate.setText("La solicitud todavía no constaba en ese instante.")
        self.history.setPlainText(json.dumps({k: view[k] for k in ("events", "nodes", "edges")},
                                            indent=2, ensure_ascii=False))
        self.show_version(self.version.currentIndex())

    def show_version(self, index):
        self.image.clear()
        if not 0 <= index < len(self.versions):
            self.image.setText("Sin artefacto disponible")
            self.image.resize(260, 100)
            self.info.setText("La consulta no ejecuta capturas.")
            return
        version = self.versions[index]
        try:
            path, content, dimensions = self.timeline.read_version(self.capture_id, version)
            pixmap = QPixmap()
            if not pixmap.loadFromData(content, "PNG"):
                raise ValueError("PNG no legible")
            width = max(260, self.scroll.viewport().width())
            if pixmap.width() > width:
                pixmap = pixmap.scaledToWidth(width, Qt.SmoothTransformation)
            self.image.setPixmap(pixmap)
            self.image.resize(pixmap.size())
            source = version["metadata"].get("source") or {}
            self.info.setText(version["role"] + " | Registrado: " + version["recorded_at_utc"] +
                "\nFuente observada: " + str(source.get("source_observed_at_utc") or
                                               version["metadata"].get("captured_at_utc") or "N/D") +
                " | Supuesto: " + ", ".join(source.get("assumptions", [])) +
                "\n" + str(path) + " | " + str(dimensions) + " | SHA-256: " + version["sha256"])
        except (ValueError, OSError, KeyError) as error:
            self.image.setText("Artefacto no disponible o inválido")
            self.image.resize(260, 100)
            self.info.setText(str(error))
