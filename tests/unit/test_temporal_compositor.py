import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor
from tmo.application.temporal_compositor import compose, Layer, CompositionBlocked


class CompositorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.now = datetime.now(timezone.utc)

    def layer(self, name, color, x=0, y=0, **kwargs):
        path = Path(self.tmp.name)/(name+".png")
        image = QImage(10, 10, QImage.Format_ARGB32)
        image.fill(QColor(color))
        self.assertTrue(image.save(str(path), "PNG"))
        return Layer(name, path, hashlib.sha256(path.read_bytes()).hexdigest(), x, y, self.now, **kwargs)

    def test_real_layers_and_order_change_pixels(self):
        red = self.layer("red", "red")
        blue = self.layer("blue", "blue", 5, 5, dependencies=("red",))
        target = self.now + timedelta(days=1)
        first, manifest = compose([red, blue], (20, 20), target)
        second, _ = compose([blue, red], (20, 20), target)
        a, b = QImage.fromData(first, "PNG"), QImage.fromData(second, "PNG")
        self.assertNotEqual(a.pixelColor(6, 6), b.pixelColor(6, 6))
        self.assertEqual(manifest["projection_sha256"], hashlib.sha256(first).hexdigest())
        self.assertEqual(compose([red, blue], (20, 20), target)[0], first)

    def test_corrupt_missing_and_cycle_block(self):
        layer = self.layer("bad", "red", dependencies=("bad",))
        with self.assertRaises(CompositionBlocked):
            compose([layer], (20, 20), self.now)

    def test_bound_layout_renders_verified_assets(self):
        from tmo.application.composition_layout import render_layout
        root = Path(self.tmp.name)
        layer = self.layer("red", "red")
        folder = root/"composition_inputs"/"capture"
        folder.mkdir(parents=True)
        target = (self.now + timedelta(days=1)).isoformat()
        source, _ = compose([Layer("red", layer.path, layer.sha256, 2, 3, self.now)],
                            (20, 20), self.now + timedelta(days=1))
        digest = hashlib.sha256(source).hexdigest()
        doc = {"adapter": "static-png-response-layout/1", "capture_id": "capture", "target_utc": target, "source_sha256": digest,
               "size": [20, 20], "layers": [{"resource_id": "red", "path": "red.png",
               "sha256": layer.sha256, "x": 2, "y": 3, "observed_at_utc": self.now.isoformat()}]}
        raw = json.dumps(doc).encode()
        layout_hash = hashlib.sha256(raw).hexdigest()
        (folder/(layout_hash+".json")).write_bytes(raw)
        output, evidence = render_layout(root, "capture", target, digest, self.now.isoformat(), source, layout_hash)
        self.assertEqual(QImage.fromData(output, "PNG").pixelColor(3, 4), QColor("red"))
        self.assertEqual(evidence["source_sha256"], digest)
        with self.assertRaises(CompositionBlocked):
            render_layout(root, "capture", target, "b"*64, self.now.isoformat(), source, layout_hash)
        with self.assertRaises(CompositionBlocked):
            render_layout(root, "capture", target, digest, self.now.isoformat(), source, "b"*64)

    def test_empty_and_future_layers_block(self):
        layer = self.layer("hidden", "red", visible=False)
        with self.assertRaises(CompositionBlocked):
            compose([layer], (20, 20), self.now + timedelta(days=1))
        from dataclasses import replace
        layer = replace(self.layer("future", "red"), observed_at_utc=self.now+timedelta(seconds=1))
        with self.assertRaises(CompositionBlocked):
            compose([layer], (20, 20), self.now)
        layer = self.layer("corrupt", "blue")
        layer.path.write_bytes(b"invalid")
        with self.assertRaises(CompositionBlocked):
            compose([layer], (20, 20), self.now)
