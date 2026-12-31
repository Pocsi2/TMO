"""Native Qt probe using an isolated local Chromium fixture."""
import hashlib
import json
import os
from pathlib import Path
import shutil
from unittest.mock import patch

from PySide6.QtCore import Qt, QCoreApplication, QEvent
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from tests.integration.test_temporal_projection import TemporalProjectionTests, Page
from tmo.application.v5_observation import ObservationService
from tmo.gui.temporal_navigator import TemporalNavigator
from tmo.gui.v5_workspace import FilesystemWorkspace
from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture


def main():
    app = QApplication([])
    app.setQuitOnLastWindowClosed(False)
    assert app.platformName() == "windows", app.platformName()
    fixture = TemporalProjectionTests("test_pixel_projection_on_text_page_replays_without_dom_adapter")
    fixture.setUp()
    window = navigator = None
    try:
        cid, target = fixture.submit(120)
        fixture.project(cid)
        folder = fixture.pipeline.materialize(cid)
        projection = (folder/"projection/projection.png").read_bytes()
        source = (folder/"projection/source.png").read_bytes()
        window = FilesystemWorkspace(fixture.pipeline)
        window.timer.stop()
        visible = os.environ.get("TMO_NATIVE_VISIBLE") == "1"
        window.setAttribute(Qt.WA_DontShowOnScreen, not visible)
        window.show()
        app.processEvents()
        window.select_file(window.model.index(str(folder)))
        assert "Composición: MATERIALIZED" in window.artifact_metadata.text()
        assert "Archivo fuente:" in window.artifact_metadata.text()
        assert str(folder/"projection/projection.png").lower() in window.artifact_metadata.text().lower()
        expected = QPixmap()
        assert expected.loadFromData(projection, "PNG")
        width = window.image_scroll.viewport().width()
        if expected.width() > width:
            expected = expected.scaledToWidth(width, Qt.SmoothTransformation)
        assert window.image.pixmap().toImage() == expected.toImage()
        evidence_dir = os.environ.get("TMO_UI_EVIDENCE")
        if evidence_dir:
            dest = Path(evidence_dir)
            dest.mkdir(parents=True, exist_ok=True)
            assert window.grab().save(str(dest/"capture-workspace.png"), "PNG")

        Page.version = 2
        fixture.clock.monotonic_anchor -= (target-fixture.clock.now_utc()).total_seconds()
        fixture.pipeline.poll_schedule()
        service = ObservationService(fixture.pipeline)
        service.dispatch(cid)
        service.reconcile(cid)
        assert json.loads((folder/"manifest.json").read_text())["reconciliation"] == "RECONCILED"
        before = len(fixture.pipeline.store.list_events())
        with patch.object(ScopedPlaywrightCapture, "capture", side_effect=AssertionError("UI triggered capture")) as browser:
            navigator = TemporalNavigator(fixture.pipeline, cid)
            navigator.setAttribute(Qt.WA_DontShowOnScreen, not visible)
            navigator.show()
            app.processEvents()
            navigator.version.setCurrentIndex(0)
            navigator.evidence.setVisible(True)
            if evidence_dir:
                assert navigator.grab().save(str(dest/"temporal-projection.png"), "PNG")
            assert navigator.source_button.isEnabled()
            navigator.source_button.click()
            assert hashlib.sha256(source).hexdigest() in navigator.info.text()
            navigator.native_size.setChecked(True)
            assert navigator.image.pixmap().width() == 1280
            navigator.version_button.click()
            navigator.version.setCurrentIndex(1)
            assert "OBSERVED" in navigator.info.text()
            navigator.version.setCurrentIndex(2)
            assert navigator.difference_button.isEnabled()
            navigator.difference_button.click()
            assert "Mapa de diferencias" in navigator.info.text()
            navigator.version_button.click()
            assert "RECONCILED" in navigator.info.text()
            navigator.native_size.setChecked(False)
            navigator.evidence.setVisible(True)
            if evidence_dir:
                assert navigator.grab().save(str(dest/"temporal-navigator.png"), "PNG")
            navigator.cutoff.setText(navigator.versions[0]["recorded_at_utc"])
            navigator.seek()
            assert navigator.version.count() == 1
            assert not navigator.difference_button.isEnabled()
            browser.assert_not_called()
        assert len(fixture.pipeline.store.list_events()) == before
        if visible:
            from PySide6.QtCore import QTimer
            navigator.version.setCurrentIndex(0)
            navigator.evidence.setVisible(True)
            navigator.show()
            navigator.raise_()
            navigator.activateWindow()
            QTimer.singleShot(20000, app.quit)
            app.exec()
        proof = {"status": "PASS", "platform": app.platformName(), "capture_id": cid,
                 "projection_sha256": hashlib.sha256(projection).hexdigest(),
                 "events_unchanged_by_navigation": True}
        if evidence_dir:
            archive = dest/cid/"store"
            for name in ("captures", "pixel_regions", "pixel_versions"):
                shutil.copytree(fixture.root/name, archive/name, dirs_exist_ok=True)
            proof["artifact_archive"] = str(archive)
            (dest/"probe.json").write_text(json.dumps(proof, indent=2), encoding="utf-8")
        print(json.dumps(proof), flush=True)
    finally:
        from shiboken6 import isValid
        if navigator and isValid(navigator):
            navigator.close()
        if window and isValid(window):
            window.close()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        app.processEvents()
        fixture.doCleanups()


if __name__ == "__main__":
    main()
