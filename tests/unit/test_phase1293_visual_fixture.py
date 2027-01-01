from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.verify_phase1293_visual import verify


class VisualFixtureTests(unittest.TestCase):
    def test_production_render_matches_independent_expected_pixels(self):
        with TemporaryDirectory() as first, TemporaryDirectory() as second:
            a, b = verify(first), verify(second)
            self.assertEqual(a, b)
            cases = {case["case"]: case for case in a["cases"]}
            self.assertTrue(cases["preservation"]["source_pixels_equal"])
            self.assertTrue(cases["swap_before"]["source_pixels_equal"])
            self.assertFalse(cases["swap_at"]["source_pixels_equal"])
            self.assertFalse(cases["reflect_at"]["source_pixels_equal"])
            self.assertEqual(cases["swap_at"]["actual_sha256"], cases["swap_after"]["actual_sha256"])
            for name, case in cases.items():
                self.assertEqual(case["pixel_mismatches"], 0)
                self.assertTrue(case["replay_identical"])
                self.assertTrue((Path(first) / f"{name}.actual.png").is_file())
            self.assertEqual([r["state"] for r in a["rejections"]], ["UNAVAILABLE", "UNAVAILABLE"])
