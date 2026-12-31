from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtGui import QImage, QColor
from tmo.application.pixel_decomposition import png_bytes, decode
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.temporal_models import SWAP
from tmo.application.pixel_reconciliation import observed_versions, compare_versions


class DeclaredRegionSwapTests(unittest.TestCase):
    def test_declared_change_selects_target_and_replays(self):
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        image = QImage(8, 6, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        for y in range(3, 6):
            for x in range(8):
                image.setPixelColor(x, y, QColor("blue"))
        source = png_bytes(image)
        spec = {"model_id": SWAP, "version": "1", "rule_reference": "fixture:scheduled-swap",
                "rule_recorded_at_utc": now.isoformat(),
                "effective_at_utc": (now+timedelta(hours=2)).isoformat()}
        with TemporaryDirectory() as root:
            early = (now+timedelta(hours=1)).isoformat()
            late = (now+timedelta(hours=3)).isoformat()
            before, _ = create_pixel_projection(root, "capture", "source", early, source, now, now, spec)
            after, evidence = create_pixel_projection(root, "capture", "source", late, source, now, now, spec)
            self.assertEqual(decode(before).pixelColor(0, 0), QColor("red"))
            self.assertEqual(decode(after).pixelColor(0, 0), QColor("blue"))
            self.assertTrue(all(op["operation"] == "PLACE_REGION" for op in evidence["temporal_model"]["operations"]))
            replay, _ = replay_pixel_projection(root, "capture", "source", late, source, now.isoformat(), evidence, spec)
            self.assertEqual(after, replay)
            ids = observed_versions(root, "capture", source, now, now, "observation")
            result = compare_versions(root, "capture", after, source, evidence["selected_versions"], ids,
                                      now.isoformat(), "observation", evidence["temporal_model"])
            self.assertEqual(result["status"], "COMPARED")

    def test_rule_recorded_after_cutoff_is_rejected(self):
        from tmo.application.temporal_models import execute_temporal_model, TemporalModelError
        from types import SimpleNamespace
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        spec = {"model_id": SWAP, "version": "1", "rule_reference": "fixture:late",
                "rule_recorded_at_utc": (now+timedelta(seconds=1)).isoformat(),
                "effective_at_utc": (now+timedelta(hours=2)).isoformat()}
        with self.assertRaises(TemporalModelError):
            execute_temporal_model(spec, SimpleNamespace(status="RESOLVED", known_at_utc=now))

    def test_horizontal_adjacent_regions_are_supported(self):
        from types import SimpleNamespace as NS
        from tmo.application.temporal_models import execute_temporal_model
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        regions = [NS(region_id=str(x), pixel_sha256=str(x), x=x, y=0, width=4, height=3,
                      mask_path=None) for x in (0, 4)]
        resolution = NS(status="RESOLVED", target_utc=now+timedelta(hours=2), known_at_utc=now,
                        selected=[NS(region=r, version_id=r.region_id) for r in regions],
                        decisions=[])
        spec = {"model_id": SWAP, "version": "1", "rule_reference": "fixture:horizontal",
                "rule_recorded_at_utc": now.isoformat(), "effective_at_utc": now.isoformat()}
        operations = execute_temporal_model(spec, resolution)["operations"]
        self.assertEqual([op["x"] for op in operations], [4, 0])
