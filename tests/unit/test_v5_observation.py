from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from tmo.application.v5_observation import ObservationService, ObservationWorker
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class TestClock:
    def __init__(self):
        self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.instant


class ObservationLifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = TestClock()
        self.pipeline = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        self.factory = Mock(side_effect=AssertionError("Unexpected browser execution"))
        self.service = ObservationService(self.pipeline, self.factory)

    def create_due(self, authorized=False):
        target = self.clock.instant + timedelta(seconds=150)
        cid = self.pipeline.submit("https://example.org/", target, authorize_observation=authorized)
        self.clock.instant = target
        self.pipeline.poll_schedule()
        return cid

    def test_no_authorization_never_launches(self):
        cid = self.create_due()
        self.service.dispatch(cid)
        self.service.dispatch(cid)
        self.factory.assert_not_called()
        self.assertIsNone(self.service.latest(cid, "V5CaptureDue", "V5CaptureClaimed"))
        folder = self.service.folder(cid)
        import json
        manifest = json.loads((folder/"manifest.json").read_text())
        self.assertEqual(manifest["observation"], "AUTHORIZATION_EXPIRED")
        self.assertEqual(manifest["artifacts"], {})
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        self.assertFalse(restored.observation_authorized(cid))
        with self.assertRaises(ValueError):
            restored.authorize_observation(cid, operator_confirmed=True)

    def test_claim_restart_uncertain_no_repeat(self):
        cid = self.create_due(True)
        due = self.service.latest(cid, "V5CaptureDue")
        self.service.append(cid, "V5CaptureClaimed", {"target_utc": self.clock.instant.isoformat()},
                            due, "v5:observation:claim")
        restored = CapturePipeline(SQLiteEventStore(self.root/"tmo.sqlite3"), self.root, self.clock)
        service = ObservationService(restored, self.factory)
        service.dispatch(cid, recover=True)
        service.dispatch(cid, recover=True)
        self.factory.assert_not_called()
        self.assertIsNotNone(service.latest(cid, "V5ObservationUncertain"))
        self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in restored.events(cid)), 1)

    def test_missed_window_does_not_reschedule(self):
        cid = self.create_due(True)
        original = self.service.request(cid).payload["target_utc"]
        self.clock.instant += timedelta(seconds=31)
        self.pipeline.poll_schedule()
        self.service.dispatch(cid)
        self.factory.assert_not_called()
        self.assertIsNotNone(self.service.latest(cid, "V5CaptureMissed"))
        self.assertEqual(self.service.request(cid).payload["target_utc"], original)

    def test_no_dispatch_before_target(self):
        target = self.clock.instant+timedelta(seconds=30)
        cid = self.pipeline.submit("https://example.org/", target, authorize_observation=True)
        self.clock.instant = target-timedelta(seconds=1)
        self.pipeline.poll_schedule()
        self.service.dispatch(cid)
        self.factory.assert_not_called()
        self.assertIsNone(self.service.latest(cid, "V5CaptureClaimed"))

    def test_observation_error_after_start_is_uncertain(self):
        class Interrupted:
            async def capture(inner, cid, attempt, url, window, started):
                await started(self.clock.now_utc())
                raise OSError("interrupted")
        cid = self.create_due(True)
        service = ObservationService(self.pipeline, lambda *_: Interrupted())
        service.dispatch(cid)
        service.dispatch(cid)
        self.assertIsNotNone(service.latest(cid, "V5ObservationUncertain"))
        self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in self.pipeline.events(cid)), 1)

    def test_reconciliation_failure_preserves_both_originals(self):
        from PySide6.QtGui import QImage, QColor
        from tmo.domain.observation import ObservationArtifact
        from uuid import uuid4
        import hashlib
        import json
        from tmo.application.v5_reconstruction import SnapshotReconstruction
        root = self.root
        (root/"trusted_operators.json").write_text('["fixture"]')
        image = QImage(8, 8, QImage.Format_RGB32)
        image.fill(QColor("red"))
        source = root/"source.png"
        image.save(str(source))
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        target = self.clock.now_utc()+timedelta(seconds=30)
        reconstruction = SnapshotReconstruction(self.pipeline)
        reconstruction.registry.register(url="https://example.org/", target=target.isoformat(), png=source,
            expected_sha256=digest, version="v1", operator="fixture", provenance="test", viewport=(8, 8))
        cid = self.pipeline.submit("https://example.org/", target, authorize_observation=True)
        self.pipeline.transition(cid, "Resolving")
        reconstruction.perform(cid)
        class Browser:
            async def capture(inner, capture_id, attempt, url, window, started):
                now = self.clock.now_utc()
                await started(now)
                return ObservationArtifact(uuid4(), capture_id, attempt, url, url, now, now, now,
                    "test-browser", 8, 8, 8, 8, "PNG", source.stat().st_size, digest, str(source))
        self.clock.instant = target
        self.pipeline.poll_schedule()
        service = ObservationService(self.pipeline, lambda *_: Browser())
        service.dispatch(cid)
        folder = service.folder(cid)
        original = (folder/"Reconstructed.png").read_bytes()
        (folder/"Observed.png").write_bytes(b"corrupted evidence")
        service.reconcile(cid)
        self.assertIsNotNone(service.latest(cid, "V5ReconciliationFailed"))
        self.assertIsNone(service.latest(cid, "V5Reconciled"))
        self.assertEqual((folder/"Reconstructed.png").read_bytes(), original)
        self.assertEqual((folder/"Observed.png").read_bytes(), b"corrupted evidence")
        self.assertFalse((folder/"reconciled"/"v0002.png").exists())

    def test_preclaim_worker_failure_remains_bounded(self):
        from unittest.mock import patch
        cid = self.create_due(True)
        worker = ObservationWorker(self.pipeline, self.service)
        self.addCleanup(lambda: worker.pool.shutdown(wait=True))
        with patch.object(self.service, "dispatch", side_effect=OSError("storage")) as dispatch:
            for attempt in range(3):
                worker.poll()
                with self.assertRaises(OSError):
                    worker.future.result(timeout=5)
                worker.poll()
                self.assertNotIn(cid, worker.repairs)
                count, _ = worker.backoff[cid]
                self.assertEqual(count, attempt+1)
                if attempt < 2:
                    worker.backoff[cid] = (count, 0)
            for _ in range(5):
                worker.poll()
            self.assertEqual(dispatch.call_count, 3)

    def test_post_commit_metadata_failure_never_changes_terminal_outcome(self):
        from unittest.mock import patch
        from tmo.domain.observation import ObservationArtifact
        from uuid import uuid4
        cid = self.create_due(True)
        class Browser:
            async def capture(inner, capture_id, attempt, url, window, started):
                from PySide6.QtGui import QImage, QColor
                from tmo.infrastructure.media_store import MediaStore
                import hashlib
                image = QImage(8, 8, QImage.Format_RGB32)
                image.fill(QColor("red"))
                path = self.root/"fixture.png"
                image.save(str(path))
                content = path.read_bytes()
                now = self.clock.now_utc()
                await started(now)
                return ObservationArtifact(uuid4(), capture_id, attempt, url, url, now, now, now,
                    "test-browser", 8, 8, 8, 8, "PNG", len(content), hashlib.sha256(content).hexdigest(), str(path))
        service = ObservationService(self.pipeline, lambda *_: Browser())
        original = self.pipeline.materialize
        def fail_after_complete(capture_id):
            if service.latest(capture_id, "V5ObservationCompleted"):
                raise OSError("metadata locked")
            return original(capture_id)
        with patch.object(self.pipeline, "materialize", side_effect=fail_after_complete):
            with self.assertRaises(OSError):
                service.dispatch(cid)
        self.assertIsNotNone(service.latest(cid, "V5ObservationCompleted"))
        self.assertIsNone(service.latest(cid, "V5ObservationUncertain", "V5ObservationFailed"))

    def test_crash_between_fence_and_claim_closes_uncertain(self):
        from unittest.mock import patch
        cid = self.create_due(True)
        original = self.pipeline.store.append
        def fail(event, *args, **kwargs):
            if event.event_type == "V5CaptureClaimed":
                raise OSError("interrupted")
            return original(event, *args, **kwargs)
        with patch.object(self.pipeline.store, "append", side_effect=fail):
            with self.assertRaises(OSError):
                self.service.dispatch(cid)
        self.service.dispatch(cid, recover=True)
        self.assertEqual(self.service.fence.inspect(cid)["state"], "UNCERTAIN")
        self.assertIsNotNone(self.service.latest(cid, "V5ObservationUncertain"))
        self.factory.assert_not_called()
        self.assertTrue(any(e.envelope.event_type == "AccessAttemptReleased"
                            for e in self.pipeline.store.list_events()))

    def test_concurrent_dispatch_does_not_recover_active_capture(self):
        from threading import Event, Thread
        entered, release = Event(), Event()
        class Slow:
            async def capture(inner, cid, attempt, url, window, started):
                await started(self.clock.now_utc())
                entered.set()
                release.wait(5)
                raise OSError("interrupted")
        cid = self.create_due(True)
        service = ObservationService(self.pipeline, lambda *_: Slow())
        thread = Thread(target=service.dispatch, args=(cid,))
        thread.start()
        self.addCleanup(release.set)
        self.assertTrue(entered.wait(3))
        service.dispatch(cid, recover=True)
        self.assertIsNone(service.latest(cid, "V5ObservationUncertain"))
        release.set()
        thread.join(5)
        self.assertFalse(thread.is_alive())
        self.assertIsNotNone(service.latest(cid, "V5ObservationUncertain"))

    def test_recovery_rejects_manifest_without_started_event(self):
        import json
        from uuid import uuid4
        cid = self.create_due(True)
        due = self.service.latest(cid, "V5CaptureDue")
        claim = self.service.append(cid, "V5CaptureClaimed", {"attempt_id": "attempt"}, due, "v5:observation:claim")
        folder = self.service.folder(cid)
        (folder/"Observed.png").write_bytes(b"fabricated")
        (folder/"observation.json").write_text(json.dumps({"capture_id": cid, "claim_id": str(claim.event_id),
            "attempt_id": "attempt"}))
        self.service.dispatch(cid, recover=True)
        self.assertIsNotNone(self.service.latest(cid, "V5ObservationUncertain"))
        self.assertIsNone(self.service.latest(cid, "V5ObservationCompleted"))

    def test_restart_queues_no_duplicate_browser(self):
        cid = self.create_due(True)
        due = self.service.latest(cid, "V5CaptureDue")
        self.service.append(cid, "V5CaptureClaimed", {}, due, "v5:observation:claim")
        worker = ObservationWorker(self.pipeline, self.service)
        self.addCleanup(lambda: worker.pool.shutdown(wait=True))
        worker.start_recovery()
        worker.poll()
        worker.future.result(timeout=5)
        worker.poll()
        self.factory.assert_not_called()
        self.assertIsNotNone(self.service.latest(cid, "V5ObservationUncertain"))


if __name__ == "__main__":
    unittest.main()

class BrowserContentionLifecycleTests(unittest.TestCase):
    def test_contention_records_failure_without_duplicate_capture(self):
        from unittest.mock import patch
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            clock = TestClock()
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            target = clock.now_utc() + timedelta(seconds=60)
            cid = pipeline.submit("https://example.org/", target, authorize_observation=True,
                                  request_reconstruction=False)
            original = pipeline.events(cid)[0].payload.copy()
            clock.instant = target
            pipeline.poll_schedule()
            browser = Mock()
            factory = Mock(return_value=browser)
            service = ObservationService(pipeline, factory)
            with patch("tmo.application.browser_execution.browser_execution_lock") as lock:
                lock.acquire.return_value = False
                service.dispatch(cid)
                service.dispatch(cid, recover=True)
            factory.assert_called_once()
            browser.capture.assert_not_called()
            history = pipeline.events(cid)
            self.assertEqual(sum(e.event_type == "V5CaptureClaimed" for e in history), 1)
            self.assertTrue(any(e.event_type == "V5ObservationFailed" for e in history))
            self.assertFalse(any(e.event_type == "V5ObservationCompleted" for e in history))
            self.assertEqual(history[0].payload, original)

    def test_worker_shutdown_and_restart_preserve_pending_job(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            clock = TestClock()
            def reopen():
                return CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            pipeline = reopen()
            target = clock.now_utc() + timedelta(hours=1)
            cid = pipeline.submit("https://example.org/", target, authorize_observation=True,
                                  request_reconstruction=False)
            job = pipeline.registered_job(cid).event_id
            worker = ObservationWorker(pipeline)
            worker.start_recovery()
            worker.poll()
            worker.close(wait=True)
            restored = reopen()
            self.assertEqual(restored.registered_job(cid).event_id, job)
            self.assertEqual(restored.events(cid)[0].payload["target_utc"], target.isoformat())
            self.assertFalse(any(e.event_type == "V5CaptureClaimed" for e in restored.events(cid)))
            worker = ObservationWorker(restored)
            worker.start_recovery()
            worker.poll()
            worker.close(wait=True)
