"""Regression tests for knowledge-scoped pixel evidence."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QColor, QImage
from tmo.application.pixel_decomposition import extract_regions, png_bytes, split_horizontal
from tmo.application.pixel_projection import (
    create_pixel_projection, render_pixel_versions, replay_pixel_projection,
)
from tmo.application.pixel_temporal_resolver import persist_version
from tmo.domain.pixel_regions import RegionSpec
from tmo.domain.pixel_versions import PixelRegionVersion
import hashlib


class KnowledgeScopeTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.k = datetime(2026, 12, 28, 10, 5, tzinfo=timezone.utc)
        self.t = self.k + timedelta(minutes=10)
        self.source = self.image("red")
        self.later = self.image("blue")
        self.a = self.version(self.source, self.k-timedelta(minutes=5))
        self.b = self.version(self.later, self.k+timedelta(minutes=1))
        self.rid = self.a.region.region_id

    @staticmethod
    def image(color):
        image = QImage(12, 8, QImage.Format_RGBA8888)
        image.fill(QColor(color))
        return png_bytes(image)

    def version(self, image, recorded):
        observed = self.k - timedelta(minutes=5)
        region = extract_regions(self.root, "scene", image, observed,
            [RegionSpec(0, 0, 12, 8, 0)], hashlib.sha256(image).hexdigest())[0]
        version = PixelRegionVersion.create(region, observed, None, recorded, "TEST_DECLARED")
        persist_version(self.root, version)
        return version

    def render(self, versions, **kwargs):
        return render_pixel_versions(self.root, [v.version_id for v in versions],
                                     [self.rid], self.t, self.k, (12, 8), **kwargs)

    def test_post_cutoff_metadata_and_order_do_not_change_projection(self):
        first = self.render([self.a])
        second = self.render([self.b, self.a, self.a])
        self.assertEqual(first, second)
        self.assertNotIn(self.b.version_id, str(second[1]))

    def test_post_cutoff_missing_or_corrupt_pixels_do_not_block(self):
        expected = self.render([self.a])
        path = self.root / self.b.region.artifact_path
        path.write_bytes(b"corrupt")
        self.assertEqual(expected, self.render([self.a, self.b]))
        path.unlink()
        self.assertEqual(expected, self.render([self.b, self.a]))

    def test_selected_missing_and_corrupt_pixels_fail_closed(self):
        path = self.root / self.a.region.artifact_path
        path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.render([self.a, self.b])
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.render([self.a])

    def test_unknown_or_corrupt_metadata_fails_closed(self):
        path = self.root / "pixel_versions" / (self.b.version_id + ".json")
        path.write_text("{}", encoding="utf-8")
        with self.assertRaises((ValueError, KeyError, TypeError)):
            self.render([self.a, self.b])

    def test_old_and_new_projection_manifests_replay(self):
        target = self.t.isoformat()
        output, saved = create_pixel_projection(self.root, "capture", "operation", target,
            self.source, self.k-timedelta(minutes=5), self.k)
        replay, evidence = replay_pixel_projection(self.root, "capture", "operation", target,
            self.source, (self.k-timedelta(minutes=5)).isoformat(), saved)
        self.assertEqual(output, replay)
        self.assertEqual(saved, evidence)
        regions = extract_regions(self.root, "capture:scene", self.source,
            self.k-timedelta(minutes=5), split_horizontal(12, 8), hashlib.sha256(self.source).hexdigest())
        versions = [PixelRegionVersion.create(r, self.k-timedelta(minutes=5), None,
                    self.k, "OBSERVED_SOURCE_CARRY_FORWARD") for r in regions]
        for version in versions:
            persist_version(self.root, version)
        old_output, old = render_pixel_versions(self.root, [v.version_id for v in versions],
            [r.region_id for r in regions], self.t, self.k, (12, 8), scope_version=1)
        old.update(manifest_schema="pixel-composition/1", capture_id="capture",
            source_operation_id="operation", source_sha256=hashlib.sha256(self.source).hexdigest(),
            source_observed_at_utc=(self.k-timedelta(minutes=5)).isoformat())
        replay, evidence = replay_pixel_projection(self.root, "capture", "operation", target,
            self.source, (self.k-timedelta(minutes=5)).isoformat(), old)
        self.assertEqual(old_output, replay)
        self.assertEqual(old, evidence)


if __name__ == "__main__":
    unittest.main()
