import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.v5_snapshots import BlockedReason, inspect_png, safe_path

try:
    from PySide6.QtGui import QImage, QColor
except ImportError:
    QImage = None


@unittest.skipIf(QImage is None, "PySide6 required for PNG decoding")
class ReconstructionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root/"trusted_operators.json").write_text('["test-operator"]', encoding="utf-8")
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root)
        self.service = SnapshotReconstruction(self.pipeline)
        self.target = datetime.now(timezone.utc)+timedelta(days=2)
        self.url = "https://example.org/page"
        self.png = self.root/"fixture.png"
        image = QImage(12, 8, QImage.Format_RGB32)
        image.fill(QColor("#238b85"))
        self.assertTrue(image.save(str(self.png), "PNG"))
        self.digest = hashlib.sha256(self.png.read_bytes()).hexdigest()

    def register(self):
        return self.service.registry.register(url=self.url, target=self.target.isoformat(), png=self.png,
            expected_sha256=self.digest, version="fixture-v1", operator="test-operator",
            provenance="Deterministic local test fixture", viewport=(12, 8))

    def submit(self):
        return self.pipeline.submit(self.url, self.target)

    def start(self, cid):
        self.pipeline.transition(cid, "Resolving")

    def test_complete_deterministic_and_restart(self):
        self.register()
        cid = self.submit()
        worker = ReconstructionWorker(self.pipeline, reconstruction=self.service)
        self.addCleanup(lambda: worker.close(wait=True))
        worker.poll()
        worker.pending[cid].result(timeout=10)
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED")
        folder = self.service.folder(cid)
        self.assertEqual((folder/"Reconstructed.png").read_bytes(), self.png.read_bytes())
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sha256"], self.digest)
        self.assertEqual(manifest["target_utc"], self.target.isoformat())
        self.service.verify_published(cid, manifest)
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root)
        SnapshotReconstruction(restored).recover()
        restored.recover()
        self.assertEqual(restored.state(cid), "RECONSTRUCTED")
        self.assertEqual(sum(e.event_type == "V5ArtifactVerified" for e in restored.events(cid)), 1)
        self.assertEqual(json.loads((folder/"manifest.json").read_text())["artifacts"]["Reconstructed.png"]["sha256"], self.digest)

    def test_missing_target_and_hash_block_without_image(self):
        cid = self.submit()
        self.start(cid)
        self.assertIsInstance(self.service.perform(cid), BlockedReason)
        self.pipeline.transition(cid, "Blocked", {"reason": "Missing"})
        self.register()
        self.pipeline.revalidate(cid)
        source = self.service.registry.resolve(self.url, self.target.isoformat())
        path = safe_path(self.root, source.manifest["path"])
        path.write_bytes(b"corrupt")
        self.assertIsInstance(self.service.registry.resolve(self.url, self.target.isoformat()), BlockedReason)
        self.assertFalse((self.service.folder(cid)/"Reconstructed.png").exists())

    def test_crash_after_publication_recovers_without_duplicate(self):
        self.register()
        cid = self.submit()
        self.start(cid)
        with patch.object(self.pipeline, "complete", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.service.perform(cid)
        self.assertEqual(self.pipeline.state(cid), "VERIFYING")
        self.service.recover()
        self.service.recover()
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED")
        self.assertEqual(sum(e.event_type == "V5ArtifactVerified" for e in self.pipeline.events(cid)), 1)

    def test_orphan_temporary_file_quarantined_on_recovery(self):
        self.register()
        cid = self.submit()
        self.start(cid)
        folder = self.service.folder(cid)
        temporary = folder/".Reconstructed.png-orphan.tmp"
        temporary.write_bytes(b"interrupted staging")
        self.service.recover()
        self.assertEqual(self.pipeline.state(cid), "RETRY_WAIT")
        self.assertFalse(temporary.exists())
        self.assertTrue(any(p.read_bytes() == b"interrupted staging" for p in folder.glob(".quarantine-*")))
        self.assertFalse((folder/"Reconstructed.png").exists())

    def test_unbound_image_quarantined_and_conflict_retained(self):
        self.register()
        cid = self.submit()
        self.start(cid)
        folder = self.service.folder(cid)
        (folder/"Reconstructed.png").write_bytes(self.png.read_bytes())
        self.service.recover()
        self.assertEqual(self.pipeline.state(cid), "RETRY_WAIT")
        self.assertFalse((folder/"Reconstructed.png").exists())
        self.assertTrue(list(folder.glob(".quarantine-*")))

    def test_recovery_runs_on_bounded_worker_without_blocking_poll(self):
        from threading import Event, get_ident
        self.register()
        cid = self.submit()
        self.start(cid)
        entered, release = Event(), Event()
        caller = get_ident()
        threads = []
        def slow_recovery(_):
            threads.append(get_ident())
            entered.set()
            release.wait(5)
            return False
        worker = ReconstructionWorker(self.pipeline, reconstruction=self.service)
        self.addCleanup(lambda: worker.close(wait=True))
        self.addCleanup(release.set)
        with patch.object(self.service, "recover_one", side_effect=slow_recovery):
            worker.start_recovery()
            worker.poll()
            self.assertTrue(entered.wait(3))
            worker.poll()
            self.assertNotEqual(threads[0], caller)
            self.assertEqual(len(worker.pending), 1)
            release.set()
            worker.pending[cid].result(timeout=5)

    def test_schedule_interleaving_does_not_change_job_lineage(self):
        from uuid import uuid4
        from tmo.domain.events import EventEnvelope
        self.register()
        cid = self.submit()
        self.start(cid)
        with patch.object(self.pipeline, "complete", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.service.perform(cid)
        verifying = self.pipeline.job_events(cid)[-1]
        self.assertEqual(verifying.event_type, "V5ReconstructionVerifying")
        self.pipeline.store.append(EventEnvelope(uuid4(), "V5CaptureDue", cid, 1,
            datetime.now(timezone.utc), {}, cid, idempotency_key="test:due"))
        self.service.recover()
        written = next(e for e in self.pipeline.events(cid) if e.event_type == "V5ArtifactWritten")
        self.assertEqual(written.causation_id, verifying.event_id)

    def test_storage_error_during_recovery_is_deferred(self):
        self.register()
        cid = self.submit()
        self.start(cid)
        with patch.object(self.pipeline, "complete", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.service.perform(cid)
        with patch("tmo.application.v5_reconstruction.read_bounded", side_effect=PermissionError("locked")):
            self.assertEqual(self.service.recover(), {cid})
        self.pipeline.recover(skip={cid})
        self.assertEqual(self.pipeline.state(cid), "VERIFYING")
        self.assertEqual(self.service.recover(), set())
        self.assertEqual(self.pipeline.state(cid), "RECONSTRUCTED")

    def test_gui_displays_only_committed_verified_image(self):
        from PySide6.QtWidgets import QApplication
        from tmo.gui.v5_workspace import FilesystemWorkspace
        app = QApplication.instance() or QApplication([])
        self.register()
        cid = self.submit()
        self.start(cid)
        self.service.perform(cid)
        window = FilesystemWorkspace(self.pipeline)
        self.addCleanup(window.close)
        path = self.service.folder(cid)/"Reconstructed.png"
        index = window.model.index(str(path))
        self.assertTrue(index.isValid())
        window.select_file(index)
        self.assertIsNotNone(window.image.pixmap())
        self.assertFalse(window.image.pixmap().isNull())
        path.write_bytes(b"corrupt")
        window.select_file(index)
        self.assertEqual(window.image.text(), "Integrity check failed")

    def test_untrusted_operator_and_wrong_target_blocked(self):
        with self.assertRaises(ValueError):
            self.service.registry.register(url=self.url, target=self.target.isoformat(), png=self.png,
                expected_sha256=self.digest, version="v1", operator="unknown", provenance="fixture", viewport=(12, 8))
        self.register()
        self.assertIsInstance(self.service.registry.resolve(self.url, (self.target+timedelta(seconds=1)).isoformat()), BlockedReason)
        with self.assertRaises(ValueError):
            self.register()

    def test_corrupt_published_artifact_is_not_recovered_as_success(self):
        self.register()
        cid = self.submit()
        self.start(cid)
        with patch.object(self.pipeline, "complete", side_effect=OSError("interrupted")):
            with self.assertRaises(OSError):
                self.service.perform(cid)
        (self.service.folder(cid)/"Reconstructed.png").write_bytes(b"corrupt")
        self.service.recover()
        self.assertEqual(self.pipeline.state(cid), "FAILED")
        self.assertEqual((self.service.folder(cid)/"Reconstructed.png").read_bytes(), b"corrupt")

    def test_invalid_png_and_path_rejected(self):
        with self.assertRaises(ValueError):
            inspect_png(self.png.read_bytes()[:-8])
        with self.assertRaises(ValueError):
            safe_path(self.root, "../outside.png")
        with self.assertRaises(ValueError):
            self.service.registry.register(url=self.url, target=self.target.isoformat(), png=self.png,
                expected_sha256="0"*64, version="v1", operator="operator", provenance="fixture", viewport=(12, 8))


    def test_legacy_uses_verified_target_snapshot_without_browser(self):
        self.register()
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True)
        self.start(cid)
        with patch("tmo.application.v5_observation.ObservationService.browser",
                   side_effect=AssertionError("Browser must not launch")):
            self.assertIsNone(self.service.perform(cid))
        folder = self.service.folder(cid)
        manifest = json.loads((folder/"reconstruction.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["source"]["sha256"], self.digest)
        self.assertEqual((folder/"Reconstructed.png").read_bytes(), self.png.read_bytes())
        self.service.verify_published(cid, manifest)


    def test_completion_requires_verified_published_artifact(self):
        cid = self.submit()
        self.start(cid)
        with self.assertRaises(ValueError):
            self.pipeline.complete(cid, {})
        self.pipeline.transition(cid, "Rendering")
        self.pipeline.transition(cid, "Verifying")
        with self.assertRaises((ValueError, KeyError, OSError)):
            self.pipeline.complete(cid, {})
        self.assertFalse(any(e.event_type == "V5ArtifactVerified" for e in self.pipeline.events(cid)))

    def test_legacy_carry_forward_requires_identical_source_bytes(self):
        from uuid import uuid4
        cid = self.pipeline.submit(self.url, self.target, authorize_observation=True,
                                   projection_strategy="CARRY_FORWARD_LAST_OBSERVATION")
        self.start(cid)
        operation = str(uuid4())
        self.service.source_event(cid, "SourceStarted", {
            "source_operation_id": operation, "authorized": True, "url": self.url,
            "target_utc": self.target.isoformat(), "strategy": "CARRY_FORWARD_LAST_OBSERVATION",
            "generation": 1, "attempt": 1})
        captured = self.pipeline.clock.now_utc().isoformat()
        content = self.png.read_bytes()
        completed = self.service.source_event(cid, "SourceCompleted", {
            "source_operation_id": operation, "captured_at_utc": captured,
            "sha256": self.digest, "resources": []})
        source = {"source_operation_id": operation, "source_observed_at_utc": captured,
                  "sha256": self.digest, "path": "projection/source.png",
                  "strategy": "CARRY_FORWARD_LAST_OBSERVATION", "resolved_resources": []}
        self.service.source_event(cid, "InputsResolved", {"source": source,
            "target_utc": self.target.isoformat()}, cause=completed)
        folder = self.service.folder(cid)/"projection"
        folder.mkdir(parents=True, exist_ok=True)
        (folder/"source.png").write_bytes(content)
        (folder/"projection.png").write_bytes(content)
        manifest = {"capture_id": cid, "generation": 1, "attempt": 1, "url": self.url,
            "target_utc": self.target.isoformat(), "filename": "projection/projection.png",
            "path": "projection/projection.png", "source": source, "sha256": self.digest,
            "byte_size": len(content), "width": 12, "height": 8}
        request = self.service.request(cid)
        self.service.verify_carry_forward(cid, manifest, request)
        (folder/"projection.png").write_bytes(content + b"corrupt")
        with self.assertRaises(ValueError):
            self.service.verify_carry_forward(cid, manifest, request)

if __name__ == "__main__":
    unittest.main()
