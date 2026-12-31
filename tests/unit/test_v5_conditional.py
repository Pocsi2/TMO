import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_worker import ReconstructionWorker
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_observation import ObservationService
from tmo.domain.events import EventEnvelope
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class TestClock:
    def __init__(self):
        self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.instant


class ConditionalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = TestClock()
        self.store = SQLiteEventStore(self.root/"tmo.sqlite3")
        self.pipeline = CapturePipeline(self.store, self.root, self.clock)
        self.target = self.clock.instant + timedelta(days=1)
        self.url = "https://example.org/"
        self.service = SnapshotReconstruction(self.pipeline)
        self.worker = ReconstructionWorker(self.pipeline, reconstruction=self.service)
        self.addCleanup(lambda: self.worker.close(wait=True))

    def manifest(self, cid):
        return json.loads((self.pipeline.materialize(cid)/"manifest.json").read_text(encoding="utf-8"))

    def test_A_disabled_never_resolves(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        with patch.object(self.service.registry, "resolve", side_effect=AssertionError("unexpected resolver")) as resolve:
            self.worker.poll()
            self.worker.run(cid)
            ObservationService(self.pipeline).reconcile(cid)
            resolve.assert_not_called()
        doc = self.manifest(cid)
        self.assertEqual((doc["reconstruction"], doc["observation"], doc["reconciliation"]),
                         ("NOT_REQUESTED", "SCHEDULED", "NOT_APPLICABLE"))
        self.assertIsNone(doc["reconstruction_details"]["reason_code"])
        self.assertEqual(doc["artifacts"], {})
        self.assertFalse(any(e.event_type.startswith("V5Reconstruction") for e in self.pipeline.events(cid)))

    def test_B_missing_snapshot_does_not_block_observation(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=True)
        self.worker.run(cid)
        doc = self.manifest(cid)
        self.assertEqual(doc["reconstruction"], "BLOCKED")
        self.assertEqual(doc["reconstruction_details"]["reason_code"], "SOURCE_STATE_UNAVAILABLE")
        self.assertEqual(doc["observation"], "SCHEDULED")
        self.clock.instant = self.target
        self.pipeline.poll_schedule()
        self.assertTrue(any(e.event_type == "V5CaptureDue" for e in self.pipeline.events(cid)))

    def test_C_complete_snapshot_is_published_and_verified(self):
        from PySide6.QtGui import QImage, QColor
        (self.root/"trusted_operators.json").write_text('["fixture"]', encoding="utf-8")
        image = QImage(24, 16, QImage.Format_RGB32)
        image.fill(QColor("teal"))
        png = self.root/"source.png"
        self.assertTrue(image.save(str(png), "PNG"))
        digest = hashlib.sha256(png.read_bytes()).hexdigest()
        self.service.registry.register(url=self.url, target=self.target.isoformat(), png=png,
            expected_sha256=digest, version="fixture-v1", operator="fixture",
            provenance="Deterministic test image", viewport=(24, 16))
        cid = self.pipeline.submit(self.url, self.target, request_reconstruction=True)
        self.worker.run(cid)
        folder = self.service.folder(cid)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED")
        self.assertEqual(hashlib.sha256((folder/"Reconstructed.png").read_bytes()).hexdigest(), digest)
        self.service.verify_published(cid, json.loads((folder/"reconstruction.json").read_text()))

    def test_E_legacy_events_do_not_reactivate_disabled_pipeline(self):
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True, request_reconstruction=False)
        job = self.pipeline.registered_job(cid)
        original = self.pipeline.events(cid)[0]
        legacy = EventEnvelope(uuid4(), "V5ReconstructionRequested", cid, 1, self.clock.now_utc(),
                               {"job_key": cid+":reconstruction:1", "attempt": 0}, cid,
                               original.event_id, "v5:reconstruction:1")
        self.store.append(legacy)
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        worker = ReconstructionWorker(restored, reconstruction=SnapshotReconstruction(restored))
        self.addCleanup(lambda: worker.close(wait=True))
        with patch.object(worker.reconstruction.registry, "resolve", side_effect=AssertionError("unexpected resolver")):
            worker.poll()
            worker.run(cid)
        self.assertEqual(restored.registered_job(cid), job)
        doc = self.manifest(cid)
        self.assertEqual(doc["reconciliation"], "NOT_APPLICABLE")
        self.assertEqual(doc["historical_reconstruction_events"][0]["event_id"], str(legacy.event_id))
        self.assertEqual(sum(e.event_type == "V5CaptureScheduled" for e in restored.events(cid)), 1)
        self.assertEqual(sum(e.event_type == "V5ReconstructionRequested" for e in restored.events(cid)), 1)
        restored.poll_schedule()
        self.assertEqual(restored.registered_job(cid), job)
