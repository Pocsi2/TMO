"""Diagnostic fixture for resource-level composition, independent of a browser."""
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor
from tmo.application.temporal_compositor import Layer, compose


class TemporalCompositionDiagnostic(unittest.TestCase):
    def test_explicit_fixture_rule_requires_recomposition(self):
        observed = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
        switch = observed + timedelta(hours=1)
        with TemporaryDirectory() as directory:
            root = Path(directory)

            def resource(name, color, size, x, y):
                path = root / (name + ".png")
                image = QImage(*size, QImage.Format_ARGB32)
                image.fill(QColor(color))
                self.assertTrue(image.save(str(path), "PNG"))
                return Layer(name, path, hashlib.sha256(path.read_bytes()).hexdigest(),
                             x, y, observed)

            background = resource("background", "white", (20, 20), 0, 0)
            red = resource("editorial-v1", "red", (5, 5), 3, 3)
            blue = resource("editorial-v2", "blue", (5, 5), 3, 3)

            # The fixture supplies both observed assets and an explicit rule.
            # Production carry-forward does not currently select temporal versions.
            def render(target):
                return compose([background, red if target < switch else blue], (20, 20), target)

            source, _ = render(observed + timedelta(minutes=1))
            target = switch + timedelta(minutes=1)
            output, manifest = render(target)
            (root / "source.png").write_bytes(source)
            (root / "projection.png").write_bytes(output)
            image = QImage.fromData((root / "projection.png").read_bytes(), "PNG")
            self.assertEqual(image.pixelColor(4, 4), QColor("blue"))
            self.assertEqual(QImage.fromData(source, "PNG").pixelColor(4, 4), QColor("red"))
            self.assertEqual(manifest["target_utc"], target.isoformat())
            self.assertEqual(manifest["paint_order"], ["background", "editorial-v2"])
            self.assertEqual(manifest["projection_sha256"], hashlib.sha256(output).hexdigest())
            self.assertEqual(render(target)[0], output)
