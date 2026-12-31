import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from PySide6.QtWidgets import QApplication
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.gui.v5_workspace import FilesystemWorkspace


class WorkspaceModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_model_selection_persists_and_deduplicates(self):
        with TemporaryDirectory() as root:
            pipeline = CapturePipeline(SQLiteEventStore(Path(root)/"db.sqlite3"), root)
            workspace = FilesystemWorkspace(pipeline)
            try:
                target = datetime.now(timezone.utc) + timedelta(days=1)
                workspace.temporal_model.setCurrentIndex(1)
                workspace.rule_reference.setText("local:operator-rule")
                workspace.rule_effective.setText(target.isoformat())
                cid = workspace.create_request("https://example.org/", target, authorized=True)
                payload = pipeline.events(cid)[0].payload
                self.assertEqual(payload["temporal_model"]["model_id"], "PIXEL_TRANSFORMATION_MODEL")
                self.assertEqual(payload["temporal_model"]["effective_at_utc"], target.isoformat())
                self.assertTrue(pipeline.registered_job(cid))
                self.assertEqual(cid, workspace.create_request("https://example.org/", target, authorized=True))
                workspace.temporal_model.setCurrentIndex(0)
                other = workspace.create_request("https://example.org/", target, authorized=True)
                self.assertNotEqual(cid, other)
                self.assertNotIn("temporal_model", pipeline.events(other)[0].payload)
            finally:
                workspace.timer.stop()
                workspace.close()

    def test_invalid_rule_cannot_submit(self):
        with TemporaryDirectory() as root:
            pipeline = CapturePipeline(SQLiteEventStore(Path(root)/"db.sqlite3"), root)
            workspace = FilesystemWorkspace(pipeline)
            try:
                workspace.temporal_model.setCurrentIndex(1)
                with self.assertRaises(ValueError):
                    workspace.create_request("https://example.org/", datetime.now(timezone.utc)+timedelta(days=1), authorized=True)
                self.assertFalse(pipeline.events())
            finally:
                workspace.timer.stop()
                workspace.close()

    def test_rule_record_time_tracks_completed_edited_rule(self):
        from unittest.mock import patch
        with TemporaryDirectory() as root:
            pipeline = CapturePipeline(SQLiteEventStore(Path(root)/"db.sqlite3"), root)
            workspace = FilesystemWorkspace(pipeline)
            try:
                workspace.temporal_model.setCurrentIndex(1)
                self.assertIsNone(workspace.rule_recorded_at)
                workspace.rule_reference.setText("rule:one")
                workspace.rule_effective.setText("2027-01-01T12:00:00+00:00")
                first = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
                with patch.object(pipeline.clock, "now_utc", return_value=first):
                    spec = workspace.selected_temporal_model()
                    self.assertEqual(spec["rule_recorded_at_utc"], first.isoformat())
                    self.assertEqual(spec, workspace.selected_temporal_model())
                workspace.rule_reference.setText("rule:two")
                self.assertIsNone(workspace.rule_recorded_at)
                later = first + timedelta(hours=1)
                with patch.object(pipeline.clock, "now_utc", return_value=later):
                    updated = workspace.selected_temporal_model()
                self.assertEqual(updated["rule_recorded_at_utc"], later.isoformat())
            finally:
                workspace.timer.stop()
                workspace.close()

    def test_swap_rule_is_persisted_and_scheduled(self):
        from tmo.application.temporal_models import SWAP
        with TemporaryDirectory() as root:
            pipeline = CapturePipeline(SQLiteEventStore(Path(root)/"db.sqlite3"), root)
            workspace = FilesystemWorkspace(pipeline)
            try:
                now = pipeline.clock.now_utc()
                target = now + timedelta(days=1)
                workspace.temporal_model.setCurrentIndex(workspace.temporal_model.findData(SWAP))
                workspace.rule_reference.setText("fixture:approved-swap")
                workspace.rule_effective.setText(target.isoformat())
                workspace.rule_recorded.setText(now.isoformat())
                cid = workspace.create_request("https://example.org/", target, authorized=True)
                spec = pipeline.events(cid)[0].payload["temporal_model"]
                self.assertEqual(spec["model_id"], SWAP)
                self.assertEqual(spec["rule_recorded_at_utc"], now.isoformat())
                self.assertEqual(spec["effective_at_utc"], target.isoformat())
                reopened = CapturePipeline(SQLiteEventStore(Path(root)/"db.sqlite3"), root)
                self.assertEqual(reopened.registered_job(cid).payload["target_utc"], target.isoformat())
                self.assertEqual(cid, workspace.create_request("https://example.org/", target, authorized=True))
                workspace.rule_recorded.setText((target + timedelta(days=1)).isoformat())
                with self.assertRaises(ValueError):
                    workspace.selected_temporal_model()
                workspace.rule_recorded.setText("2027-01-01T12:00:00")
                with self.assertRaises(ValueError):
                    workspace.selected_temporal_model()
            finally:
                workspace.timer.stop()
                workspace.close()
