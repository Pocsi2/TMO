"""Build a self-contained Windows onedir distribution with bundled Chromium."""
import hashlib, json, os, platform, subprocess, sys
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path
import playwright

root = Path(__file__).resolve().parents[1]

def git_output(*args):
    return subprocess.check_output(["git", *args], cwd=root, text=True).strip()

source_before = git_output("rev-parse", "HEAD")
dirty_before = bool(git_output("status", "--porcelain"))
started_at = datetime.now(timezone.utc).isoformat()
manifest = json.loads((Path(playwright.__file__).parent/"driver/package/browsers.json").read_text())
revision = next(b["revision"] for b in manifest["browsers"] if b["name"] == "chromium-headless-shell")
cache = Path(os.environ.get("PLAYWRIGHT_BROWSERS_PATH", str(Path(os.environ["LOCALAPPDATA"])/"ms-playwright")))
shell = cache / ("chromium_headless_shell-"+revision)
if not shell.is_dir():
    raise SystemExit("Install matching Chromium with: python -m playwright install chromium")
(root/"build"/"tmo-next").mkdir(parents=True, exist_ok=True)
dist_root = Path(os.environ.get("TMO_DIST_DIR", str(root/"dist"))).resolve()
cmd = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
       "--name", "TMO-NEXT", "--paths", str(root/"src"), "--collect-all", "playwright",
       "--add-data", str(shell)+";ms-playwright/"+shell.name,
       "--distpath", str(dist_root), "--workpath", str(root/"build"),
       "--specpath", str(root/"build"), str(root/"scripts/tmo_next_windows_entry.py")]
subprocess.run(cmd, cwd=root, check=True)
exe = dist_root / "TMO-NEXT" / "TMO-NEXT.exe"
source_after = git_output("rev-parse", "HEAD")
manifest = {
    "product": "TMO NEXT v5", "source_commit": source_before, "source_commit_after": source_after,
    "working_tree_dirty_before": dirty_before,
    "working_tree_dirty_after": bool(git_output("status", "--porcelain")),
    "started_at_utc": started_at, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
    "command": "python scripts/build_tmo_windows.py",
    "platform": platform.platform(), "python": platform.python_version(),
    "pyinstaller": version("pyinstaller"), "playwright": version("playwright"),
    "executable_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
}
(exe.parent / "BUILD_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
