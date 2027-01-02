"""Pure diagnostic contracts and regression against the production scene planner."""
import copy
from datetime import datetime, timedelta, timezone
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import zlib

from PySide6.QtGui import QImage, QColor
from tmo.application.pixel_decomposition import png_bytes
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.semantic_evolution import (
    baseline_from_versions, compare_png_pixels, diagnose_scene,
)
from tmo.application.pixel_temporal_resolver import read_version


class SemanticEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.base = [
            {"element_id": "top", "x": 0, "y": 0, "width": 8, "height": 4, "visible": True,
             "paint_order": 0, "version_id": "v1", "region_id": "r1"},
            {"element_id": "bottom", "x": 0, "y": 4, "width": 8, "height": 4, "visible": True,
             "paint_order": 1, "version_id": "v2", "region_id": "r2"},
        ]

    def plan(self, operations=(), holes=()):
        elements = copy.deepcopy(self.base)
        for e in elements:
            e.update(classification="PRESERVED", rules=[])
        decisions = []
        for i, (op, owner, changes) in enumerate(operations):
            key = "rule-" + str(i)
            element = next(e for e in elements if e["element_id"] == owner)
            element.update(changes)
            element["rules"].append(key)
            decisions.append({"rule_id": key, "decision": "EXECUTED", "operation": op})
        return {"elements": elements, "decisions": decisions, "unknown_regions": list(holes),
                "scene_id": "scene", "target_utc": "T", "known_at_utc": "K"}

    def diagnose(self, plan, **kwargs):
        return diagnose_scene(self.base, plan, requested_model="CAUSAL_SCENE_MODEL",
                              effective_model="CAUSAL_SCENE_MODEL", **kwargs)

    def test_preservation_only_and_repeatable_nonmutating(self):
        plan = self.plan([("PRESERVE_STATE", "top", {}), ("PRESERVE_STATE", "bottom", {})])
        original = copy.deepcopy(plan)
        d = self.diagnose(plan)
        self.assertEqual(d["evolution_status"], "PRESERVATION_ONLY")
        self.assertEqual((d["eligible_rule_count"], d["executed_rule_count"], d["effective_change_count"]), (2, 2, 0))
        self.assertEqual(d["preserved_element_count"], 2)
        self.assertFalse(d["semantic_change_detected"])
        self.assertEqual(d, self.diagnose(plan))
        self.assertEqual(plan, original)

    def test_empty_and_excluded_rules(self):
        for decisions in ([], [{"rule_id": "x", "decision": "OUTSIDE_VALIDITY"}],
                          [{"rule_id": "x", "decision": "TRIGGER_FALSE"}]):
            with self.subTest(decisions=decisions):
                plan = self.plan()
                plan["decisions"] = decisions
                d = self.diagnose(plan, carry_forward_assumed=True)
                self.assertEqual(d["evolution_status"], "NO_RULES_APPLIED")
                self.assertTrue(d["carry_forward_assumed"])
                self.assertEqual(d["decision_summary"][0]["decision"] if decisions else None,
                                 decisions[0]["decision"] if decisions else None)

    def test_movement_visibility_noops_and_partial(self):
        cases = [
            ("MOVE_REGION", {"y": 1}, (), "STATE_EVOLVED"),
            ("SET_VISIBILITY", {"visible": False}, (), "STATE_EVOLVED"),
            ("MOVE_REGION", {"y": 0, "classification": "SIMULATED"}, (), "RULES_EXECUTED_NO_STATE_CHANGE"),
            ("SET_VISIBILITY", {"visible": True, "classification": "INFERRED"}, (), "RULES_EXECUTED_NO_STATE_CHANGE"),
            ("MOVE_REGION", {"y": 1}, ([0, 0, 1, 1],), "PARTIAL_EVOLUTION"),
        ]
        for op, changes, holes, expected in cases:
            with self.subTest(op=op, changes=changes):
                d = self.diagnose(self.plan([(op, "top", changes)], holes))
                self.assertEqual(d["evolution_status"], expected)
                self.assertEqual(d["semantic_change_detected"], expected in ("STATE_EVOLVED", "PARTIAL_EVOLUTION"))

    def test_legacy_reflection_and_placement(self):
        for operation, changes, expected in [
            ("REFLECT_X", {"flip_x": True}, "STATE_EVOLVED"),
            ("REFLECT_X", {"flip_x": False}, "RULES_EXECUTED_NO_STATE_CHANGE"),
            ("PLACE_REGION", {"y": 2}, "STATE_EVOLVED"),
            ("PLACE_REGION", {"y": 0}, "RULES_EXECUTED_NO_STATE_CHANGE"),
        ]:
            with self.subTest(operation=operation, changes=changes):
                d = self.diagnose(self.plan([(operation, "top", changes)]))
                self.assertEqual(d["evolution_status"], expected)
                self.assertEqual(d["effective_change_count"], int(expected == "STATE_EVOLVED"))

    def test_blocked_and_unevaluated_are_distinct(self):
        for reason in ("Missing required scene dependency", "Cyclic scene dependencies"):
            d = self.diagnose(None, blocked_reason=reason)
            self.assertFalse(d["evaluated"])
            self.assertEqual(d["evolution_status"], "BLOCKED")
        d = self.diagnose(None)
        self.assertFalse(d["evaluated"])
        self.assertIsNone(d["evolution_status"])
        self.assertEqual(self.diagnose({"elements": []})["evolution_status"], "BLOCKED")

    def test_semantic_and_pixel_comparison_are_independent(self):
        same_pixels = {"status": "COMPARED", "equal": True, "mismatch_count": 0, "pixel_count": 64}
        d = self.diagnose(self.plan([("MOVE_REGION", "top", {"y": 1})]), pixel_comparison=same_pixels)
        self.assertTrue(d["semantic_change_detected"])
        self.assertTrue(d["normalized_pixel_comparison"]["equal"])
        different = {**same_pixels, "equal": False, "mismatch_count": 1}
        d = self.diagnose(self.plan(), pixel_comparison=different)
        self.assertFalse(d["semantic_change_detected"])
        self.assertEqual(d["evolution_status"], "NO_RULES_APPLIED")
        self.assertIn("UNSUPPORTED_EXTERNAL_CHANGES_UNKNOWN", d["unknowns"])

    def test_encoding_only_and_pixel_difference(self):
        image = QImage(8, 8, QImage.Format_RGBA8888)
        image.fill(QColor("red"))
        source = png_bytes(image)
        # Insert a valid ancillary PNG text chunk without changing pixels.
        data = b"comment\x00fixture"
        chunk = b"tEXt" + data
        encoded = (source[:-12] + len(data).to_bytes(4, "big") + chunk
                   + (zlib.crc32(chunk) & 0xffffffff).to_bytes(4, "big") + source[-12:])
        self.assertNotEqual(hashlib.sha256(source).digest(), hashlib.sha256(encoded).digest())
        comparison = compare_png_pixels(source, encoded)
        self.assertTrue(comparison["equal"])
        self.assertEqual(comparison["mismatch_count"], 0)
        image.setPixelColor(0, 0, QColor("blue"))
        self.assertEqual(compare_png_pixels(source, png_bytes(image))["mismatch_count"], 1)

    def test_production_scene_replay_unchanged(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            k = datetime(2026, 12, 28, 10, 5, tzinfo=timezone.utc)
            t = k + timedelta(minutes=10)
            observed = k - timedelta(minutes=1)
            image = QImage(8, 8, QImage.Format_RGBA8888)
            image.fill(QColor("red"))
            source = png_bytes(image)
            spec = {"model_id": "CAUSAL_SCENE_MODEL", "version": "1", "scene_id": "fixture",
                    "elements": [{"id": "top", "source_index": 0}, {"id": "bottom", "source_index": 1}],
                    "rules": [{"id": "keep", "element_id": "top", "operation": "PRESERVE_STATE",
                               "valid_from_utc": k.isoformat(), "valid_until_utc": None,
                               "depends_on": [], "trigger": None, "parameters": {}}],
                    "allow_partial": False}
            authority = {"event_id": "fixture", "recorded_at_utc": k.isoformat()}
            output, manifest = create_pixel_projection(root, "capture", "op", t.isoformat(), source,
                observed, k, spec, scene_authority=authority)
            versions = [read_version(root, v) for v in manifest["version_ids"]]
            baseline = baseline_from_versions(spec, versions)
            plan = manifest["temporal_model"]["scene"]
            diagnostic = diagnose_scene(baseline, plan, requested_model=spec, effective_model=spec,
                                        pixel_comparison=compare_png_pixels(source, output))
            self.assertEqual(diagnostic["evolution_status"], "PRESERVATION_ONLY")
            replay, evidence = replay_pixel_projection(root, "capture", "op", t.isoformat(), source,
                observed.isoformat(), manifest, spec, authority)
            self.assertEqual(output, replay)
            self.assertEqual(plan, evidence["temporal_model"]["scene"])
            self.assertEqual(manifest["semantic_evolution_diagnostic"], evidence["semantic_evolution_diagnostic"])
            legacy = dict(manifest)
            legacy.pop("semantic_evolution_diagnostic")
            old_output, old_evidence = replay_pixel_projection(root, "capture", "op", t.isoformat(), source,
                observed.isoformat(), legacy, spec, authority)
            self.assertEqual(old_output, output)
            self.assertNotIn("semantic_evolution_diagnostic", old_evidence)
