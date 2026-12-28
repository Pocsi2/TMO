import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, patch

from tmo.application.v5_observation import ObservationService, ObservationWorker
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class TestClock:
    def __init__(self):
        self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.instant


class IncidentCorrectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = TestClock()
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        self.target = self.clock.instant + timedelta(seconds=150)
        self.url = "https://example.org/"

    def manifest(self, pipeline, cid):
        folder = pipeline.materialize(cid)
        return json.loads((folder/"manifest.json").read_text(encoding="utf-8"))

    def test_A_unauthorized_survives_restart_without_dispatch(self):
        cid = self.pipeline.submit(self.url, self.target)
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        self.clock.instant = self.target + timedelta(seconds=31)
        restored.poll_schedule()
        factory = Mock(side_effect=AssertionError("Browser must not launch"))
        ObservationService(restored, factory).dispatch(cid)
        worker = ObservationWorker(restored, ObservationService(restored, factory))
        self.addCleanup(lambda: worker.close(wait=True))
        worker.poll()
        self.assertIsNone(worker.future)
        factory.assert_not_called()
        doc = self.manifest(restored, cid)
        self.assertEqual(doc["observation"], "AUTHORIZATION_EXPIRED")
        self.assertEqual(doc["artifacts"], {})
        self.assertEqual(doc["reconciliation"], "NOT_READY")
        self.assertFalse(any(e.event_type == "V5CaptureDue" for e in restored.events(cid)))

    def test_B_explicit_authorization_appends_without_mutating_request(self):
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        original = self.pipeline.events(cid)[0]
        with self.assertRaises(ValueError):
            self.pipeline.authorize_observation(cid)
        self.pipeline.authorize_observation(cid, operator_confirmed=True)
        self.pipeline.authorize_observation(cid, operator_confirmed=True)
        self.assertEqual(self.pipeline.events(cid)[0], original)
        self.assertEqual(sum(e.event_type == "V5ObservationAuthorized" for e in self.pipeline.events(cid)), 1)
        doc = self.manifest(self.pipeline, cid)
        self.assertEqual(doc["observation"], "SCHEDULED")
        self.assertEqual(doc["reconstruction"], "NOT_REQUESTED")
        self.assertEqual(doc["observation_details"]["target_at_utc"], self.target.isoformat())

    def test_D_blocked_reconstruction_does_not_block_observation(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        self.addCleanup(lambda: worker.close(wait=True))
        worker.run(cid)
        doc = self.manifest(self.pipeline, cid)
        self.assertEqual(doc["reconstruction"], "BLOCKED")
        self.assertEqual(doc["reconstruction_details"]["reason_code"], "SOURCE_STATE_UNAVAILABLE")
        self.assertEqual(doc["observation"], "SCHEDULED")
        self.assertEqual(doc["artifacts"], {})
        self.clock.instant = self.target
        self.pipeline.poll_schedule()
        self.assertTrue(any(e.event_type == "V5CaptureDue" for e in self.pipeline.events(cid)))

    def test_legacy_schedule_does_not_imply_consent(self):
        from uuid import uuid4
        from tmo.domain.events import EventEnvelope
        cid = self.pipeline.submit(self.url, self.target)
        request = self.pipeline.events(cid)[0]
        legacy = EventEnvelope(uuid4(), "V5CaptureScheduled", cid, 1, self.clock.now_utc(),
                               {"target_utc": self.target.isoformat()}, cid, request.event_id, "legacy:scheduled")
        self.pipeline.store.append(legacy)
        self.assertEqual(self.manifest(self.pipeline, cid)["observation"], "AWAITING_AUTHORIZATION")
        self.clock.instant += timedelta(seconds=10)
        self.pipeline.authorize_observation(cid, operator_confirmed=True)
        doc = self.manifest(self.pipeline, cid)
        self.assertEqual(doc["observation_details"]["scheduled_at_utc"], self.clock.instant.isoformat())
        self.assertEqual(self.pipeline.events(cid)[0], request)

    def test_optional_reconstruction_can_be_requested_later(self):
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        self.assertEqual(self.pipeline.state(cid), "NOT_REQUESTED")
        self.pipeline.request_reconstruction(cid)
        self.assertEqual(self.pipeline.state(cid), "REQUESTED")
        self.assertFalse(self.pipeline.observation_authorized(cid))
        with self.assertRaises(ValueError):
            self.pipeline.request_reconstruction(cid)
        worker = ReconstructionWorker(self.pipeline, reconstruction=SnapshotReconstruction(self.pipeline))
        self.addCleanup(lambda: worker.close(wait=True))
        worker.run(cid)
        self.assertEqual(self.pipeline.state(cid), "BLOCKED")

    def test_GUI_authorization_requires_confirmation(self):
        from PySide6.QtWidgets import QApplication, QMessageBox
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=False)
        folder = self.pipeline.materialize(cid)
        window = FilesystemWorkspace(self.pipeline)
        self.addCleanup(window.close)
        index = window.model.index(str(folder))
        self.assertTrue(index.isValid())
        window.tree.setCurrentIndex(index)
        with patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            window.authorize_selected()
        self.assertFalse(self.pipeline.observation_authorized(cid))
        with patch.object(QMessageBox, "question", return_value=QMessageBox.Yes):
            window.authorize_selected()
        self.assertTrue(self.pipeline.observation_authorized(cid))
        window.select_file(index)
        self.assertIn('"SCHEDULED"', window.details.toPlainText())
