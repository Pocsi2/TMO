"""Temporal contract tests. The clock is test-only; no browser is simulated."""
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class TestClock:
    def __init__(self):
        self.instant = datetime(2030, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.instant


class TemporalHorizonTests(unittest.TestCase):
    def test_immediate_verified_reconstruction_at_all_horizons(self):
        horizons = [0, 30, 150, 210, 3600, 43200, 86400, 259200, 432000, 604800]
        for seconds in horizons:
            with self.subTest(seconds=seconds), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root/"trusted_operators.json").write_text('["fixture"]')
                image = QImage(16, 12, QImage.Format_RGB32)
                image.fill(QColor("#357ac2"))
                png = root/"source.png"
                image.save(str(png), "PNG")
                digest = hashlib.sha256(png.read_bytes()).hexdigest()
                clock = TestClock()
                t0 = clock.now_utc()
                target = t0+timedelta(seconds=seconds)
                pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
                service = SnapshotReconstruction(pipeline)
                service.registry.register(url="https://example.org/", target=target.isoformat(), png=png,
                    expected_sha256=digest, version="v1", operator="fixture",
                    provenance="Deterministic test source", viewport=(16, 12))
                cid = pipeline.submit("https://example.org/", target, authorize_observation=True)
                pipeline.transition(cid, "Resolving")
                service.perform(cid)
                self.assertEqual(clock.now_utc(), t0)
                self.assertEqual(pipeline.state(cid), "RECONSTRUCTED")
                self.assertEqual((service.folder(cid)/"Reconstructed.png").read_bytes(), png.read_bytes())
                self.assertFalse((service.folder(cid)/"Observed.png").exists())
                self.assertEqual(pipeline.events(cid)[0].payload["target_utc"], target.isoformat())
                if seconds:
                    pipeline.poll_schedule()
                    self.assertFalse(any(e.event_type == "V5CaptureDue" for e in pipeline.events(cid)))
                clock.instant = target
                pipeline.poll_schedule()
                self.assertEqual(sum(e.event_type == "V5CaptureDue" for e in pipeline.events(cid)), 1)

    def test_different_verified_inputs_change_output(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"trusted_operators.json").write_text('["fixture"]')
            clock = TestClock()
            target = clock.now_utc()+timedelta(days=7)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root, clock)
            service = SnapshotReconstruction(pipeline)
            outputs = []
            for index, color in enumerate(("red", "blue")):
                png = root/f"source{index}.png"
                image = QImage(10, 10, QImage.Format_RGB32)
                image.fill(QColor(color))
                image.save(str(png), "PNG")
                url = f"https://example.org/{index}"
                service.registry.register(url=url, target=target.isoformat(), png=png,
                    expected_sha256=hashlib.sha256(png.read_bytes()).hexdigest(), version="v1",
                    operator="fixture", provenance="Controlled color fixture", viewport=(10, 10))
                cid = pipeline.submit(url, target)
                pipeline.transition(cid, "Resolving")
                service.perform(cid)
                outputs.append((service.folder(cid)/"Reconstructed.png").read_bytes())
            self.assertNotEqual(outputs[0], outputs[1])
            repeat = pipeline.submit("https://example.org/1", target)
            pipeline.transition(repeat, "Resolving")
            service.perform(repeat)
            self.assertEqual((service.folder(repeat)/"Reconstructed.png").read_bytes(), outputs[1])
