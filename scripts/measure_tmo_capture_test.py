"""Sample the real Chromium dispatcher integration test process tree on the build host."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil

parser = argparse.ArgumentParser()
parser.add_argument("output", type=Path)
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
env = os.environ.copy()
env["PYTHONPATH"] = os.pathsep.join((str(root / "src"), str(root / "tests")))
command = [sys.executable, "-m", "unittest",
           "integration.test_phase10_dispatcher.DispatcherAcceptance.test_capture_reconcile_reopen_and_reject_duplicate"]
started = datetime.now(timezone.utc).isoformat()
begin = time.monotonic()
process = subprocess.Popen(command, cwd=root, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
peak, cpu, seen = 0, {}, set()
while process.poll() is None:
    try:
        parent = psutil.Process(process.pid)
        children = [parent] + parent.children(recursive=True)
    except psutil.Error:
        children = []
    rss = 0
    for child in children:
        try:
            identity = (child.pid, child.create_time())
            seen.add(identity)
            rss += child.memory_info().rss
            times = child.cpu_times()
            cpu[identity] = times.user + times.system
        except psutil.Error:
            pass
    peak = max(peak, rss)
    time.sleep(0.05)
elapsed = time.monotonic() - begin
remaining = 0
for pid, created in seen:
    try:
        if psutil.Process(pid).create_time() == created:
            remaining += 1
    except psutil.Error:
        pass
report = {"status": "PASS" if process.returncode == 0 and remaining == 0 else "FAIL",
          "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
          "started_at_utc": started, "test": command[2:], "elapsed_seconds": elapsed,
          "sample_interval_seconds": 0.05, "peak_tree_rss_bytes": peak,
          "sampled_cpu_seconds": sum(cpu.values()), "remaining_observed_processes": remaining,
          "exit_code": process.returncode,
          "scope": "Source dispatcher, real Chromium, loopback fixture; developer host. RSS may double-count shared memory and sampling may miss peaks."}
args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
if report["status"] != "PASS":
    raise SystemExit(1)
