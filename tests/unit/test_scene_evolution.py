"""Deterministic tests of the production causal scene projection path."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import copy
import unittest

from PySide6.QtGui import QColor, QImage
from tmo.application.pixel_decomposition import decode, png_bytes
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.pixel_reconciliation import observed_versions, compare_versions
from tmo.application.pixel_temporal_resolver import read_version
from tmo.application.scene_evolution import RuleRecord, plan_scene
from tmo.application.temporal_compositor import CompositionBlocked


class SceneEvolutionTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.k = datetime(2026, 12, 28, 10, 5, tzinfo=timezone.utc)
        self.t = self.k + timedelta(minutes=10)
        self.observed = self.k - timedelta(minutes=1)
        self.authority = {"event_id": "fixture-request-event", "recorded_at_utc": self.k.isoformat()}
        self.source = self.image("red", "blue")

    @staticmethod
    def image(top, bottom):
        im = QImage(8, 8, QImage.Format_RGBA8888)
        for y in range(8):
            for x in range(8):
                im.setPixelColor(x, y, QColor(top if y < 4 else bottom))
        return png_bytes(im)

    def rule(self, key, element, operation, parameters=None, deps=(), trigger=None, end=None):
        return {"id": key, "element_id": element, "operation": operation,
                "valid_from_utc": self.k.isoformat(), "valid_until_utc": end,
                "depends_on": list(deps), "trigger": trigger, "parameters": parameters or {}}

    def spec(self, rules=(), partial=False):
        return {"model_id": "CAUSAL_SCENE_MODEL", "version": "1", "scene_id": "fixture-scene",
                "elements": [{"id": "top", "source_index": 0}, {"id": "bottom", "source_index": 1}],
                "rules": list(rules), "allow_partial": partial}

    def project(self, spec, target=None):
        return create_pixel_projection(self.root, "capture", "source-op",
            (target or self.t).isoformat(), self.source, self.observed, self.k,
            spec, scene_authority=self.authority)

    def move(self, key, element, dy, deps=()):
        return self.rule(key, element, "MOVE_REGION",
            {"start_utc": self.k.isoformat(), "end_utc": self.t.isoformat(), "dx": 0, "dy": dy}, deps)

    def test_a_preservation(self):
        output, m = self.project(self.spec([self.rule("keep", "top", "PRESERVE_STATE")]))
        self.assertEqual(decode(output).pixelColor(0, 0), QColor("red"))
        self.assertEqual(m["temporal_model"]["scene"]["elements"][0]["classification"], "PRESERVED")
        self.assertEqual(m["temporal_model"]["scene"]["decisions"][0]["event_id"], "fixture-request-event")

    def test_b_movement_and_boundaries(self):
        spec = self.spec([self.move("down", "top", 4), self.move("up", "bottom", -4)], partial=True)
        output, m = self.project(spec)
        self.assertEqual(decode(output).pixelColor(0, 0), QColor("blue"))
        self.assertEqual(decode(output).pixelColor(0, 6), QColor("red"))
        self.assertEqual(m["temporal_model"]["scene"]["elements"][0]["classification"], "SIMULATED")
        again, _ = self.project(spec)
        self.assertEqual(output, again)
        _, middle = self.project(spec, self.k + timedelta(minutes=5))
        self.assertEqual(middle["temporal_model"]["scene"]["elements"][0]["y"], 2)
        self.assertEqual(middle["temporal_model"]["scene"]["status"], "PROJECTED_PARTIAL")

    def test_c_visibility_and_expiry(self):
        spec = self.spec([self.rule("hide", "top", "SET_VISIBILITY", {"visible": False})], partial=True)
        _, m = self.project(spec)
        self.assertFalse(m["temporal_model"]["scene"]["elements"][0]["visible"])
        self.assertEqual(m["temporal_model"]["scene"]["status"], "PROJECTED_PARTIAL")
        spec["rules"][0]["valid_until_utc"] = self.t.isoformat()
        _, m = self.project(spec)
        self.assertTrue(m["temporal_model"]["scene"]["elements"][0]["visible"])
        self.assertEqual(m["temporal_model"]["scene"]["decisions"][0]["decision"], "OUTSIDE_VALIDITY")

    def test_d_dependency_chain(self):
        rules = [self.rule("a", "top", "PRESERVE_STATE"),
                 self.rule("b", "bottom", "SET_VISIBILITY", {"visible": True}, ["a"]),
                 self.rule("c", "top", "SET_VISIBILITY", {"visible": True}, ["b"])]
        # Preservation and a write to the same element conflict. Bind the final rule to a
        # separate property on bottom by using a non-writing preservation on top instead.
        rules[0] = self.rule("a", "top", "SET_VISIBILITY", {"visible": True})
        rules[2] = self.rule("c", "bottom", "MOVE_REGION",
            {"start_utc": self.k.isoformat(), "end_utc": self.t.isoformat(), "dx": 0, "dy": 0}, ["b"])
        _, m = self.project(self.spec(list(reversed(rules))))
        self.assertEqual(m["temporal_model"]["scene"]["dependency_order"], ["a", "b", "c"])

    def test_e_cycle_and_missing_dependencies_block(self):
        a = self.rule("a", "top", "PRESERVE_STATE", deps=["b"])
        b = self.rule("b", "bottom", "PRESERVE_STATE", trigger="a")
        with self.assertRaisesRegex(CompositionBlocked, "Cyclic"):
            self.project(self.spec([a, b]))
        with self.assertRaisesRegex(CompositionBlocked, "Missing"):
            self.project(self.spec([a]))

    def test_f_post_cutoff_rule_is_not_influential(self):
        _, m = self.project(self.spec())
        versions = [read_version(self.root, v) for v in m["version_ids"]]
        future = self.rule("future-secret", "top", "SET_VISIBILITY", {"visible": False})
        baseline = plan_scene(self.spec(), versions, [], self.t, self.k, (8, 8))
        result = plan_scene(self.spec(), versions,
            [RuleRecord(future, self.k+timedelta(seconds=1), "late-event")], self.t, self.k, (8, 8))
        self.assertEqual(result, baseline)
        self.assertNotIn("future-secret", str(result))

    def test_g_unknown_coverage_blocks_or_is_explicitly_partial(self):
        rule = self.move("down", "top", 2)
        with self.assertRaisesRegex(CompositionBlocked, "unknown uncovered"):
            self.project(self.spec([rule]))
        output, m = self.project(self.spec([rule], partial=True))
        self.assertEqual(decode(output).pixelColor(0, 0).alpha(), 0)
        self.assertTrue(m["temporal_model"]["scene"]["unknown_regions"])

    def test_h_replay_uses_original_inputs_and_authority(self):
        spec = self.spec([self.move("down", "top", 4), self.move("up", "bottom", -4)])
        output, m = self.project(spec)
        replay, evidence = replay_pixel_projection(self.root, "capture", "source-op", self.t.isoformat(),
            self.source, self.observed.isoformat(), m, spec, self.authority)
        self.assertEqual(output, replay)
        for key in ("temporal_model", "version_ids", "projection_sha256", "raster"):
            self.assertEqual(m[key], evidence[key])
        with self.assertRaisesRegex(ValueError, "authority"):
            replay_pixel_projection(self.root, "capture", "source-op", self.t.isoformat(),
                self.source, self.observed.isoformat(), m, spec,
                {"event_id": "wrong", "recorded_at_utc": self.k.isoformat()})

    def test_i_factual_observation_is_separate(self):
        output, m = self.project(self.spec())
        factual = self.image("green", "yellow")
        ids = observed_versions(self.root, "capture", factual, self.t, self.t, "observation")
        result = compare_versions(self.root, "capture", output, factual, m["selected_versions"], ids,
                                 self.t.isoformat(), "observation", m["temporal_model"])
        self.assertEqual(result["status"], "COMPARED")
        self.assertTrue(all(r["changed_pixels"] > 0 for r in result["regions"]))
        self.assertEqual(decode(output).pixelColor(0, 0), QColor("red"))

    def test_versioned_rule_catalog_is_cut_off_at_knowledge_time(self):
        from tmo.application.v5_pipeline import CapturePipeline
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        class Clock:
            def __init__(self, now):
                self.now = now
            def now_utc(self):
                return self.now
        clock = Clock(self.k - timedelta(seconds=2))
        pipeline = CapturePipeline(SQLiteEventStore(self.root / "catalog.sqlite3", clock), self.root, clock)
        first = self.rule("visibility", "top", "SET_VISIBILITY", {"visible": True})
        original = pipeline.register_scene_rule("fixture-scene", first, 1)
        clock.now = self.k + timedelta(seconds=1)
        second = self.rule("visibility", "top", "SET_VISIBILITY", {"visible": False})
        pipeline.register_scene_rule("fixture-scene", second, 2)
        spec = self.spec(partial=True)
        spec["rule_refs"] = ["visibility"]
        records = pipeline.scene_rules("fixture-scene", self.k)
        self.assertEqual(len(records), 1)
        output, manifest = create_pixel_projection(self.root, "catalog", "op", self.t.isoformat(),
            self.source, self.observed, self.k, spec, scene_authority=self.authority, scene_records=records)
        decision = manifest["temporal_model"]["scene"]["decisions"][0]
        self.assertEqual(decision["revision"], 1)
        self.assertEqual(decision["event_id"], str(original.envelope.event_id))
        later = pipeline.scene_rules("fixture-scene", clock.now)
        again, replay = replay_pixel_projection(self.root, "catalog", "op", self.t.isoformat(),
            self.source, self.observed.isoformat(), manifest, spec, self.authority, later)
        self.assertEqual(output, again)
        self.assertEqual(manifest["temporal_model"], replay["temporal_model"])
        changed, manifest2 = create_pixel_projection(self.root, "catalog2", "op", self.t.isoformat(),
            self.source, self.observed, clock.now, spec, scene_authority=self.authority, scene_records=later)
        self.assertNotEqual(output, changed)
        self.assertEqual(manifest2["temporal_model"]["scene"]["decisions"][0]["revision"], 2)
        with self.assertRaisesRegex(CompositionBlocked, "Missing eligible"):
            create_pixel_projection(self.root, "missing", "op", self.t.isoformat(),
                self.source, self.observed, self.k, spec, scene_authority=self.authority, scene_records=later[1:])

    def test_replay_binds_events_even_after_clock_rollback(self):
        from tmo.application.v5_pipeline import CapturePipeline
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        class Clock:
            def __init__(self, now):
                self.now = now
            def now_utc(self):
                return self.now
        clock = Clock(self.k - timedelta(seconds=2))
        pipeline = CapturePipeline(SQLiteEventStore(self.root / "catalog.sqlite3", clock), self.root, clock)
        yes = self.rule("visibility", "top", "SET_VISIBILITY", {"visible": True})
        no = self.rule("visibility", "top", "SET_VISIBILITY", {"visible": False})
        pipeline.register_scene_rule("fixture-scene", yes, 2)
        spec = self.spec(partial=True)
        spec["rule_refs"] = ["visibility"]
        initial = pipeline.scene_rules("fixture-scene", self.k)
        output, manifest = create_pixel_projection(self.root, "rollback", "op", self.t.isoformat(),
            self.source, self.observed, self.k, spec, scene_authority=self.authority, scene_records=initial)
        clock.now = self.k - timedelta(seconds=1)
        pipeline.register_scene_rule("fixture-scene", no, 1)
        records = pipeline.scene_rules("fixture-scene", self.k)
        changed, current = create_pixel_projection(self.root, "new", "op", self.t.isoformat(),
            self.source, self.observed, self.k, spec, scene_authority=self.authority, scene_records=records)
        self.assertNotEqual(output, changed)
        self.assertEqual(current["temporal_model"]["scene"]["decisions"][0]["revision"], 1)
        replay, evidence = replay_pixel_projection(self.root, "rollback", "op", self.t.isoformat(),
            self.source, self.observed.isoformat(), manifest, spec, self.authority, records)
        self.assertEqual(output, replay)
        self.assertEqual(manifest["temporal_model"], evidence["temporal_model"])
        with self.assertRaisesRegex(ValueError, "Bound scene rule"):
            replay_pixel_projection(self.root, "rollback", "op", self.t.isoformat(),
                self.source, self.observed.isoformat(), manifest, spec, self.authority, records[1:])

    def test_trigger_uses_visibility_result_not_rule_execution(self):
        hide = self.rule("hide", "top", "SET_VISIBILITY", {"visible": False})
        move = self.move("move", "bottom", -1)
        move["trigger"] = "hide"
        _, manifest = self.project(self.spec([move, hide], partial=True))
        scene = manifest["temporal_model"]["scene"]
        self.assertEqual([d["decision"] for d in scene["decisions"]], ["EXECUTED", "TRIGGER_FALSE"])
        self.assertEqual(scene["elements"][1]["classification"], "PRESERVED")
        self.assertFalse(scene["decisions"][0]["trigger_signal"])
        self.assertIn("scene_revision_id", scene)
        self.assertIn("rule_revision_id", scene["decisions"][0])
        hide["parameters"]["visible"] = True
        _, manifest = self.project(self.spec([move, hide], partial=True))
        self.assertEqual(manifest["temporal_model"]["scene"]["decisions"][1]["decision"], "EXECUTED")

    def test_conflict_and_late_authority_block(self):
        rules = [self.rule("a", "top", "SET_VISIBILITY", {"visible": True}),
                 self.rule("b", "top", "SET_VISIBILITY", {"visible": False})]
        with self.assertRaisesRegex(CompositionBlocked, "Conflicting"):
            self.project(self.spec(rules, partial=True))
        self.authority["recorded_at_utc"] = (self.k + timedelta(seconds=1)).isoformat()
        with self.assertRaisesRegex(CompositionBlocked, "after K"):
            self.project(self.spec())

    def test_workspace_persists_scene_request_without_network(self):
        from PySide6.QtWidgets import QApplication
        from tmo.application.v5_pipeline import CapturePipeline
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        from tmo.gui.v5_workspace import FilesystemWorkspace
        import json
        app = QApplication.instance() or QApplication([])
        pipeline = CapturePipeline(SQLiteEventStore(self.root / "events.sqlite3"), self.root / "app")
        workspace = FilesystemWorkspace(pipeline)
        try:
            workspace.temporal_model.setCurrentIndex(3)
            workspace.scene_spec.setPlainText(json.dumps(self.spec()))
            self.assertEqual(workspace.selected_temporal_model(), self.spec())
            self.assertEqual(workspace.temporal_model.currentData(), "CAUSAL_SCENE_MODEL")
        finally:
            workspace.timer.stop()
            workspace.close()


if __name__ == "__main__":
    unittest.main()
