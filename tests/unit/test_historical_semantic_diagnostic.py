"""Optional read-only regression against the original local Phase 12.11.1 capture.

Set TMO_PHASE_1211_1_ROOT to its storage root. No capture, database write,
replay rendering, or event mutation is performed.
"""
import hashlib
import json
import os
from pathlib import Path
import unittest

from tmo.application.pixel_temporal_resolver import read_version
from tmo.application.semantic_evolution import baseline_from_versions, compare_png_pixels, diagnose_scene


@unittest.skipUnless(os.environ.get("TMO_PHASE_1211_1_ROOT"), "Original local capture not supplied")
class HistoricalSemanticDiagnosticTests(unittest.TestCase):
    def test_original_capture_read_only(self):
        root = Path(os.environ["TMO_PHASE_1211_1_ROOT"]).resolve()
        folder = root / "captures/2027/01/01/8db4d059-7966-4bfe-b856-57aeb04af480"
        paths = [folder / name for name in ("request.json", "manifest.json", "composition_manifest.json",
                                           "projection/source.png", "projection/projection.png")]
        before = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        manifest = json.loads(paths[2].read_text(encoding="utf-8"))
        model = manifest["temporal_model"]["effective"]
        versions = [read_version(root, v) for v in manifest["version_ids"]]
        pixels = compare_png_pixels(paths[3].read_bytes(), paths[4].read_bytes())
        diagnostic = diagnose_scene(baseline_from_versions(model, versions), manifest["temporal_model"]["scene"],
                                    requested_model=model, effective_model=model, pixel_comparison=pixels)
        self.assertEqual(diagnostic["evolution_status"], "PRESERVATION_ONLY")
        self.assertEqual((diagnostic["eligible_rule_count"], diagnostic["executed_rule_count"],
                          diagnostic["effective_change_count"], diagnostic["preserved_element_count"],
                          diagnostic["simulated_element_count"], diagnostic["inferred_element_count"]),
                         (2, 2, 0, 2, 0, 0))
        self.assertFalse(diagnostic["semantic_change_detected"])
        self.assertEqual((pixels["mismatch_count"], pixels["pixel_count"]), (0, 5_120_000))
        self.assertEqual(before, [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths])
