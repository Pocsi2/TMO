import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import threading
import time
import unittest
from unittest.mock import patch
from http.server import ThreadingHTTPServer

from tmo.application.history_reader import HistoryReader
from tmo.application.v5_observation import ObservationService, ObservationWorker
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from .test_playwright_capture import _Handler, _LocalFixtureCapture


class LiveTemporalFixtureTests(unittest.TestCase):
    def test_real_browser_reconstruction_observation_reconciliation_replay(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"trusted_operators.json").write_text('["fixture-operator"]', encoding="utf-8")
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            url = f"http://127.0.0.1:{server.server_port}/"
            browser = _LocalFixtureCapture(MediaStore(root/"fixture-media"), server.server_port)
            now = datetime.now(timezone.utc)
            async def started(_):
                pass
            snapshot = asyncio.run(browser.capture("fixture", "snapshot", url,
                CaptureWindow(now-timedelta(seconds=10), now+timedelta(seconds=30)), started))
            target = datetime.now(timezone.utc)+timedelta(seconds=2)
            reconstruction = SnapshotReconstruction(pipeline)
            reconstruction.registry.register(url=url, target=target.isoformat(), png=snapshot.media_path,
                expected_sha256=snapshot.sha256, version="static-fixture-v1", operator="fixture-operator",
                provenance="Controlled immutable local HTTP fixture, captured before target",
                viewport=(1280, 800))
            cid = pipeline.submit(url, target)
            original_request = pipeline.events(cid)[0]
            pipeline.authorize_observation(cid, operator_confirmed=True)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            self.assertEqual(pipeline.events(cid)[0], original_request)
            reconstruction = SnapshotReconstruction(pipeline)
            pipeline.transition(cid, "Resolving")
            reconstruction.perform(cid)
            self.assertEqual(pipeline.state(cid), "RECONSTRUCTED")
            folder = reconstruction.folder(cid)
            original = (folder/"Reconstructed.png").read_bytes()
            self.assertFalse((folder/"Observed.png").exists())
            time.sleep(max(0, (target-datetime.now(timezone.utc)).total_seconds())+.05)
            pipeline.poll_schedule()
            calls = []
            def factory(*_):
                calls.append(1)
                return _LocalFixtureCapture(MediaStore(root/"media"), server.server_port)
            observation = ObservationService(pipeline, factory)
            worker = ObservationWorker(pipeline, observation)
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    worker.poll()
                    kinds = {event.event_type for event in pipeline.events(cid)}
                    if "V5Reconciled" in kinds:
                        break
                    time.sleep(.05)
                self.assertIn("V5Reconciled", kinds, worker.errors)
            finally:
                worker.close(wait=True)
            observation.dispatch(cid)
            observation.reconcile(cid)
            self.assertEqual(len(calls), 1)
            self.assertEqual((folder/"Reconstructed.png").read_bytes(), original)
            factual = (folder/"Observed.png").read_bytes()
            self.assertEqual((folder/"reconciled"/"v0002.png").read_bytes(), factual)
            manifest = json.loads((folder/"observation.json").read_text(encoding="utf-8"))
            self.assertEqual(hashlib.sha256(factual).hexdigest(), manifest["sha256"])
            self.assertGreaterEqual(datetime.fromisoformat(manifest["captured_at_utc"]), target)
            comparison = json.loads((folder/"reconciled"/"v0002.json").read_text(encoding="utf-8"))
            self.assertEqual(comparison["comparison"], "PIXEL_EQUAL")
            restored = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            with patch.object(observation, "browser", side_effect=AssertionError("replay launched browser")):
                events = HistoryReader(restored.store).replay(cid)
                HistoryReader(restored.store).seek(cid, target)
            self.assertEqual(sum(e.envelope.event_type == "V5Reconciled" for e in events), 1)
            self.assertEqual(sum(e.envelope.event_type == "V5CaptureClaimed" for e in events), 1)


if __name__ == "__main__":
    unittest.main()
