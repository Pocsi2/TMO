"""Read-only temporal navigator for existing v5 capture evidence."""
from datetime import datetime
import json
import hashlib

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
                               QComboBox, QPlainTextEdit, QScrollArea, QFileDialog)

from tmo.application.capture_timeline import CaptureTimeline
from tmo.application.pixel_temporal_resolver import classification_summary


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
        self.current_image_bytes = None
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
        self.source_button = QPushButton("Fuente T0")
        self.difference_button = QPushButton("Diferencias")
        self.version_button = QPushButton("Versión")
        self.export_button = QPushButton("Exportar proyección")
        self.export_button.setEnabled(False)
        self.export_button.clicked.connect(self.export_projection)
        self.native_size = QPushButton("Tamaño real")
        self.native_size.setCheckable(True)
        self.native_size.setAccessibleName("Mostrar imagen a tamaño original")
        self.native_size.toggled.connect(self.resize_current_image)
        self.source_button.clicked.connect(lambda: self.show_auxiliary("source"))
        self.difference_button.clicked.connect(lambda: self.show_auxiliary("difference"))
        self.version_button.clicked.connect(lambda: self.show_version(self.version.currentIndex()))
        for button in (self.version_button, self.source_button, self.difference_button, self.native_size, self.export_button):
            versions.addWidget(button)
        replay = QPushButton("Historial y dependencias")
        replay.setCheckable(True)
        versions.addWidget(replay)
        layout.addLayout(versions)
        self.info = QLabel()
        self.info.setWordWrap(True)
        self.info.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.info)
        evidence_button = QPushButton("Procedencia y decisiones de recursos")
        evidence_button.setCheckable(True)
        layout.addWidget(evidence_button)
        self.evidence = QPlainTextEdit()
        self.evidence.setReadOnly(True)
        self.evidence.setMaximumHeight(150)
        self.evidence.hide()
        evidence_button.toggled.connect(self.evidence.setVisible)
        layout.addWidget(self.evidence)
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
        self.current_image_bytes = None
        self.native_size.setEnabled(False)
        self.export_button.setEnabled(False)
        self.source_button.setEnabled(False)
        self.difference_button.setEnabled(False)
        self.version_button.setEnabled(0 <= index < len(self.versions))
        self.evidence.clear()
        if not 0 <= index < len(self.versions):
            self.image.setText("Sin artefacto disponible")
            self.image.resize(260, 100)
            self.info.setText("La consulta no ejecuta capturas.")
            return
        version = self.versions[index]
        try:
            path, content, dimensions = self.timeline.read_version(self.capture_id, version)
            details = self.timeline.version_details(self.capture_id, version)
            metadata = details["metadata"]
            composition = details.get("composition") or {}
            source = metadata.get("source") or {}
            source_path = None
            if version["role"] == "PROJECTED" and source.get("path") and source.get("sha256"):
                try:
                    source_path, _, _ = self.timeline.read_auxiliary(self.capture_id, version, "source")
                    self.source_button.setEnabled(True)
                except (ValueError, OSError, KeyError):
                    pass
            if version["role"] == "RECONCILED" and metadata.get("difference_artifact"):
                try:
                    self.timeline.read_auxiliary(self.capture_id, version, "difference")
                    self.difference_button.setEnabled(True)
                except (ValueError, OSError, KeyError):
                    pass
            evidence = {"role": version["role"], "target_utc": metadata.get("target_utc"),
                        "artifact": {"path": str(path), "sha256": version["sha256"], "dimensions": list(dimensions)}}
            if source:
                evidence["source"] = {k: source.get(k) for k in
                    ("source_observed_at_utc", "source_url", "path", "sha256", "assumptions")}
            if composition:
                evidence["temporal_resolution"] = classification_summary(composition)
                evidence["temporal_model"] = composition.get("temporal_model")
                evidence["composition"] = {k: composition.get(k) for k in ("status", "strategy", "renderer_version",
                    "assumption", "temporal_coordinates", "composition_rules", "source_sha256", "projection_sha256",
                    "source_pixel_sha256", "projection_pixel_sha256", "pixel_comparison", "decisions",
                    "selected_versions", "regions")}
                if composition.get("layout"):
                    evidence["composition"]["layers"] = composition["layout"].get("layers", [])
                if source:
                    evidence["source"]["absolute_path"] = str(source_path) if source_path else None
            if version["role"] == "RECONCILED":
                evidence["reconciliation"] = {k: metadata.get(k) for k in ("pixel_details", "pixel_region_comparison", "resource_comparison",
                    "rendering_comparison", "difference_artifact", "output_policy")}
            self.evidence.setPlainText(json.dumps(evidence, indent=2, ensure_ascii=False))
            self.display_image(content)
            self.export_button.setEnabled(version["role"] == "PROJECTED")
            summary = classification_summary(composition) if composition else None
            classification_text = ""
            if summary:
                counts = summary["region_counts"]
                classification_text = ("\nRegiones KNOWN: {KNOWN} | INFERRED: {INFERRED} | UNKNOWN: {UNKNOWN}"
                    .format(**counts) if summary["classification_recorded"] else
                    "\nClasificacion temporal no registrada en este artefacto.")
            self.info.setText(version["role"] + " | Registrado: " + version["recorded_at_utc"] +
                " | Objetivo UTC: " + str(metadata.get("target_utc") or "N/D") +
                "\nFuente observada: " + str(source.get("source_observed_at_utc") or
                                               metadata.get("captured_at_utc") or "N/D") +
                " | Supuesto: " + ", ".join(source.get("assumptions", [])) +
                "\n" + str(path) + " | " + str(dimensions) + " | SHA-256: " + version["sha256"] + classification_text)
        except (ValueError, OSError, KeyError) as error:
            self.image.setText("Artefacto no disponible o inválido")
            self.image.resize(260, 100)
            self.info.setText(str(error))

    def display_image(self, content):
        self.current_image_bytes = content
        self.native_size.setEnabled(True)
        pixmap = QPixmap()
        if not pixmap.loadFromData(content, "PNG"):
            raise ValueError("PNG no legible")
        width = max(260, self.scroll.viewport().width())
        if not self.native_size.isChecked() and pixmap.width() > width:
            pixmap = pixmap.scaledToWidth(width, Qt.SmoothTransformation)
        self.image.setPixmap(pixmap)
        self.image.resize(pixmap.size())

    def resize_current_image(self, _checked):
        if self.current_image_bytes is not None:
            self.display_image(self.current_image_bytes)

    def show_auxiliary(self, kind):
        try:
            version = self.versions[self.version.currentIndex()]
            path, content, dimensions = self.timeline.read_auxiliary(self.capture_id, version, kind)
            self.display_image(content)
            self.info.setText(("Fuente T0" if kind == "source" else "Mapa de diferencias") +
                " | " + str(path) + " | " + str(dimensions) + " | SHA-256: " +
                hashlib.sha256(content).hexdigest())
        except (ValueError, OSError, KeyError) as error:
            self.current_image_bytes = None
            self.native_size.setEnabled(False)
            self.image.clear()
            self.image.setText("Artefacto no disponible o inválido")
            self.image.resize(260, 100)
            self.info.setText(str(error))

    def export_projection(self):
        index = self.version.currentIndex()
        if not 0 <= index < len(self.versions):
            return
        version = self.versions[index]
        if version["role"] != "PROJECTED":
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Exportar proyeccion", "projection.png", "PNG (*.png)")
        if not destination:
            return
        try:
            from tmo.application.projection_export import export_projection
            path = export_projection(self.timeline, self.capture_id, version, destination)
            self.info.setText("Exportado: " + str(path))
        except (OSError, ValueError) as error:
            self.info.setText("Exportacion fallida: " + str(error))
