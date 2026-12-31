"""Run the native Windows widget probe in a separate Qt process."""
import os
from pathlib import Path
import subprocess
import sys
import unittest


@unittest.skipUnless(sys.platform == "win32", "Windows native Qt required")
class PixelWorkspaceNativeTests(unittest.TestCase):
    def test_native_pixel_workspace_and_read_only_navigation(self):
        env = dict(os.environ, QT_QPA_PLATFORM="windows")
        env.pop("QT_QPA_FONTDIR", None)
        env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2]/"src")
        result = subprocess.run([sys.executable, "-m", "tests.integration.pixel_workspace_probe"],
                                env=env, capture_output=True, text=True, timeout=90)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn('"events_unchanged_by_navigation": true', result.stdout)
