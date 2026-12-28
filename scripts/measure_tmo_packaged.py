"""Measure packaged offline smoke with sampled process-tree resources."""
import argparse, hashlib, json, subprocess, time
from pathlib import Path
import psutil

parser = argparse.ArgumentParser()
parser.add_argument("executable", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
exe = args.executable.resolve()
smoke = args.output.resolve().with_suffix(".smoke.json")
started = time.monotonic()
process = subprocess.Popen([str(exe), "--smoke", str(smoke)])
peak = 0
cpu = {}
while process.poll() is None:
    try:
        parent = psutil.Process(process.pid)
        tree = [parent] + parent.children(recursive=True)
    except psutil.Error:
        tree = []
    memory = 0
    for child in tree:
        try:
            memory += child.memory_info().rss
            times = child.cpu_times()
            cpu[(child.pid, child.create_time())] = times.user + times.system
        except psutil.Error:
            pass
    peak = max(peak, memory)
    time.sleep(0.1)
elapsed = time.monotonic() - started
if process.returncode != 0 or not smoke.is_file():
    raise SystemExit("Packaged smoke failed")
result = json.loads(smoke.read_text(encoding="utf-8"))
report = {"status": result["status"], "executable_sha256": hashlib.sha256(exe.read_bytes()).hexdigest(),
    "elapsed_smoke_seconds": elapsed, "peak_sampled_tree_rss_bytes": peak,
    "sampled_tree_cpu_seconds": sum(cpu.values()), "sample_interval_seconds": 0.1,
    "method": "psutil process tree RSS sum; shared memory may be counted twice; short peaks may be missed",
    "smoke": result, "limitations": "Developer Windows host; smoke duration includes browser startup and shutdown"}
args.output.write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
