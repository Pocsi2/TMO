"""Build a self-contained Windows onedir distribution with bundled Chromium."""
import json, os, subprocess, sys
from pathlib import Path
import playwright

root = Path(__file__).resolve().parents[1]
manifest = json.loads((Path(playwright.__file__).parent/"driver/package/browsers.json").read_text())
revision = next(b["revision"] for b in manifest["browsers"] if b["name"] == "chromium-headless-shell")
cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(Path(os.environ["LOCALAPPDATA"])/"ms-playwright")))
shell = cache / ("chromium_headless_shell-"+revision)
if not shell.is_dir():
    raise SystemExit("Install matching Chromium with: python -m playwright install chromium")
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
       "--name", "TMO", "--paths", str(root/"src"), "--collect-all", "playwright",
       "--add-data", str(shell)+";ms-playwright/"+shell.name,
       "--distpath", str(root/"dist"), "--workpath", str(root/"build"),
       "--specpath", str(root/"build"), str(root/"scripts/tmo_windows_entry.py")]
subprocess.run(cmd, cwd=root, check=True)
