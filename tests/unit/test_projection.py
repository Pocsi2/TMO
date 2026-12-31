from __future__ import annotations

import unittest
import ast
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from pathlib import Path
from types import SimpleNamespace

from tmo.domain.projection import ProjectionEngine
from tmo.domain.temporal import CaptureRequest


UTC = timezone.utc
T0 = datetime(2026, 4, 10, 9, tzinfo=UTC)


class ProjectionTests(unittest.TestCase):
    def setUp(self) -> None:
        self.request = CaptureRequest.create(
            "https://example.test/catalog?known=1",
            T0,
            T0 + timedelta(days=2),
            request_id=uuid4(),
        )
        self.engine = ProjectionEngine()

    def test_live_integration_coordinates_can_be_projected_without_relaxing_product_admission(self) -> None:
        from tmo.domain.temporal import CaptureWindow

        target = T0 + timedelta(seconds=150)
        coordinates = SimpleNamespace(
            request_id=uuid4(), original_url="https://time.is/es/", accepted_at_utc=T0,
            target_utc=target, window=CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30)),
        )
        artifact = self.engine.project(coordinates, projection_created_at_utc=T0)
        self.assertEqual(artifact.target_utc, target)
        self.assertEqual(artifact.status, "PROJECTED")
        with self.assertRaises(ValueError):
            CaptureRequest.create(coordinates.original_url, T0, target)

    def test_same_normalized_inputs_versions_and_known_evidence_are_logically_identical(self) -> None:
        first = self.engine.project(
            self.request,
            projection_created_at_utc=T0 + timedelta(seconds=1),
            evidence_references=("evidence:b", "evidence:a", "evidence:a"),
        )
        second = self.engine.project(
            self.request,
            projection_created_at_utc=T0 + timedelta(seconds=10),
            evidence_references=("evidence:a", "evidence:b"),
        )
        self.assertEqual(first.logical_digest, second.logical_digest)
        self.assertEqual(first.logical_document(), second.logical_document())
        self.assertNotEqual(first.projection_id, second.projection_id)
        self.assertEqual(first.evidence_references, ("evidence:a", "evidence:b"))

    def test_changed_input_evidence_or_rules_changes_digest(self) -> None:
        baseline = self.engine.project(self.request, projection_created_at_utc=T0)
        with_evidence = self.engine.project(
            self.request, projection_created_at_utc=T0, evidence_references=("evidence:known",)
        )
        new_rules = ProjectionEngine("projection-v2", "structured-data-v1").project(
            self.request, projection_created_at_utc=T0
        )
        self.assertNotEqual(baseline.logical_digest, with_evidence.logical_digest)
        self.assertNotEqual(baseline.logical_digest, new_rules.logical_digest)

    def test_projection_contains_only_request_facts_and_is_unobserved(self) -> None:
        projection = self.engine.project(self.request, projection_created_at_utc=T0)
        payload = projection.to_payload()
        self.assertEqual(projection.status, "PROJECTED")
        self.assertTrue(payload["unobserved"])
        self.assertEqual(payload["original_url"], self.request.original_url)
        self.assertEqual(payload["target_utc"], self.request.target_utc.isoformat(timespec="microseconds"))
        forbidden = {"screenshot", "page_text", "html", "future_title", "future_content"}
        self.assertTrue(forbidden.isdisjoint(payload))
        self.assertEqual(projection.evidence_references, ())

    def test_logical_digest_tampering_is_rejected(self) -> None:
        projection = self.engine.project(self.request, projection_created_at_utc=T0)
        with self.assertRaises(FrozenInstanceError):
            projection.status = "OBSERVED"  # type: ignore[misc]
        with self.assertRaises(ValueError):
            replace(projection, original_url="https://changed.example/")

    def test_naive_projection_time_and_empty_rule_version_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            self.engine.project(self.request, projection_created_at_utc=datetime(2026, 4, 10, 9))
        with self.assertRaises(ValueError):
            ProjectionEngine(algorithm_version="")

    def test_projection_domain_has_no_browser_dependency(self) -> None:
        root = Path(__file__).resolve().parents[2] / "src" / "tmo"
        imported_roots = set()
        for relative in ("domain/projection.py", "application/projection_service.py"):
            tree = ast.parse((root / relative).read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imported_roots.update(alias.name.split(".", 1)[0] for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imported_roots.add(node.module.split(".", 1)[0])
        self.assertNotIn("playwright", imported_roots)


if __name__ == "__main__":
    unittest.main()

