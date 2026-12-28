"""Local v5 resource benchmark. Requires psutil for measurement only."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

import psutil


def measure(function, pid=None):
    started = time.perf_counter()
    stop = threading.Event()
    root = psutil.Process(pid or os.getpid())
    baseline = {}
    last = {}
    peak = 0
    def sample():
        nonlocal peak
        rss = 0
        try:
            processes = [root] + root.children(recursive=True)
        except psutil.Error:
            processes = []
        for process in processes:
            try:
                key = (process.pid, process.create_time())
                rss += process.memory_info().rss
                cpu = process.cpu_times()
                value = cpu.user + cpu.system
                if key not in baseline:
                    baseline[key] = value if process.pid == root.pid else 0
                last[key] = value
            except psutil.Error:
                pass
        peak = max(peak, rss)
    def sampler():
        while not stop.wait(.05):
            sample()
    sample()
    thread = threading.Thread(target=sampler, daemon=True)
    thread.start()
    try:
        result = function()
    finally:
        sample()
        stop.set()
        thread.join()
    elapsed = time.perf_counter()-started
    cpu = sum(max(0, value-baseline[key]) for key, value in last.items())
    return result, dict(elapsed_seconds=elapsed, peak_tree_rss_bytes=peak,
                        sampled_cpu_seconds=cpu, average_cpu_percent=100*cpu/elapsed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtGui import QImage, QColor
    from tmo.application.v5_pipeline import CapturePipeline
    from tmo.application.v5_reconstruction import SnapshotReconstruction
    from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
    metrics = {}
    _, metrics["idle"] = measure(lambda: time.sleep(1))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root/"trusted_operators.json").write_text('["benchmark"]')
        image = QImage(1280, 800, QImage.Format_RGB32)
        image.fill(QColor("#236ea0"))
        source = root/"fixture.png"
        image.save(str(source), "PNG")
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
        service = SnapshotReconstruction(pipeline)
        target = datetime.now(timezone.utc)+timedelta(days=7)
        service.registry.register(url="https://example.org/fixture", target=target.isoformat(),
            png=source, expected_sha256=digest, version="v1", operator="benchmark",
            provenance="Local deterministic benchmark fixture", viewport=(1280, 800))
        cid, metrics["request_persistence"] = measure(lambda: pipeline.submit("https://example.org/fixture", target))
        def reconstruct():
            pipeline.transition(cid, "Resolving")
            service.perform(cid)
        _, metrics["reconstruction"] = measure(reconstruct)
        def reopen():
            restored = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            restored.recover()
            assert restored.state(cid) == "RECONSTRUCTED"
        _, metrics["restart_recovery"] = measure(reopen)
    # Measure a real Chromium fixture test in a separate process tree.
    process = subprocess.Popen([sys.executable, "-m", "unittest", "discover", "-s", "tests/integration",
        "-t", "tests", "-p", "test_v5_observation.py", "-q"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    _, metrics["physical_browser_fixture"] = measure(process.wait, process.pid)
    if process.returncode:
        raise RuntimeError("Physical browser fixture failed")
    report = dict(timestamp_utc=datetime.now(timezone.utc).isoformat(), platform=platform.platform(),
        python=platform.python_version(), sqlite=sqlite3.sqlite_version, host_ram_bytes=psutil.virtual_memory().total,
        sampling_seconds=.05, metrics=metrics,
        limitations=["RSS sums may double count shared pages", "CPU is sampled and may miss short-lived processes",
                     "Browser measurement includes fixture setup, two captures and test teardown",
                     "This host is not certified as a 4 GB target machine"])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
