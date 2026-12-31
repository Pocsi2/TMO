"""Qt storage selection and integrity tests."""
import hashlib
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.gui.v5_workspace import FilesystemWorkspace
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class StorageVisibilityTests(unittest.TestCase):
    def setUp(self):
        self.app = QApplication.instance() or QApplication([])
        if os.environ.get("TMO_STORAGE_DEMO"):
            from uuid import uuid4
            self.root = (Path("work") / ("storage-fixture-" + str(uuid4()))).resolve()
            self.root.mkdir(parents=True)
        else:
            self.tmp = TemporaryDirectory()
            self.addCleanup(self.tmp.cleanup)
            self.root = Path(self.tmp.name).resolve()
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root / "tmo.sqlite3"), self.root)
        (self.root / "trusted_operators.json").write_text('["test-operator"]', encoding="utf-8")
        target = datetime.now(timezone.utc) + timedelta(days=2)
        source = self.root / "fixture.png"
        image = QImage(80, 60, QImage.Format_RGB32)
        image.fill(QColor("#238b85"))
        self.assertTrue(image.save(str(source), "PNG"))
        service = SnapshotReconstruction(self.pipeline)
        service.registry.register(url="https://example.org/page", target=target.isoformat(),
            png=source, expected_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
            version="fixture-v1", operator="test-operator", provenance="Local UI fixture", viewport=(80, 60))
        self.good = self.pipeline.submit("https://example.org/page", target)
        self.bad = self.pipeline.submit("https://example.org/missing", target)
        worker = ReconstructionWorker(self.pipeline, reconstruction=service)
        try:
            worker.run(self.good)
            worker.run(self.bad)
        finally:
            worker.close(wait=True)
        self.good_folder = self.pipeline.materialize(self.good)
        self.bad_folder = self.pipeline.materialize(self.bad)
        self.window = FilesystemWorkspace(self.pipeline)
        self.window.timer.stop()
        self.addCleanup(self.window.close)
        self.window.show()
        self.app.processEvents()

    def select(self, path):
        index = self.window.model.index(str(path))
        self.assertTrue(index.isValid())
        self.window.tree.setCurrentIndex(index)
        self.window.select_file(index)
        self.app.processEvents()

    def test_selection_paths_and_clipboard(self):
        png = self.good_folder / "Reconstructed.png"
        self.select(self.good_folder)
        self.assertIn(str(self.good_folder), self.window.storage_text.toPlainText())
        self.assertIn(str(png), self.window.storage_text.toPlainText())
        self.assertTrue(self.window.open_projection.isEnabled())
        self.select(png)
        self.assertEqual(self.window.path_choice.currentData(), str(png))
        QTest.mouseClick(self.window.copy_path, Qt.LeftButton)
        self.assertEqual(self.app.clipboard().text(), str(png))
        self.select(self.bad_folder)
        self.assertIn("No projection artifact has been materialized.", self.window.storage_text.toPlainText())
        self.assertFalse(self.window.open_projection.isEnabled())
        self.assertNotIn(str(png), self.window.storage_text.toPlainText())
        png.write_bytes(b"corrupt")
        self.select(self.good_folder)
        self.assertIn("INVALID", self.window.storage_text.toPlainText())
        self.assertFalse(self.window.open_projection.isEnabled())

    def test_failed_actions_do_not_report_success(self):
        from unittest.mock import patch
        from PySide6.QtGui import QDesktopServices
        self.select(self.good_folder)
        with patch.object(QDesktopServices, "openUrl", return_value=False):
            self.window.open_storage_path("folder")
        self.assertIn("Open failed", self.window.storage_feedback.text())
        self.window.path_choice.clear()
        self.window.copy_storage_path()
        self.assertIn("Copy failed", self.window.storage_feedback.text())
