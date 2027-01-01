from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor

from tmo.application.pixel_decomposition import extract_regions, png_bytes, decode
from tmo.application.pixel_projection import render_pixel_versions
from tmo.application.pixel_temporal_resolver import persist_version, resolve_versions
from tmo.application.temporal_models import SWAP, TRANSFORMATION, TemporalModelError
from tmo.application.temporal_compositor import CompositionBlocked
from tmo.domain.pixel_regions import RegionSpec
from tmo.domain.pixel_versions import PixelRegionVersion


class CompositionBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        self.effective = self.now + timedelta(hours=1)
        image = QImage(8, 6, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        for y in range(3, 6):
            for x in range(8):
                image.setPixelColor(x, y, QColor("blue"))
        image.setPixelColor(0, 0, QColor("green"))
        self.source = png_bytes(image)
        self.spec = {"model_id": SWAP, "version": "1", "rule_reference": "fixture:swap",
                     "rule_recorded_at_utc": self.now.isoformat(),
                     "effective_at_utc": self.effective.isoformat()}

    def regions(self, specs=None, scene="scene"):
        return extract_regions(self.root, scene, self.source, self.now,
            specs or [RegionSpec(0, 0, 8, 3, 0), RegionSpec(0, 3, 8, 3, 1)],
            hashlib.sha256(self.source).hexdigest())

    def versions(self, regions):
        result = [PixelRegionVersion.create(r, self.now, None, self.now, "fixture:observed") for r in regions]
        for version in result:
            persist_version(self.root, version)
        return result

    def render(self, versions, target, spec=None):
        return render_pixel_versions(self.root, [v.version_id for v in versions],
            [v.region.region_id for v in versions], target, self.now, (8, 6), model_spec=spec or self.spec)

    def test_effective_boundary_adjacent_swap_and_immutable_source(self):
        versions = self.versions(self.regions())
        original = self.source
        for delta, color, state in [(-1, "green", "PRESERVED"), (0, "blue", "TRANSFORMED"),
                                   (1, "blue", "TRANSFORMED")]:
            output, evidence = self.render(versions, self.effective + timedelta(microseconds=delta))
            self.assertEqual(decode(output).pixelColor(0, 0), QColor(color))
            self.assertEqual(evidence["temporal_model"]["pixel_state"], state)
        self.assertEqual(self.source, original)

    def test_invalid_late_and_conflicting_rules_rejected(self):
        versions = self.versions(self.regions())
        missing = {k: v for k, v in self.spec.items() if k != "effective_at_utc"}
        for spec in [missing, {**self.spec, "effective_at_utc": "invalid"},
                     {**self.spec, "rule_recorded_at_utc": (self.now+timedelta(seconds=1)).isoformat()},
                     {**self.spec, "additional_rules": [self.spec]}]:
            with self.assertRaises(ValueError):
                self.render(versions, self.effective, spec)

    def test_swap_rejects_unequal_nonadjacent_and_masked_regions(self):
        mask = QImage(8, 3, QImage.Format_RGBA8888)
        mask.fill(QColor(255, 255, 255, 128))
        cases = [
            [RegionSpec(0, 0, 8, 2, 0), RegionSpec(0, 2, 8, 4, 1)],
            [RegionSpec(0, 0, 8, 2, 0), RegionSpec(0, 4, 8, 2, 1)],
            [RegionSpec(0, 0, 8, 3, 0, png_bytes(mask)), RegionSpec(0, 3, 8, 3, 1)],
        ]
        for index, specs in enumerate(cases):
            versions = self.versions(self.regions(specs, f"case:{index}"))
            with self.assertRaises(TemporalModelError) as caught:
                self.render(versions, self.effective)
            self.assertEqual(caught.exception.state, "REJECTED")

    def test_reflection_rejects_mask_and_corrupt_or_missing_asset(self):
        mask = QImage(8, 3, QImage.Format_RGBA8888)
        mask.fill(QColor(255, 255, 255, 128))
        versions = self.versions(self.regions([RegionSpec(0, 0, 8, 3, 0, png_bytes(mask)),
                                               RegionSpec(0, 3, 8, 3, 1)]))
        spec = {**self.spec, "model_id": TRANSFORMATION}
        with self.assertRaises(TemporalModelError):
            self.render(versions, self.effective, spec)
        path = self.root / versions[1].region.artifact_path
        data = path.read_bytes()
        path.write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            self.render(versions, self.effective)
        path.unlink()
        with self.assertRaises(FileNotFoundError):
            self.render(versions, self.effective)
        path.write_bytes(data)

    def test_post_cutoff_version_cannot_resolve(self):
        region = self.regions()[0]
        late = PixelRegionVersion.create(region, self.now, None, self.now+timedelta(seconds=1), "late")
        resolution = resolve_versions([late], self.effective, self.now, [region.region_id])
        self.assertEqual(resolution.status, "UNKNOWN")
        self.assertIn((late.version_id, "AFTER_KNOWLEDGE_CUTOFF"), resolution.decisions[0].candidates)

    def test_outside_canvas_and_duplicate_layer_order_block(self):
        first, second = self.regions()
        for bad in (replace(first, x=-1), replace(first, x=1),
                    replace(first, y=4), replace(first, layer_order=second.layer_order)):
            versions = self.versions([bad, second])
            with self.assertRaises(CompositionBlocked):
                self.render(versions, self.effective)
