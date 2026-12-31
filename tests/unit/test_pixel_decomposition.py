import hashlib
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor

from tmo.application.pixel_decomposition import (
    decode, extract_regions, pixel_digest, png_bytes, reconstruct_regions, split_horizontal,
)
from tmo.domain.pixel_regions import PixelRegionKind, RegionSpec


class PixelDecompositionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.time = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        image = QImage(12, 10, QImage.Format_RGBA8888)
        for y in range(image.height()):
            for x in range(image.width()):
                image.setPixelColor(x, y, QColor(x*17, y*19, 80))
        self.source = png_bytes(image)
        self.sha = hashlib.sha256(self.source).hexdigest()

    def extract(self, specs):
        return extract_regions(self.root, "source-1", self.source, self.time, specs, self.sha)

    def test_partition_round_trip_and_stable_identity(self):
        specs = split_horizontal(12, 10)
        regions = self.extract(specs)
        self.assertEqual(len(regions), 2)
        self.assertNotEqual(regions[0].region_id, regions[1].region_id)
        self.assertEqual(regions, self.extract(specs))
        for region in regions:
            self.assertEqual(region.kind, PixelRegionKind.OBSERVED)
            data = (self.root/region.artifact_path).read_bytes()
            self.assertEqual(hashlib.sha256(data).hexdigest(), region.artifact_sha256)
            self.assertEqual(pixel_digest(decode(data)), region.pixel_sha256)
        rebuilt = reconstruct_regions(self.root, regions, (12, 10))
        self.assertEqual(pixel_digest(decode(rebuilt)), pixel_digest(decode(self.source)))
        self.assertEqual((self.root/regions[0].artifact_path).read_bytes(),
                         (self.root/regions[0].artifact_path).read_bytes())

    def test_full_frame_and_overlapping_crops(self):
        full = self.extract([RegionSpec(0, 0, 12, 10, 0)])
        overlap = self.extract([RegionSpec(0, 0, 12, 10, 0), RegionSpec(2, 2, 5, 4, 1)])
        for regions in (full, overlap):
            result = reconstruct_regions(self.root, regions, (12, 10))
            self.assertEqual(pixel_digest(decode(result)), pixel_digest(decode(self.source)))

    def test_alpha_mask_is_preserved_and_applied(self):
        mask = QImage(4, 3, QImage.Format_RGBA8888)
        mask.fill(QColor(255, 255, 255, 128))
        regions = self.extract([RegionSpec(1, 1, 4, 3, 0, png_bytes(mask))])
        self.assertTrue(regions[0].mask_sha256)
        result = decode(reconstruct_regions(self.root, regions, (12, 10)))
        self.assertEqual(result.pixelColor(2, 2).alpha(), 128)
        self.assertEqual(result.pixelColor(0, 0).alpha(), 0)

    def test_translucent_source_round_trip(self):
        image = QImage(8, 6, QImage.Format_RGBA8888)
        for y in range(6):
            for x in range(8):
                image.setPixelColor(x, y, QColor(31+x*19, 17+y*23, 73, 35+x*23))
        source = png_bytes(image)
        regions = extract_regions(self.root, "alpha-source", source, self.time,
                                  split_horizontal(8, 6), hashlib.sha256(source).hexdigest())
        rebuilt = reconstruct_regions(self.root, regions, (8, 6))
        self.assertEqual(pixel_digest(decode(rebuilt)), pixel_digest(decode(source)))

    def test_all_alpha_levels_preserve_hidden_rgb(self):
        image = QImage(256, 2, QImage.Format_RGBA8888)
        for y in range(2):
            for x in range(256):
                image.setPixelColor(x, y, QColor(123, 45, 67, x))
        source = png_bytes(image)
        regions = extract_regions(self.root, "all-alpha", source, self.time,
                                  split_horizontal(256, 2), hashlib.sha256(source).hexdigest())
        rebuilt = reconstruct_regions(self.root, regions, (256, 2))
        self.assertEqual(pixel_digest(decode(rebuilt)), pixel_digest(decode(source)))
        self.assertEqual(decode(rebuilt).pixelColor(0, 0).red(), 123)

    def test_invalid_bounds_hash_and_mask_block(self):
        with self.assertRaises(ValueError):
            self.extract([RegionSpec(10, 0, 4, 2, 0)])
        with self.assertRaises(ValueError):
            extract_regions(self.root, "source-1", self.source, self.time, split_horizontal(12, 10), "0"*64)
        mask = QImage(2, 2, QImage.Format_RGBA8888)
        mask.fill(QColor("white"))
        with self.assertRaises(ValueError):
            self.extract([RegionSpec(0, 0, 4, 3, 0, png_bytes(mask))])
        with self.assertRaises(ValueError):
            self.extract([RegionSpec(0, 0, 2, 2, 0), RegionSpec(3, 3, 2, 2, 0)])

    def test_corrupt_asset_is_rejected(self):
        regions = self.extract(split_horizontal(12, 10))
        (self.root/regions[0].artifact_path).write_bytes(b"corrupt")
        with self.assertRaises(ValueError):
            reconstruct_regions(self.root, regions, (12, 10))
