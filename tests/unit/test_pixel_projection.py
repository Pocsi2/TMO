from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from PySide6.QtGui import QColor, QImage

from tmo.application.pixel_decomposition import decode, pixel_digest, png_bytes
from tmo.application.pixel_projection import create_pixel_projection, describe_pixel_artifacts, replay_pixel_projection
from tmo.application.temporal_compositor import Layer, compose


class PixelProjectionTests(unittest.TestCase):
    def test_pixel_comparison_reports_changes_without_requiring_them(self):
        image = QImage(2, 2, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        source = png_bytes(image)
        image.fill(QColor("blue"))
        projection = png_bytes(image)
        evidence = {"source_observed_at_utc": "2026-12-30T12:00:00+00:00",
                    "target_utc": "2026-12-31T12:00:00+00:00"}
        describe_pixel_artifacts(evidence, source, projection, None)
        self.assertFalse(evidence["pixel_comparison"]["equal"])
        self.assertNotEqual(evidence["source_pixel_sha256"], evidence["projection_pixel_sha256"])
        describe_pixel_artifacts(evidence, source, source, None)
        self.assertTrue(evidence["pixel_comparison"]["equal"])
        local = {"local_datetime": "2026-12-31T06:00:00-06:00", "timezone": "Central America Standard Time"}
        describe_pixel_artifacts(evidence, source, source, local)
        self.assertEqual(evidence["temporal_coordinates"]["target_local"], local)
        self.assertEqual(evidence["temporal_coordinates"]["target_timezone"], local["timezone"])

    def test_replay_is_independent_of_qt_screen_dpi(self):
        script = """
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
from PySide6.QtGui import QImage, QColor
from PySide6.QtWidgets import QApplication
from tmo.application.pixel_decomposition import png_bytes
from tmo.application.temporal_compositor import Layer, compose
with TemporaryDirectory() as root:
    path = Path(root)/'layer.png'
    image = QImage(10, 10, QImage.Format_RGBA8888)
    image.fill(QColor('red'))
    data = png_bytes(image)
    path.write_bytes(data)
    now = datetime(2026, 12, 30, tzinfo=timezone.utc)
    layer = Layer('region', path, hashlib.sha256(data).hexdigest(), 0, 0, now, blend='SOURCE')
    first = compose([layer], (10, 10), now+timedelta(days=1))[0]
    app = QApplication([])
    second = compose([layer], (10, 10), now+timedelta(days=1))[0]
    assert first == second
"""
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen")
        result = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_render_and_replay_real_regions_including_transparent_rgb(self):
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        target = (now + timedelta(days=1)).isoformat()
        image = QImage(32, 16, QImage.Format_RGBA8888)
        for y in range(16):
            for x in range(32):
                image.setPixelColor(x, y, QColor(123, 45, 67, (x*8+y) % 256))
        source = png_bytes(image)
        with TemporaryDirectory() as root:
            with patch("tmo.application.pixel_projection.compose", wraps=compose) as renderer:
                output, evidence = create_pixel_projection(root, "capture", "operation", target, source, now, now)
            renderer.assert_called_once()
            self.assertEqual(len(evidence["selected_versions"]), 2)
            self.assertEqual(pixel_digest(decode(output)), pixel_digest(decode(source)))
            replayed, replay_evidence = replay_pixel_projection(
                root, "capture", "operation", target, source, now.isoformat(), evidence)
            self.assertEqual(replayed, output)
            self.assertEqual(replay_evidence, evidence)
            with self.assertRaises(ValueError):
                replay_pixel_projection(root, "capture", "other", target, source, now.isoformat(), evidence)

    def test_compositor_masks_and_transforms(self):
        now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        with TemporaryDirectory() as root:
            image = QImage(2, 1, QImage.Format_RGBA8888)
            image.setPixelColor(0, 0, QColor("red"))
            image.setPixelColor(1, 0, QColor("blue"))
            path = Path(root)/"layer.png"
            path.write_bytes(png_bytes(image))
            mask = QImage(2, 1, QImage.Format_RGBA8888)
            mask.fill(QColor(255, 255, 255, 128))
            mask_path = Path(root)/"mask.png"
            mask_path.write_bytes(png_bytes(mask))
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            layer = Layer("layer", path, sha(path), 0, 0, now, mask_path=mask_path,
                          mask_sha256=sha(mask_path), quarter_turns=1)
            output, evidence = compose([layer], (1, 2), now+timedelta(seconds=1))
            self.assertEqual(decode(output).pixelColor(0, 0).alpha(), 128)
            self.assertEqual(evidence["decisions"][0]["quarter_turns"], 1)
