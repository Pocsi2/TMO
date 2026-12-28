"""Interactive Windows demonstration of the Capture Workspace storage actions."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

os.environ["QT_QPA_PLATFORM"] = "windows"
os.environ["TMO_STORAGE_DEMO"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tests.integration.test_storage_visibility import StorageVisibilityTests
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

case = StorageVisibilityTests("test_selection_paths_and_clipboard")
case.setUp()
out = Path("work") / ("storage-windows-" + case.good)
out.mkdir(parents=True)
results = {}
try:
    case.select(case.good_folder / "Reconstructed.png")
    case.window.raise_()
    case.window.activateWindow()
    QTest.qWait(500)
    case.window.grab().save(str(out / "workspace.png"), "PNG")
    QTest.mouseClick(case.window.copy_path, Qt.LeftButton)
    assert case.app.clipboard().text() == str(case.good_folder / "Reconstructed.png")
    results["clipboard"] = "PASS"

    def explorer_has(path):
        command = "$s=New-Object -ComObject Shell.Application; @($s.Windows() | ForEach-Object { try { $_.Document.Folder.Self.Path } catch {} }) | ConvertTo-Json -Compress"
        for _ in range(25):
            QTest.qWait(250)
            p = subprocess.run(["powershell", "-NoProfile", "-Command", command],
                capture_output=True, text=True, timeout=10, check=True,
                creationflags=subprocess.CREATE_NO_WINDOW)
            try:
                values = json.loads(p.stdout or "[]")
            except ValueError:
                continue
            if isinstance(values, str):
                values = [values]
            if any(os.path.normcase(str(path)) == os.path.normcase(v) for v in values if isinstance(v, str)):
                return True
        return False

    for button, path, name in ((case.window.open_root, case.root, "storage_root"),
                               (case.window.open_folder, case.good_folder, "capture_folder")):
        QTest.mouseClick(button, Qt.LeftButton)
        assert "Open requested" in case.window.storage_feedback.text()
        results[name] = "PASS" if explorer_has(path) else "UNVERIFIED"
    QTest.mouseClick(case.window.open_projection, Qt.LeftButton)
    results["projection_shell"] = case.window.storage_feedback.text()
    results["projection_path"] = str(case.good_folder / "Reconstructed.png")
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def matching_viewers():
        found = []
        @callback_type
        def visit(hwnd, _):
            if user32.IsWindowVisible(hwnd):
                size = user32.GetWindowTextLengthW(hwnd)
                if size:
                    title = ctypes.create_unicode_buffer(size + 1)
                    user32.GetWindowTextW(hwnd, title, size + 1)
                    if "reconstructed.png" in title.value.lower():
                        found.append(title.value)
            return True
        user32.EnumWindows(visit, 0)
        return found
    viewers = []
    for _ in range(40):
        QTest.qWait(250)
        viewers = matching_viewers()
        if viewers:
            break
    results["projection_viewer_window"] = viewers if viewers else "UNVERIFIED"

    case.select(case.bad_folder)
    assert "No projection artifact has been materialized." in case.window.storage_text.toPlainText()
    assert not case.window.open_projection.isEnabled()
    results["blocked_selection"] = "PASS"
finally:
    (out / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    case.doCleanups()
print(json.dumps(results, indent=2))
if results.get("storage_root") != "PASS" or results.get("capture_folder") != "PASS" or results.get("projection_viewer_window") == "UNVERIFIED":
    sys.exit(1)
