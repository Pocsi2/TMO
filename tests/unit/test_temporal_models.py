from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QColor, QImage
from tmo.application.pixel_decomposition import decode, png_bytes
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.pixel_reconciliation import observed_versions, compare_versions
from tmo.application.pixel_temporal_resolver import resolve_versions
from tmo.application.temporal_models import (
    TRANSFORMATION, PRESERVATION, TemporalModelError, discover_temporal_models,
    execute_temporal_model,
)


class TemporalModelTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        self.spec = {"model_id": TRANSFORMATION, "version": "1",
                     "effective_at_utc": (self.now+timedelta(hours=2)).isoformat(),
                     "rule_recorded_at_utc": self.now.isoformat(), "rule_reference": "fixture:approved-rule"}
        image = QImage(8, 6, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        for y in range(6):
            image.setPixelColor(0, y, QColor("blue"))
        self.source = png_bytes(image)

    def test_target_rule_executes_and_replays_verified_pixels(self):
        with TemporaryDirectory() as root:
            early = self.now+timedelta(hours=1)
            late = self.now+timedelta(hours=3)
            a, ea = create_pixel_projection(root, "capture", "source", early.isoformat(),
                                             self.source, self.now, self.now, self.spec)
            b, eb = create_pixel_projection(root, "capture", "source", late.isoformat(),
                                             self.source, self.now, self.now, self.spec)
            self.assertEqual(decode(a).pixelColor(0, 0), QColor("blue"))
            self.assertEqual(decode(b).pixelColor(7, 0), QColor("blue"))
            self.assertNotEqual(a, b)
            self.assertEqual(ea["temporal_model"]["operations"][0]["operation"], "REUSE")
            self.assertEqual(eb["temporal_model"]["operations"][0]["operation"], "REFLECT_X")
            self.assertEqual(eb["temporal_model"]["execution"], "EXECUTED")
            self.assertEqual(ea["assumption"], "SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET")
            self.assertEqual(eb["assumption"], "SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE")
            self.assertEqual(eb["raster"]["assumption"], eb["assumption"])
            replay, evidence = replay_pixel_projection(root, "capture", "source", late.isoformat(),
                                                       self.source, self.now.isoformat(), eb, self.spec)
            self.assertEqual(replay, b)
            self.assertEqual(evidence, eb)
            with self.assertRaises(ValueError):
                replay_pixel_projection(root, "capture", "source", late.isoformat(),
                                        self.source, self.now.isoformat(), eb)
            factual_ids = observed_versions(root, "capture", self.source, late, late, "observation")
            comparison = compare_versions(root, "capture", b, self.source, eb["selected_versions"],
                                          factual_ids, late.isoformat(), "observation", eb["temporal_model"])
            self.assertEqual(comparison["status"], "COMPARED")
            self.assertTrue(any(r["change"] == "CHANGED" for r in comparison["regions"]))
            with self.assertRaises(ValueError):
                compare_versions(root, "capture", b, self.source, eb["selected_versions"],
                                 factual_ids, late.isoformat(), "observation")

    def test_unavailable_rejected_and_disabled_never_fall_back(self):
        with TemporaryDirectory() as root:
            _, evidence = create_pixel_projection(root, "capture", "source",
                (self.now+timedelta(hours=3)).isoformat(), self.source, self.now, self.now)
            from tmo.application.pixel_temporal_resolver import read_version
            versions = [read_version(root, vid) for vid in evidence["version_ids"]]
            resolution = resolve_versions(versions, self.now+timedelta(hours=3), self.now)
            preserved = execute_temporal_model(None, resolution)
            self.assertEqual(preserved["requested"]["model_id"], PRESERVATION)
            self.assertTrue(all(op["operation"] == "REUSE" for op in preserved["operations"]))
            with self.assertRaises(TemporalModelError) as error:
                execute_temporal_model(self.spec, resolution, enabled=False)
            self.assertEqual(error.exception.state, "UNAVAILABLE")
            with self.assertRaises(TemporalModelError) as error:
                execute_temporal_model({**self.spec, "rule_recorded_at_utc":
                    (self.now+timedelta(seconds=1)).isoformat()}, resolution)
            self.assertEqual(error.exception.state, "REJECTED")
            with self.assertRaises(TemporalModelError) as error:
                execute_temporal_model({"model_id": "SCENARIO_SIMULATION_MODEL", "version": "1"}, resolution)
            self.assertEqual(error.exception.state, "UNAVAILABLE")
            self.assertTrue(any(m["availability"] == "UNAVAILABLE" for m in discover_temporal_models()))

    def test_disabled_execution_blocks_before_render(self):
        from unittest.mock import patch
        with TemporaryDirectory() as root:
            with patch("tmo.application.pixel_projection.execute_temporal_model",
                       side_effect=TemporalModelError("UNAVAILABLE", "disabled")), \
                 patch("tmo.application.pixel_projection.compose") as compositor:
                with self.assertRaises(TemporalModelError):
                    create_pixel_projection(root, "capture", "source",
                        (self.now+timedelta(hours=3)).isoformat(), self.source,
                        self.now, self.now, self.spec)
                compositor.assert_not_called()
