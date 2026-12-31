from dataclasses import replace
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtGui import QImage, QColor

from tmo.application.pixel_decomposition import extract_regions, png_bytes
from tmo.application.pixel_temporal_resolver import persist_version, read_version, resolve_versions
from tmo.application.pixel_projection import render_pixel_versions
from tmo.domain.pixel_regions import RegionSpec
from tmo.domain.pixel_versions import PixelRegionVersion


class PixelTemporalResolverTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        self.switch = self.now + timedelta(hours=1)

    def region(self, color, observed=None):
        image = QImage(8, 8, QImage.Format_RGBA8888)
        image.fill(QColor(color))
        data = png_bytes(image)
        return extract_regions(self.root, "logical-scene", data, observed or self.now,
                               [RegionSpec(0, 0, 8, 8, 0)], hashlib.sha256(data).hexdigest())[0]

    def versions(self):
        red = PixelRegionVersion.create(self.region("red"), self.now, self.switch, self.now,
                                        "fixture: observed red asset valid until switch")
        blue = PixelRegionVersion.create(self.region("blue"), self.switch, None, self.now,
                                         "fixture: observed blue asset valid from switch")
        return red, blue

    def test_target_selects_observed_version_and_changes_render(self):
        red, blue = self.versions()
        self.assertEqual(red.region.region_id, blue.region.region_id)
        for version in (red, blue):
            persist_version(self.root, version)
        versions = [read_version(self.root, v.version_id) for v in (blue, red)]
        early = resolve_versions(versions, self.switch-timedelta(seconds=1), self.now)
        late = resolve_versions(versions, self.switch, self.now)
        self.assertEqual(early.selected[0].version_id, red.version_id)
        self.assertEqual(late.selected[0].version_id, blue.version_id)

        def render(selection):
            return render_pixel_versions(self.root, [red.version_id, blue.version_id],
                [red.region.region_id], selection.target_utc, self.now, (8, 8))[0]

        a, b = render(early), render(late)
        self.assertNotEqual(QImage.fromData(a, "PNG").pixelColor(1, 1),
                            QImage.fromData(b, "PNG").pixelColor(1, 1))
        self.assertEqual(QImage.fromData(b, "PNG").pixelColor(1, 1), QColor("blue"))
        self.assertEqual(render(late), b)

    def test_direct_copy_mutant_is_detected_by_target_pixel_assertion(self):
        from tmo.application import pixel_projection
        red, blue = self.versions()
        for version in (red, blue):
            persist_version(self.root, version)
        ids = [red.version_id, blue.version_id]
        regions = [red.region.region_id]
        original_compose = pixel_projection.compose
        early, _ = render_pixel_versions(self.root, ids, regions, self.now + timedelta(seconds=1), self.now, (8, 8))
        correct, _ = render_pixel_versions(self.root, ids, regions, self.switch, self.now, (8, 8))

        def assert_target_pixels(data):
            self.assertEqual(QImage.fromData(data, "PNG").pixelColor(1, 1), QColor("blue"))

        def copy_mutant(*args, **kwargs):
            _, evidence = original_compose(*args, **kwargs)
            return early, evidence

        assert_target_pixels(correct)
        with patch.object(pixel_projection, "compose", side_effect=copy_mutant):
            copied, _ = render_pixel_versions(self.root, ids, regions, self.switch, self.now, (8, 8))
        with self.assertRaises(AssertionError):
            assert_target_pixels(copied)

    def test_unknown_expiry_knowledge_cutoff_and_open_end(self):
        red, blue = self.versions()
        region_id = red.region.region_id
        expired = resolve_versions([red], self.switch, self.now, [region_id])
        self.assertEqual(expired.status, "UNKNOWN")
        self.assertEqual(expired.decisions[0].reason, "NO_VALID_OBSERVED_VERSION")
        unknown = resolve_versions([blue], self.switch, self.now-timedelta(seconds=1))
        self.assertEqual(unknown.status, "UNKNOWN")
        carried = resolve_versions([blue], self.switch+timedelta(days=3), self.now)
        self.assertEqual(carried.selected[0], blue)
        self.assertEqual(resolve_versions([], self.switch, self.now, [region_id]).status, "UNKNOWN")

    def test_conflicting_and_tampered_versions_block(self):
        red, blue = self.versions()
        conflict = PixelRegionVersion.create(blue.region, self.now, self.switch, self.now,
                                             "fixture: conflicting observed version")
        result = resolve_versions([red, conflict], self.now+timedelta(minutes=1), self.now)
        self.assertEqual(result.decisions[0].reason, "AMBIGUOUS_VERSIONS")
        with self.assertRaises(ValueError):
            resolve_versions([replace(red, valid_until_utc=None)], self.switch, self.now)
        persist_version(self.root, red)
        (self.root/red.region.artifact_path).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            read_version(self.root, red.version_id)

    def test_invalid_intervals_and_naive_times_rejected(self):
        region = self.region("red")
        with self.assertRaises(ValueError):
            PixelRegionVersion.create(region, self.switch, self.now, self.now, "fixture")
        with self.assertRaises(ValueError):
            PixelRegionVersion.create(region, self.now, None, self.now.replace(tzinfo=None), "fixture")
        version = PixelRegionVersion.create(region, self.now, None, self.now, "observed")
        result = resolve_versions([version], self.now, self.now)
        self.assertEqual(result.status, "RESOLVED")
        self.assertEqual(result.decisions[0].classification, "KNOWN")

    def test_later_observation_cannot_leak_into_earlier_target_or_knowledge(self):
        later = self.now + timedelta(minutes=10)
        old = PixelRegionVersion.create(self.region("red"), self.now, None, self.now, "observed")
        new = PixelRegionVersion.create(self.region("blue", later), later, None, later, "observed")
        before = resolve_versions([old, new], self.now+timedelta(minutes=5), later)
        unknown_to_operator = resolve_versions([old, new], later+timedelta(minutes=1), self.now)
        after = resolve_versions([old, new], later+timedelta(minutes=1), later)
        self.assertEqual(before.selected[0], old)
        self.assertEqual(unknown_to_operator.selected[0], old)
        self.assertEqual(after.selected[0], new)

    def test_contract_boundaries_cutoff_and_offsets(self):
        red, blue = self.versions()
        rid = red.region.region_id
        for target, expected in ((self.switch-timedelta(microseconds=1), red),
                                 (self.switch, blue), (self.switch+timedelta(seconds=1), blue)):
            result = resolve_versions([blue, red], target, self.now, [rid])
            self.assertEqual(result.selected[0], expected)
        # A version recorded after K cannot participate even when valid at T.
        delayed = PixelRegionVersion.create(blue.region, self.switch, None,
                    self.now+timedelta(seconds=1), "fixture delayed recording")
        result = resolve_versions([red, delayed], self.switch, self.now, [rid])
        self.assertEqual(result.status, "UNKNOWN")
        self.assertIn((delayed.version_id, "AFTER_KNOWLEDGE_CUTOFF"), result.decisions[0].candidates)
        exact = resolve_versions([red], self.now, self.now, [rid])
        carried = resolve_versions([red], self.now+timedelta(seconds=1), self.now, [rid])
        self.assertEqual(exact.decisions[0].classification, "KNOWN")
        self.assertEqual(carried.decisions[0].classification, "INFERRED")
        offset = timezone(timedelta(hours=-6))
        self.assertEqual(resolve_versions([red], self.now.astimezone(offset),
                         self.now.astimezone(offset)), exact)
        with self.assertRaises(ValueError):
            resolve_versions([red], self.now.replace(tzinfo=None), self.now)
        with self.assertRaises(ValueError):
            resolve_versions([red], self.now, self.now.replace(tzinfo=None))
        with self.assertRaises(ValueError):
            resolve_versions([red], self.now, self.now, rule_version="unknown")

    def test_classification_summary_preserves_legacy_uncertainty(self):
        from tmo.application.pixel_temporal_resolver import classification_summary
        legacy = classification_summary({"decisions": [{"status": "SELECTED"}]})
        self.assertFalse(legacy["classification_recorded"])
        self.assertEqual(legacy["region_counts"]["UNKNOWN"], 1)
        self.assertIsNone(legacy["rule_version"])
        self.assertFalse(classification_summary(None)["classification_recorded"])
