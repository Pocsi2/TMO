from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor
from tmo.application.pixel_decomposition import png_bytes, decode
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.temporal_models import (
    PRESERVATION, TRANSFORMATION, SWAP, TemporalModelError, execute_temporal_model,
)


class TemporalExecutionContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        self.rule = {"model_id": TRANSFORMATION, "version": "1", "rule_reference": "fixture:reflect",
                     "rule_recorded_at_utc": self.now.isoformat(),
                     "effective_at_utc": (self.now + timedelta(hours=2)).isoformat()}
        self.region = NS(region_id="r", pixel_sha256="abc", x=0, y=0)
        self.resolution = NS(status="RESOLVED", target_utc=self.now + timedelta(hours=2),
                             known_at_utc=self.now, selected=[NS(region=self.region, version_id="v")],
                             decisions=[])

    def test_default_preservation_and_explicit_rule_states(self):
        preserved = execute_temporal_model(None, self.resolution)
        self.assertEqual(preserved["effective"]["model_id"], PRESERVATION)
        self.assertEqual(preserved["pixel_state"], "PRESERVED")
        self.assertEqual(preserved["region_states"][0]["state"], "PRESERVED")
        for offset, state in [(-1, "PRESERVED"), (0, "TRANSFORMED"), (1, "TRANSFORMED")]:
            self.resolution.target_utc = self.now + timedelta(hours=2, seconds=offset)
            result = execute_temporal_model(self.rule, self.resolution)
            self.assertEqual(result["pixel_state"], state)
            self.assertEqual(result["rules"][0]["applied"], offset >= 0)
            self.assertEqual(result["assumptions"], ["DECLARED_RULE_EVALUATED_AT_TARGET"])

    def test_reject_late_unknown_and_disabled_models(self):
        late = {**self.rule, "rule_recorded_at_utc": (self.now + timedelta(seconds=1)).isoformat()}
        for spec, enabled, state in [(late, True, "REJECTED"),
                ({"model_id": "UNKNOWN", "version": "1"}, True, "UNAVAILABLE"),
                (self.rule, False, "UNAVAILABLE")]:
            with self.assertRaises(TemporalModelError) as caught:
                execute_temporal_model(spec, self.resolution, enabled=enabled)
            self.assertEqual(caught.exception.state, state)

    def test_raster_and_legacy_replay_contract(self):
        image = QImage(8, 6, QImage.Format_RGBA8888)
        image.fill(QColor("white"))
        image.setPixelColor(0, 0, QColor("red"))
        source = png_bytes(image)
        target = (self.now + timedelta(hours=3)).isoformat()
        with TemporaryDirectory() as root:
            output, evidence = create_pixel_projection(root, "capture", "source", target,
                                                       source, self.now, self.now, self.rule)
            self.assertEqual(decode(output).pixelColor(7, 0), QColor("red"))
            self.assertEqual(evidence["temporal_model"]["pixel_state"], "TRANSFORMED")
            legacy = {**evidence, "temporal_model": dict(evidence["temporal_model"])}
            for key in ("execution_contract_version", "pixel_state", "region_states",
                        "unknown_regions", "assumptions", "rules"):
                legacy["temporal_model"].pop(key)
            replay, replay_evidence = replay_pixel_projection(root, "capture", "source", target,
                source, self.now.isoformat(), legacy, self.rule)
            self.assertEqual(output, replay)
            self.assertEqual(replay_evidence["temporal_model"], legacy["temporal_model"])
