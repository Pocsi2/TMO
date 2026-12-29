import unittest
from PySide6.QtGui import QImage, QColor
from PySide6.QtCore import QBuffer, QIODevice

from tmo.application.temporal_comparison import compare_pixels, compare_resources


def png(color, size=(4, 4)):
    image = QImage(*size, QImage.Format_RGB32)
    image.fill(QColor(color))
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    image.save(buffer, "PNG")
    return bytes(buffer.data())


class TemporalComparisonTests(unittest.TestCase):
    def test_pixel_difference_and_dimensions(self):
        equal, mask = compare_pixels(png("red"), png("red"))
        self.assertEqual(equal["changed_pixels"], 0)
        different, mask = compare_pixels(png("red"), png("blue"))
        self.assertEqual(different["changed_pixels"], 16)
        self.assertEqual(QImage.fromData(mask, "PNG").pixelColor(0, 0), QColor("red"))
        dimensions, mask = compare_pixels(png("red"), png("red", (5, 4)))
        self.assertEqual(dimensions["status"], "DIFFERENT_DIMENSIONS")
        self.assertIsNone(mask)

    def test_resource_identity_changes_and_unknown(self):
        def layer(key, digest, x=0):
            return {"resource_type": "PNG_IMAGE", "locator_sha256": key, "sha256": digest, "x": x, "y": 0}
        a = {"layers": [layer("a", "1"), layer("b", "2"), layer("c", "3")]}
        b = {"layers": [layer("a", "4"), layer("c", "3", 1), layer("d", "5")]}
        changes = compare_resources(a, b)["resources"]
        self.assertEqual([x["change"] for x in changes], ["CHANGED", "REMOVED", "MOVED", "ADDED"])
        self.assertEqual(compare_resources(a, None)["status"], "UNKNOWN")
        swapped = compare_resources({"layers": [layer("a", "1", 0), layer("a", "2", 5)]},
                                    {"layers": [layer("a", "2", 0), layer("a", "1", 5)]})
        self.assertEqual(swapped["resources"][0]["change"], "MOVED")
