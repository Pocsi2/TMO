import unittest
from tmo.gui.projection_transparency import diagnostic_text, preflight_text


class ProjectionTransparencyTests(unittest.TestCase):
    def test_preservation_and_declared_evolution_preflight(self):
        self.assertIn("PRESERVATION ONLY", preflight_text(None))
        model = {"model_id": "CAUSAL_SCENE_MODEL", "rules": [{"operation": "PRESERVE_STATE"}]}
        self.assertIn("PRESERVATION ONLY", preflight_text(model))
        model["rules"].append({"operation": "MOVE_REGION"})
        self.assertNotIn("PRESERVATION ONLY", preflight_text(model))
        self.assertIn("MOVE_REGION", preflight_text(model))
        model["rules"] = []
        model["rule_refs"] = ["external"]
        self.assertNotIn("PRESERVATION ONLY", preflight_text(model))

    def test_legacy_and_unevaluated_are_not_preservation(self):
        self.assertIn("LEGACY MANIFEST", diagnostic_text(None))
        self.assertIn("NOT_EVALUATED", diagnostic_text({"evaluated": False, "evaluation_status": "NOT_EVALUATED"}))
        self.assertIn("BLOCKED", diagnostic_text({"evaluated": False, "evaluation_status": "BLOCKED",
                                                    "blocking_reason": "Missing dependency"}))

    def test_semantics_and_pixels_are_presented_separately(self):
        text = diagnostic_text({"evaluated": True, "evolution_status": "STATE_EVOLVED",
            "executed_rule_count": 1, "effective_change_count": 1, "semantic_change_detected": True,
            "normalized_pixel_comparison": {"status": "COMPARED", "mismatch_count": 0, "pixel_count": 64}})
        self.assertIn("STATE_EVOLVED", text)
        self.assertIn("0 / 64", text)
        self.assertIn("Cambio semántico: True", text)
