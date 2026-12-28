"""Measure a packaged Windows GUI lifecycle in an isolated temporary data directory."""
import argparse
import base64
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile
import time

import psutil


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--idle-seconds", type=float, default=5)
    args = parser.parse_args()
    if os.name != "nt" or not 1 <= args.idle_seconds <= 60:
        raise SystemExit("Windows and an idle duration from 1 to 60 seconds are required")
    exe = args.executable.resolve()
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    user32.EnumWindows.argtypes = [callback_type, wintypes.LPARAM]
    user32.IsWindowVisible.argtypes = [wintypes.HWND]
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]

    def windows(pid):
        found = []
        @callback_type
        def visit(hwnd, _):
            owner = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
            if owner.value == pid and user32.IsWindowVisible(hwnd):
                found.append(hwnd)
            return True
        user32.EnumWindows(visit, 0)
        return found

    def disk_bytes(root):
        return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())

    def acl_summary(path):
        # Record broad access only. Do not export account names or SIDs.
        command = r"""
$ErrorActionPreference = 'Stop'
$acl = Get-Acl -LiteralPath $env:TMO_PROBE_DATA
$broad = @('S-1-1-0','S-1-5-32-545','S-1-5-11')
$rules = $acl.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier])
$allowed = @($rules | Where-Object {
    $_.AccessControlType -eq 'Allow' -and $_.IdentityReference.Value -in $broad
})
@{ inheritance_protected=$acl.AreAccessRulesProtected
   broad_allow_rules=$allowed.Count
   broad_write_rules=@($allowed | Where-Object { ([int]$_.FileSystemRights -band 852246) -ne 0 }).Count
} | ConvertTo-Json -Compress
"""
        env = os.environ.copy()
        env["TMO_PROBE_DATA"] = str(path)
        # Windows PowerShell must initialize its own module search paths.
        env.pop("PSModulePath", None)
        encoded = base64.b64encode(command.encode("utf-16le")).decode("ascii")
        shell = shutil.which("pwsh") or shutil.which("powershell")
        if not shell:
            raise RuntimeError("PowerShell is required for ACL measurement")
        result = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                                env=env, capture_output=True, text=True, timeout=15)
        if result.returncode:
            raise RuntimeError("ACL probe failed: " + result.stderr.replace(str(path), "<data>")[:600])
        return json.loads(result.stdout)

    started_utc = datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix="tmo-lifecycle-") as tmp:
        root = Path(tmp)
        env = os.environ.copy()
        env["LOCALAPPDATA"] = str(root)
        started = time.monotonic()
        process = subprocess.Popen([str(exe)], env=env)
        samples, cpu, seen = [], {}, {}
        try:
            handles = []
            while time.monotonic() - started < 30 and process.poll() is None:
                handles = windows(process.pid)
                if handles:
                    break
                time.sleep(0.1)
            if not handles:
                raise RuntimeError("GUI window did not become visible within 30 seconds")
            startup = time.monotonic() - started
            idle_start = time.monotonic()
            while time.monotonic() - idle_start < args.idle_seconds:
                parent = psutil.Process(process.pid)
                for child in [parent] + parent.children(recursive=True):
                    try:
                        ident = (child.pid, child.create_time())
                        seen[ident] = child
                        times = child.cpu_times()
                        cpu[ident] = times.user + times.system
                    except psutil.Error:
                        pass
                samples.append(sum(p.memory_info().rss for p in seen.values() if p.is_running()))
                time.sleep(0.1)
            data_exists = (root / "TMO" / "tmo.sqlite3").is_file()
            size = disk_bytes(root / "TMO") if data_exists else 0
            acl = {name: acl_summary(root / "TMO" / relative)
                   for name, relative in (("directory", "."), ("database", "tmo.sqlite3"))} if data_exists else {}
            shutdown_start = time.monotonic()
            for handle in handles:
                if not user32.PostMessageW(handle, 0x0010, 0, 0):
                    raise RuntimeError("Could not request window close")
            process.wait(timeout=20)
            shutdown = time.monotonic() - shutdown_start
            remaining = sum(p.is_running() for p in seen.values())
            report = {"status": "PASS" if process.returncode == 0 and data_exists and not remaining else "FAIL",
                "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"],
                    cwd=Path(__file__).resolve().parents[1], text=True).strip(),
                "started_at_utc": started_utc, "executable_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
                "platform": platform.platform(), "physical_ram_bytes": psutil.virtual_memory().total,
                "startup_visible_window_seconds": startup, "idle_seconds": args.idle_seconds,
                "idle_peak_tree_rss_bytes": max(samples), "sampled_tree_cpu_seconds": sum(cpu.values()),
                "sample_interval_seconds": 0.1, "isolated_database_created": data_exists,
                "data_bytes_before_close": size, "data_bytes_after_close": disk_bytes(root / "TMO") if data_exists else 0,
                "isolated_data_acl_summary": acl,
                "shutdown_seconds": shutdown, "exit_code": process.returncode, "observed_processes_remaining": remaining,
                "limitations": "Developer host; window visibility is a startup proxy. RSS may double-count shared memory. No capture or clean VM validation."}
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        if report["status"] != "PASS":
            raise SystemExit(1)


if __name__ == "__main__":
    main()
