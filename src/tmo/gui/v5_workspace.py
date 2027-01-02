"""Local filesystem browser for v5 capture requests."""
from datetime import datetime, timedelta
import hashlib
import json
import os
import sqlite3
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QLockFile, QBuffer, QByteArray, QIODevice, QUrl
from PySide6.QtGui import QImageReader, QPixmap, QDesktopServices
from PySide6.QtWidgets import (QApplication, QFileSystemModel, QTreeView, QMainWindow,
    QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QPushButton, QTextEdit,
    QMessageBox, QSplitter, QCheckBox, QComboBox, QSpinBox, QScrollArea, QGroupBox, QPlainTextEdit, QGridLayout)

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class SelectableMetadata(QPlainTextEdit):
    """Compact, scrollable artifact metadata with full-path selection."""
    def __init__(self):
        super().__init__()
        self.setReadOnly(True)
        self.setMinimumHeight(85)
        self.setMaximumHeight(110)
        self.setAccessibleName("Artifact provenance and paths")

    def setText(self, text):
        self.setPlainText(text)

    def text(self):
        return self.toPlainText()


class FilesystemWorkspace(QMainWindow):
    def __init__(self, pipeline, worker=None, observer=None, *, external_observer=False):
        super().__init__()
        self.pipeline = pipeline
        self.selected_signature = None
        self.worker = worker
        self.observer = observer
        self.external_observer = external_observer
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
        workflow_row = QHBoxLayout()
        workflow_row.addWidget(QLabel("Operaciones"))
        self.workflow = QComboBox()
        self.workflow.setAccessibleName("Capture workflow")
        self.workflow.addItem("Proyección inmediata + observación futura", "PROJECT_AND_SCHEDULE")
        self.workflow.addItem("Solo observación futura", "SCHEDULE_ONLY")
        workflow_row.addWidget(self.workflow)
        workflow_row.addStretch()
        layout.addLayout(workflow_row)
        self.workflow_summary = QLabel()
        self.workflow_summary.setWordWrap(True)
        self.workflow_summary.setAccessibleName("Resumen de operaciones")
        layout.addWidget(self.workflow_summary)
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
        self.capture_mode.currentTextChanged.connect(self.update_workflow_summary)
        modes.addWidget(self.extended_height)
        modes.addStretch()
        layout.addLayout(modes)
        model_row = QHBoxLayout()
        model_row.addWidget(QLabel("Modelo temporal"))
        self.temporal_model = QComboBox()
        self.temporal_model.addItem("Conservar píxeles observados", "PRESERVATION_MODEL")
        self.temporal_model.addItem("Reflexión horizontal por regla explícita", "PIXEL_TRANSFORMATION_MODEL")
        self.temporal_model.addItem("Intercambio de dos regiones por regla explícita", "DECLARED_REGION_SWAP_MODEL")
        self.temporal_model.addItem("Escena causal por reglas JSON", "CAUSAL_SCENE_MODEL")
        self.temporal_model.setAccessibleName("Modelo temporal")
        model_row.addWidget(self.temporal_model)
        self.rule_reference = QLineEdit()
        self.rule_reference.setPlaceholderText("Referencia de la regla")
        self.rule_reference.setAccessibleName("Referencia de regla temporal")
        model_row.addWidget(self.rule_reference)
        self.rule_effective = QLineEdit()
        self.rule_effective.setPlaceholderText("Instante efectivo ISO con offset")
        self.rule_effective.setAccessibleName("Instante efectivo de la regla")
        model_row.addWidget(self.rule_effective)
        self.rule_recorded = QLineEdit()
        self.rule_recorded.setPlaceholderText("Registro ISO con offset (vacío = ahora)")
        self.rule_recorded.setAccessibleName("Instante de registro de la regla")
        model_row.addWidget(self.rule_recorded)
        self.rule_recorded_at = None
        self.rule_recorded.textChanged.connect(self.invalidate_rule_record)
        self.rule_reference.textChanged.connect(self.invalidate_rule_record)
        self.rule_effective.textChanged.connect(self.invalidate_rule_record)
        self.temporal_model.currentIndexChanged.connect(self.update_model_controls)
        layout.addLayout(model_row)
        self.scene_spec = QPlainTextEdit()
        self.scene_spec.setAccessibleName("Declaración JSON de escena causal")
        self.scene_spec.setPlaceholderText('JSON del modelo causal. source_index identifica una franja de la captura.')
        self.scene_spec.setMaximumHeight(105)
        self.scene_spec.hide()
        layout.addWidget(self.scene_spec)
        self.model_description = QLabel()
        self.model_description.setWordWrap(True)
        self.model_description.setAccessibleName("Significado del modelo temporal")
        layout.addWidget(self.model_description)
        self.workflow.currentIndexChanged.connect(self.update_workflow_summary)
        self.update_workflow_summary()
        self.update_model_controls()
        self.draft = QPushButton("Guardar borrador sin proyeccion")
        self.draft.clicked.connect(self.save_draft)
        layout.addWidget(self.draft)
        layout.addWidget(QLabel("La proyección inmediata aplica la regla temporal indicada en su procedencia."))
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
        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.addWidget(self.tree, 1)
        splitter.addWidget(left)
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
        self.storage = None
        storage_group = QGroupBox("Storage && Provenance")
        storage_layout = QVBoxLayout(storage_group)
        self.storage_text = QPlainTextEdit()
        self.storage_text.setReadOnly(True)
        self.storage_text.setMaximumHeight(125)
        self.storage_text.setAccessibleName("Storage paths and verification")
        storage_layout.addWidget(self.storage_text)
        self.path_choice = QComboBox()
        self.path_choice.setMinimumContentsLength(12)
        self.path_choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.path_choice.setAccessibleName("Path to copy")
        storage_layout.addWidget(self.path_choice)
        storage_actions = QGridLayout()
        self.open_root = QPushButton("Open Storage Root")
        self.open_folder = QPushButton("Open Capture Folder")
        self.open_projection = QPushButton("Open Projection Image")
        self.copy_path = QPushButton("Copy Absolute Path")
        for index, button in enumerate((self.open_root, self.open_folder, self.open_projection, self.copy_path)):
            storage_actions.addWidget(button, index // 2, index % 2)
        storage_layout.addLayout(storage_actions)
        self.storage_feedback = QLabel("")
        storage_layout.addWidget(self.storage_feedback)
        left_layout.addWidget(storage_group)
        self.temporal_navigation = QPushButton("Navegar estados temporales")
        self.temporal_navigation.setEnabled(False)
        self.temporal_navigation.clicked.connect(self.open_temporal_navigation)
        panel.addWidget(self.temporal_navigation)
        self.temporal_dialog = None
        self.open_root.clicked.connect(lambda: self.open_storage_path("root"))
        self.open_folder.clicked.connect(lambda: self.open_storage_path("folder"))
        self.open_projection.clicked.connect(lambda: self.open_storage_path("projection"))
        self.copy_path.clicked.connect(self.copy_storage_path)
        self.update_storage(None)
        self.details = QTextEdit()
        self.details.setReadOnly(True)
        self.details.setAccessibleName("Capture metadata and provenance")
        self.details.setMaximumHeight(110)
        self.details.hide()
        self.details_toggle = QPushButton("Detalles JSON")
        self.details_toggle.setCheckable(True)
        self.details_toggle.toggled.connect(self.details.setVisible)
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
        self.artifact_metadata = SelectableMetadata()
        self.artifact_metadata.setText("Sin artefacto verificado")
        panel.addWidget(self.artifact_metadata)
        panel.addWidget(self.image_scroll, 1)
        panel.addWidget(self.details_toggle)
        panel.addWidget(self.details)
        splitter.addWidget(right)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([330, 820])
        layout.addWidget(splitter, 1)
        self.setCentralWidget(central)
        self.tree.selectionModel().currentChanged.connect(self.select_file)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.poll)
        self.timer.start(500)

    def update_workflow_summary(self, *_):
        projection = self.workflow.currentData() == "PROJECT_AND_SCHEDULE"
        self.capture_mode.setEnabled(projection)
        self.temporal_model.setEnabled(projection)
        self.update_model_controls()
        self.extended_height.setEnabled(projection and self.capture_mode.currentText() == "EXTENDED_VIEWPORT")
        self.workflow_summary.setText(
            "Se abrirá la URL ahora para generar la proyección y se programará una observación futura."
            if projection else
            "Solo se programará la observación futura. No se abrirá la URL ahora ni se generará una proyección.")

    def update_model_controls(self, *_):
        from tmo.application.temporal_models import PRESERVATION, TRANSFORMATION, SWAP
        active = (self.workflow.currentData() == "PROJECT_AND_SCHEDULE"
                  and self.temporal_model.currentData() in (TRANSFORMATION, SWAP))
        descriptions = {
            PRESERVATION: "Conserva los píxeles observados en T0. No predice el contenido futuro.",
            TRANSFORMATION: "Refleja horizontalmente los píxeles cuando T alcanza la fecha efectiva de la regla.",
            SWAP: "Intercambia dos regiones adyacentes iguales cuando T alcanza la fecha efectiva de la regla.",
            "CAUSAL_SCENE_MODEL": "Evalúa reglas declaradas sobre franjas de píxeles. Las zonas sin cobertura quedan desconocidas.",
        }
        self.model_description.setText(
            descriptions.get(self.temporal_model.currentData(), "Modelo no disponible.")
            if self.workflow.currentData() == "PROJECT_AND_SCHEDULE" else
            "Solo observación futura. No se genera una proyección.")
        self.scene_spec.setVisible(self.workflow.currentData() == "PROJECT_AND_SCHEDULE"
                                   and self.temporal_model.currentData() == "CAUSAL_SCENE_MODEL")
        self.rule_reference.setEnabled(active)
        self.rule_effective.setEnabled(active)
        self.rule_recorded.setEnabled(active)
        if not active:
            self.rule_recorded_at = None

    def invalidate_rule_record(self, *_):
        self.rule_recorded_at = None

    def selected_temporal_model(self):
        from tmo.application.temporal_models import TRANSFORMATION, SWAP, validate_model_spec
        model_id = self.temporal_model.currentData()
        if model_id == "CAUSAL_SCENE_MODEL":
            try:
                spec = json.loads(self.scene_spec.toPlainText())
            except json.JSONDecodeError as error:
                raise ValueError("JSON de escena inválido") from error
            if not isinstance(spec, dict) or spec.get("model_id") != model_id:
                raise ValueError("El JSON debe declarar CAUSAL_SCENE_MODEL")
            return validate_model_spec(spec)
        if model_id not in (TRANSFORMATION, SWAP):
            return None
        recorded_at = self.rule_recorded.text().strip() or self.rule_recorded_at or self.pipeline.clock.now_utc().isoformat()
        model = validate_model_spec({
            "model_id": model_id, "version": "1",
            "rule_reference": self.rule_reference.text().strip(),
            "effective_at_utc": self.rule_effective.text().strip(),
            "rule_recorded_at_utc": recorded_at,
        })
        if datetime.fromisoformat(model["rule_recorded_at_utc"]) > self.pipeline.clock.now_utc():
            raise ValueError("La regla no puede registrarse en el futuro")
        self.rule_recorded_at = recorded_at
        return model

    def submit(self):
        """Confirm the explicitly selected operations before persisting authorization."""
        try:
            url = self.url.text().strip()
            from tmo.domain.local_time import resolve_local_target
            target, local = resolve_local_target(self.target.text(), self.pipeline.clock.now_utc())
            if not url:
                raise ValueError("Ingrese una URL")
            workflow = self.workflow.currentData()
            summary = self.workflow_summary.text()
            if workflow == "PROJECT_AND_SCHEDULE":
                summary += "\n" + self.model_description.text()
                model = self.selected_temporal_model()
                from tmo.gui.projection_transparency import preflight_text
                summary += "\n" + preflight_text(model)
                if model and model["model_id"] != "CAUSAL_SCENE_MODEL":
                    summary += "\nRegla: " + model["rule_reference"] + " · efectivo " + model["effective_at_utc"]
            answer = QMessageBox.question(self, "Confirmar operaciones",
                summary + "\nURL: " + url + "\nObjetivo: " + local["local_datetime"] +
                " (" + local["timezone"] + "), UTC " + target.isoformat() +
                ". ¿Autoriza estas operaciones y su almacenamiento local?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
            if answer != QMessageBox.Yes:
                return
            self.create_request(url, target, authorized=True, local_target=local, workflow=workflow)
        except (ValueError, OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, "No se pudo programar", str(error))

    def save_draft(self):
        try:
            from tmo.domain.local_time import resolve_local_target
            target, local = resolve_local_target(self.target.text(), self.pipeline.clock.now_utc())
            self.create_request(self.url.text().strip(), target, authorized=False, draft=True, local_target=local)
        except (ValueError, OSError, sqlite3.Error) as error:
            QMessageBox.warning(self, "No se pudo guardar el borrador", str(error))

    def require_observation_worker(self):
        if self.external_observer:
            from tmo.application.observation_supervisor import worker_ready
            if not worker_ready(self.pipeline.root):
                raise ValueError("El worker no esta disponible. Reabra TMO para recuperar la supervision.")

    def create_request(self, url, target, *, authorized, draft=False, local_target=None, workflow=None):
        if authorized:
            self.require_observation_worker()
        workflow = self.workflow.currentData() if workflow is None else workflow
        if workflow not in ("PROJECT_AND_SCHEDULE", "SCHEDULE_ONLY"):
            raise ValueError("Flujo de captura desconocido")
        reconstruction = not draft and workflow == "PROJECT_AND_SCHEDULE"
        strategy = "CARRY_FORWARD_LAST_OBSERVATION" if authorized and reconstruction else None
        mode = self.capture_mode.currentText() if reconstruction else None
        height = self.extended_height.value() if reconstruction else 2400
        model = self.selected_temporal_model() if reconstruction and authorized else None
        cid = self.pipeline.matching_submission(url, target, reconstruction, strategy, mode, height, model) if authorized else None
        if cid is None:
            cid = self.pipeline.submit(url, target, authorize_observation=authorized,
                                       request_reconstruction=reconstruction, draft=draft, projection_strategy=strategy, local_target=local_target,
                                       capture_mode=mode, extended_height=height, temporal_model=model)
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
            self.require_observation_worker()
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
                self.require_observation_worker()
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
            self.require_observation_worker()
            self.pipeline.revalidate(cid)
        except (ValueError, OSError, sqlite3.Error) as error:
            self.statusBar().showMessage("Revalidation unavailable: " + str(error))

    def update_storage(self, index):
        from tmo.infrastructure.v5_workspace import storage_view
        self.storage = None
        self.temporal_navigation.setEnabled(False)
        self.storage_feedback.clear()
        self.path_choice.clear()
        root = self.pipeline.root.resolve()
        lines = ["Storage root: " + str(root)]
        paths = [("Storage root", root)] if root.is_dir() else []
        self.open_root.setEnabled(root.is_dir())
        self.open_folder.setEnabled(False)
        self.open_projection.setEnabled(False)
        if index is not None and index.isValid():
            try:
                selected = Path(self.model.filePath(index)).resolve()
                folder = selected if selected.is_dir() else selected.parent
                captures = root / "captures"
                while folder.is_relative_to(captures) and not (folder / "request.json").is_file():
                    folder = folder.parent
                if folder.is_relative_to(captures):
                    cid = str(__import__("uuid").UUID(folder.name))
                    view = storage_view(self.pipeline, cid)
                    if view["folder"] != folder:
                        raise ValueError("Capture folder does not match persisted storage")
                    self.storage = view
                    self.temporal_navigation.setEnabled(True)
                    self.open_folder.setEnabled(folder.is_dir())
                    paths.append(("Capture folder", folder))
                    lines.extend(["Capture ID: " + cid, "Date hierarchy: " + str(view["hierarchy"]),
                                  "Capture folder: " + str(folder)])
                    manifest = view["manifest"]
                    lines.append("Manifest: " + (str(manifest) if manifest else "Unavailable"))
                    if manifest:
                        paths.append(("Manifest", manifest))
                    projection = None
                    for artifact in view["artifacts"]:
                        name, path = artifact["name"], artifact["path"]
                        is_projection = name in ("projection/projection.png", "Reconstructed.png")
                        is_observation = name in ("observation/observed.png", "Observed.png")
                        if is_projection:
                            projection = artifact
                            self.open_projection.setEnabled(bool(path and artifact["status"] == "VERIFIED"))
                            if path:
                                lines.append("Projection directory: " + str(path.parent))
                        if is_observation and path:
                            lines.append("Observation directory: " + str(path.parent))
                        if path:
                            lines.extend([name + ": " + str(path), "SHA-256: " + str(artifact["sha256"]),
                                          "Persistence: PRESENT | Verification: " + artifact["status"]])
                            paths.append((name, path))
                        else:
                            lines.append(name + ": MISSING")
                    if not projection or not projection["path"]:
                        lines.append("No projection artifact has been materialized.")
                    if not any(a["name"] in ("observation/observed.png", "Observed.png") and a["path"]
                               for a in view["artifacts"]):
                        lines.append("Observation artifact: Not materialized")
            except (OSError, ValueError, KeyError, TypeError, sqlite3.Error) as error:
                lines.append("Storage unavailable: " + str(error))
        self.storage_text.setPlainText("\n".join(lines))
        for label, path in paths:
            self.path_choice.addItem(label + " | " + str(path), str(path))
        if index is not None and index.isValid():
            selected_path = self.model.filePath(index)
            for i in range(self.path_choice.count()):
                if self.path_choice.itemData(i) == str(Path(selected_path).resolve()):
                    self.path_choice.setCurrentIndex(i)
                    break
            else:
                if self.storage:
                    for i in range(self.path_choice.count()):
                        if self.path_choice.itemData(i) == str(self.storage["folder"]):
                            self.path_choice.setCurrentIndex(i)
                            break
        self.copy_path.setEnabled(self.path_choice.count() > 0)

    def open_temporal_navigation(self):
        if not self.storage:
            return
        from tmo.gui.temporal_navigator import TemporalNavigator
        if self.temporal_dialog is not None:
            self.temporal_dialog.close()
        dialog = TemporalNavigator(self.pipeline, self.storage["capture_id"], self)
        self.temporal_dialog = dialog
        dialog.destroyed.connect(lambda: self.clear_temporal_dialog(dialog))
        dialog.show()

    def clear_temporal_dialog(self, dialog):
        if self.temporal_dialog is dialog:
            self.temporal_dialog = None

    def open_storage_path(self, kind):
        view = self.storage
        path = self.pipeline.root.resolve() if kind == "root" else None
        if view and kind == "folder":
            path = view["folder"]
        if view and kind == "projection":
            path = next((a["path"] for a in view["artifacts"]
                         if a["name"] in ("projection/projection.png", "Reconstructed.png")
                         and a["status"] == "VERIFIED"), None)
        try:
            if path is None or not (path.is_file() if kind == "projection" else path.is_dir()):
                raise OSError("Path no longer exists")
            if kind == "projection":
                from tmo.infrastructure.v5_workspace import storage_view
                current = storage_view(self.pipeline, view["capture_id"])
                if not any(a["path"] == path and a["status"] == "VERIFIED" for a in current["artifacts"]):
                    raise OSError("Projection integrity check failed")
            if not QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
                raise OSError("Windows could not open the path")
            self.storage_feedback.setText("Open requested: " + str(path))
        except (OSError, ValueError, RuntimeError, KeyError) as error:
            self.storage_feedback.setText("Open failed: " + str(error))

    def copy_storage_path(self):
        try:
            value = self.path_choice.currentData()
            if not value or not Path(value).exists():
                raise OSError("Path no longer exists")
            clipboard = QApplication.clipboard()
            clipboard.setText(value)
            if clipboard.text() != value:
                raise OSError("Clipboard did not accept the path")
            self.storage_feedback.setText("Absolute path copied")
        except (OSError, ValueError, RuntimeError) as error:
            self.storage_feedback.setText("Copy failed: " + str(error))

    def select_file(self, index, previous=None):
        self.update_storage(index)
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
            scene_summary = ""
            if (request.get("temporal_model") or {}).get("model_id") == "CAUSAL_SCENE_MODEL":
                composition_path = folder / "composition_manifest.json"
                if composition_path.is_file():
                    composition = json.loads(composition_path.read_text(encoding="utf-8"))
                    scene = composition.get("temporal_model", {}).get("scene", {})
                    scene_summary = (" | Escena: " + scene.get("scene_id", "") +
                        " | " + scene.get("status", "") + " | K: " + scene.get("known_at_utc", "") +
                        " | Regiones desconocidas: " + str(len(scene.get("unknown_regions", []))))

            self.provenance.setText("URL: " + request.get("url", "") +
                " | Objetivo UTC: " + request.get("target_utc", "") +
                " | Local: " + request.get("local_target", {}).get("local_datetime", "") +
                " " + request.get("local_target", {}).get("timezone", "") +
                "\nFuente: " + (source.get("source_observed_at_utc") or
                ("instantanea registrada" if source else "pendiente")) +
                " | Estrategia: " + (projection.get("strategy") or "sin materializar") +
                " | Supuesto: " + ", ".join(source.get("assumptions", [])))
            self.status.setText("Proyeccion: " + projection.get("status", "UNKNOWN") + scene_summary +
                                " | Observacion: " + document.get("observation", "UNKNOWN") +
                                " | Reconciliacion: " + document.get("reconciliation", "UNKNOWN"))
            blocked_diagnostic = (document.get("reconstruction_details") or {}).get("semantic_evolution_diagnostic")
            if blocked_diagnostic:
                from tmo.gui.projection_transparency import diagnostic_text
                self.provenance.setText(self.provenance.text() + "\n" + diagnostic_text(blocked_diagnostic))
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
                     "projection/projection.png": "Proyeccion temporal desde T0",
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
            composition = {}
            if filename == "projection/projection.png" and source.get("source_observed_at_utc"):
                composition = next((e.payload.get("composition", {}) for e in reversed(self.pipeline.events(cid))
                    if e.event_type == "V5ReconstructionInputsResolved" and e.payload.get("source") == source), {})
                from tmo.infrastructure.v5_snapshots import safe_path
                source_location = "fuente no disponible"
                try:
                    candidate = safe_path(folder, source["path"])
                    if hashlib.sha256(read_bounded(candidate)).hexdigest() == source["sha256"]:
                        source_location = str(candidate.resolve())
                except (OSError, ValueError, KeyError):
                    pass
                model = composition.get("temporal_model", {})
                scene = model.get("scene")
                if scene:
                    elements = scene.get("elements", [])
                    self.artifact_metadata.setText(
                        "Escena: " + str(scene.get("scene_id")) + " | " + str(scene.get("status")) +
                        " | K: " + str(scene.get("known_at_utc")) + " | T: " + str(scene.get("target_utc")) +
                        "\nModelo: " + str((model.get("effective") or {}).get("model_id")) +
                        " | Ejecucion: " + str(model.get("execution")) +
                        " | Regiones: " + str(len(elements)) +
                        " | Desconocidas: " + str(len(scene.get("unknown_regions", []))) +
                        "\nClasificaciones: " + ", ".join(str(e.get("element_id")) + "=" +
                        str(e.get("classification")) for e in elements) + "\n" + self.artifact_metadata.text() +
                        "\nFuente: " + source_location + " | SHA-256: " + str(source.get("sha256")))
                    operations = []
                else:
                    operations = model.get("operations", [])
                reused = sum(op.get("operation") == "REUSE" for op in operations)
                transformed = sum(op.get("operation") in ("REFLECT_X", "PLACE_REGION") for op in operations)
                pixel_state = model.get("pixel_state", "SIN REGISTRO")
                classification = model.get("classification", "N/D")
                if scene:
                    reused = sum(e.get("classification") == "PRESERVED" for e in elements)
                    transformed = sum(e.get("classification") in ("INFERRED", "SIMULATED") for e in elements)
                    pixel_state = scene.get("status", "UNKNOWN")
                    classification = ", ".join(sorted({e.get("classification", "UNKNOWN") for e in elements}))
                self.artifact_metadata.setText(
                    "Modelo: " + str((model.get("effective") or {}).get("model_id", "N/D")) +
                    " v" + str((model.get("effective") or {}).get("version", "N/D")) +
                    " | Ejecución: " + str(model.get("execution", "N/D")) +
                    " | Píxeles: " + str(pixel_state) +
                    " | Clasificación: " + str(classification) +
                    "\nOperaciones: " + str(reused) + " regiones conservadas, " +
                    str(transformed) + " transformadas | Verificación: SHA-256 verificado" +
                    " | Generada UTC: " + str(entry.get("reconstructed_at_utc", "N/D")) +
                    " | Conocimiento K: " + str(composition.get("known_at_utc", "N/D")) +
                    "\nEstrategia: " + str(source.get("strategy")) +
                    " | Composición: " + str(composition.get("status", "LEGACY")) +
                    " | Regiones: " + str(len(composition.get("selected_versions", []))) +
                    "\nFuente T0: " + str(source.get("source_observed_at_utc")) +
                    " | Objetivo T1: " + str(entry.get("target_utc")) +
                    " | SHA-256 fuente: " + str(source.get("sha256")) +
                    "\nArchivo fuente: " + source_location + "\n" + self.artifact_metadata.text() +
                    " | Consulte Navegar estados temporales para inspeccionar la fuente y los recursos.")
            if filename == "projection/projection.png":
                from tmo.gui.projection_transparency import diagnostic_text
                self.artifact_metadata.setText(self.artifact_metadata.text() + "\n" +
                    diagnostic_text(composition.get("semantic_evolution_diagnostic")))
            if filename == "reconciliation/reconciled.png" and entry.get("pixel_details"):
                self.artifact_metadata.setText(self.artifact_metadata.text() + "\nDiferencias: " +
                    str(entry["pixel_details"].get("changed_pixels", "N/D")) + " píxeles | Recursos: " +
                    str((entry.get("resource_comparison") or {}).get("status", "UNKNOWN")))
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
            if not self.external_observer:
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
    lock = QLockFile(str(root / "v5-gui.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(0):
        QMessageBox.warning(None, "TMO NEXT", "This workspace GUI is already open.")
        return 1
    try:
        from tmo.application.observation_supervisor import ensure_supervisor
        try:
            ensure_supervisor(root)
        except (OSError, RuntimeError, TimeoutError) as error:
            QMessageBox.warning(None, "TMO NEXT", "Observation supervisor unavailable: " + str(error))
            return 1
        pipeline = CapturePipeline(SQLiteEventStore(root / "tmo.sqlite3"), root)
        # All browser work belongs to the independently locked worker.
        # The GUI only writes requests and reads durable results.
        window = FilesystemWorkspace(pipeline, external_observer=True)
        window.show()
        return app.exec()
    finally:
        # The independent supervisor owns observation execution after GUI exit.
        lock.unlock()
