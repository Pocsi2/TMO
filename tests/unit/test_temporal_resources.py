import unittest
from tmo.domain.temporal_resources import inventory_from_diagnostics


class ResourceInventoryTests(unittest.TestCase):
    def test_identity_survives_observation_and_status_changes(self):
        from tmo.infrastructure.render_dependencies import classify_resource
        def diagnostic(url, failed):
            return classify_resource(dict(url=url, resource_type="image", failed=failed),
                                     dict(visible=True, editorial=True), True)
        first = diagnostic("https://example.org/image?id=1", False)
        changed = diagnostic("https://example.org/image?id=1", True)
        other = diagnostic("https://example.org/image?id=2", False)
        def resource(item, operation):
            return inventory_from_diagnostics("capture", "2026-12-29T00:00:00+00:00",
                                              [item], operation)[0]
        self.assertEqual(resource(first, "a").resource_id, resource(changed, "b").resource_id)
        self.assertNotEqual(resource(first, "a").resource_id, resource(other, "a").resource_id)
        self.assertEqual(first["url"], other["url"])
        self.assertNotIn("id=1", str(first))

    def test_evidence_is_stable_and_unknown_assets_remain_unknown(self):
        item = dict(url="https://example.org/photo.png", resource_type="image",
                    importance="CRITICAL", visible=True, failed=False, fallback=False,
                    reason="visible editorial image", status=200)
        args = ("capture", "2026-12-29T00:00:00+00:00", [item, item])
        resources = inventory_from_diagnostics(*args)
        self.assertEqual(len(resources), 1)
        self.assertEqual(resources, inventory_from_diagnostics(*args))
        doc = resources[0].document()
        self.assertEqual(doc["resolution"], "OBSERVED_METADATA")
        self.assertIsNone(doc["sha256"])
        self.assertIsNone(doc["artifact_path"])
        self.assertEqual(doc["dependencies"], [])

    def test_missing_critical_resource_is_not_resolved(self):
        item = dict(url="https://example.org/missing", resource_type="image",
                    importance="CRITICAL", visible=True, failed=True, reason="missing")
        resource, = inventory_from_diagnostics("capture", "2026-12-29T00:00:00+00:00", [item])
        self.assertEqual(resource.resolution, "MISSING")
        with self.assertRaises(ValueError):
            inventory_from_diagnostics("capture", "2026-12-29T00:00:00", [item])
