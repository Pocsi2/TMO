"""Phase 2 immediate visual composition acceptance, without network access."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import time
import unittest
from unittest.mock import patch

from PySide6.QtWidgets import QApplication
from tmo.application.composition_service import CompositionService
from tmo.domain.temporal import CaptureRequest
from tmo.gui.composition_preview import render_preview
from tmo.gui.workspace import Workspace
from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class CompositionPreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_immediate_preview_restart_and_no_browser(self):
        with TemporaryDirectory() as directory, patch("playwright.sync_api.sync_playwright",
                side_effect=AssertionError("projection must not launch browser")), patch(
                "playwright.async_api.async_playwright", side_effect=AssertionError("no browser")):
            path = Path(directory) / "workspace.sqlite3"
            now = datetime.now(timezone.utc)
            request = CaptureRequest.create("https://example.org/", now, now + timedelta(days=3))
            store = SQLiteCompositionStore(SQLiteEventStore(path))
            start = time.perf_counter()
            first = CompositionService(store).create(request)
            image = render_preview(first)
            elapsed = time.perf_counter() - start
            self.assertGreater(elapsed, 0)
            self.assertFalse(image.isNull())
            self.assertEqual((image.width(), image.height()), (960, 520))
            self.assertEqual(first.nodes[0].state.value, "PENDING")
            reopened = SQLiteCompositionStore(SQLiteEventStore(path))
            recovered = reopened.versions(first.composition_id)[0]
            self.assertEqual(first, recovered)
            self.assertEqual(first.target_utc, recovered.target_utc)
            self.assertEqual(CompositionService(reopened).create(request), first)
            restored_image = render_preview(recovered)
            self.assertEqual(hashlib.sha256(image.constBits()).digest(),
                             hashlib.sha256(restored_image.constBits()).digest())
            window = Workspace(reopened.store)
            window.nav.setCurrentRow(len(window.pages)-1)
            self.assertEqual(window.composition_list.count(), 1)
            self.assertIsNotNone(window.composition_image.pixmap())
            self.assertFalse(window.composition_image.pixmap().isNull())
            window.close()

    def test_form_opens_preview_immediately(self):
        with TemporaryDirectory() as directory:
            window = Workspace(SQLiteEventStore(Path(directory) / "workspace.sqlite3"))
            window.url.setText("https://example.org/")
            window.target.setText((datetime.now(timezone.utc) + timedelta(days=3)).isoformat())
            window.submit()
            self.assertEqual(window.pages[window.nav.currentRow()], "Compositions")
            self.assertEqual(window.composition_list.count(), 1)
            self.assertFalse(window.composition_image.pixmap().isNull())
            window.close()
