from datetime import datetime, timedelta, timezone
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QColor, QImage

from tmo.application.pixel_decomposition import decode, png_bytes
from tmo.application.pixel_projection import create_pixel_projection
from tmo.application.pixel_reconciliation import compare_versions, observed_versions, region_metrics


class PixelReconciliationTests(unittest.TestCase):
    def test_regions_bind_factual_pixels_and_observation_identity(self):
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        image = QImage(20, 20, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        source = png_bytes(image)
        image.fill(QColor("blue"))
        factual = png_bytes(image)
        with TemporaryDirectory() as root:
            projected, evidence = create_pixel_projection(root, "capture", "source-op",
                (now+timedelta(days=1)).isoformat(), source, now, now)
            later = now+timedelta(days=1)
            observed = observed_versions(root, "capture", factual, later, later, "observation")
            result = compare_versions(root, "capture", projected, factual, evidence["selected_versions"],
                                      observed, later.isoformat(), "observation")
            self.assertEqual(result["status"], "COMPARED")
            self.assertEqual([r["change"] for r in result["regions"]], ["CHANGED", "CHANGED"])
            self.assertEqual(sum(r["changed_pixels"] for r in result["regions"]), 400)
            with self.assertRaises(ValueError):
                compare_versions(root, "capture", projected, factual, evidence["selected_versions"],
                                 observed, later.isoformat(), "other")

    def test_alpha_coverage_and_displacement_are_pixel_evidence(self):
        a = QImage(64, 64, QImage.Format_RGBA8888)
        a.fill(QColor(0, 0, 0, 0))
        b = a.copy()
        a.setPixelColor(1, 1, QColor("red"))
        b.setPixelColor(2, 1, QColor("blue"))
        metrics = region_metrics(a, b)
        self.assertEqual(metrics["alpha_added_pixels"], 1)
        self.assertEqual(metrics["alpha_removed_pixels"], 1)
        self.assertEqual(metrics["changed_bounds"], [1, 1, 2, 1])
        self.assertGreater(metrics["mean_absolute_rgb_delta"], 0)
        for y in range(64):
            for x in range(64):
                a.setPixelColor(x, y, QColor((x*23+y*11) % 256, (x*y+7) % 256, (x*13+y*17) % 256))
        b.fill(QColor("black"))
        for y in range(64):
            for x in range(62):
                b.setPixelColor(x+2, y, a.pixelColor(x, y))
        self.assertEqual(region_metrics(a, b)["displacement"]["offset"], [2, 0])
