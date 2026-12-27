"""Loopback Chromium benchmark. Run from any directory with an explicit JSON output path."""
import asyncio
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import platform
from statistics import median
import sys
import tempfile
import threading
import time
import tracemalloc
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
from integration.test_playwright_capture import _LocalFixtureCapture, _seed_scheduled_request
from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.access_forensics import ForensicSession
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/asset"):
            body, content_type = b'<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8"/></svg>', "image/svg+xml"
        else:
            images = "".join(f'<img src="/asset?i={i}">' for i in range(12))
            body, content_type = f"<!doctype html><html><body>{images}</body></html>".encode(), "text/html"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class CountedStore(SQLiteEventStore):
    def __init__(self, path):
        self.dml = 0
        self.lock = threading.Lock()
        super().__init__(path)

    def _connect(self):
        connection = super()._connect()
        def trace(sql):
            if sql.lstrip().split(" ", 1)[0].upper() in {"INSERT", "UPDATE", "DELETE", "REPLACE"}:
                with self.lock:
                    self.dml += 1
        connection.set_trace_callback(trace)
        return connection


async def sample(root, port, enabled):
    store = CountedStore(root / "events.sqlite")
    now = datetime.now(timezone.utc)
    window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
    request, attempt = str(uuid4()), str(uuid4())
    _seed_scheduled_request(store, request, f"http://127.0.0.1:{port}/", window)
    workflow = FactualCaptureWorkflow(CaptureWorker(_LocalFixtureCapture(MediaStore(root / "media"), port)),
                                     store, diagnostics_enabled=enabled)
    handler_ns = 0
    handler_calls = 0
    original_record = ForensicSession.record
    def measured_record(self, stage, *args, **kwargs):
        nonlocal handler_ns, handler_calls
        start = time.perf_counter_ns()
        try:
            return original_record(self, stage, *args, **kwargs)
        finally:
            if stage.startswith("resource_") or stage == "page_error":
                handler_ns += time.perf_counter_ns() - start
                handler_calls += 1
    store.dml = 0
    before_tasks = set(asyncio.all_tasks())
    loop = asyncio.get_running_loop()
    previous_handler = loop.get_exception_handler()
    unhandled = []
    loop.set_exception_handler(lambda _, context: unhandled.append(type(context.get("exception")).__name__))
    tracemalloc.start()
    cpu = time.process_time()
    start = time.perf_counter()
    try:
        with patch.object(ForensicSession, "record", measured_record):
            result = await workflow.capture_when_due(request, attempt)
        elapsed = time.perf_counter() - start
        cpu = time.process_time() - cpu
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    await asyncio.sleep(0.05)
    pending = len(set(asyncio.all_tasks()) - before_tasks)
    loop.set_exception_handler(previous_handler)
    events = [e.envelope for e in store.list_events() if e.envelope.aggregate_id == request]
    diagnostic = [e for e in events if e.event_type in {"ForensicSessionStarted", "DiagnosticEvidenceRecorded",
                  "ForensicSessionCompleted", "AccessFailureFingerprintGenerated", "RootCauseAssessmentRecorded"}]
    return {"enabled": enabled, "elapsed_s": elapsed, "python_cpu_s": cpu, "python_peak_bytes": peak,
            "sql_dml_statements": store.dml, "diagnostic_events": len(diagnostic),
            "diagnostic_payload_bytes": sum(len(json.dumps(dict(e.payload), sort_keys=True).encode()) for e in diagnostic),
            "resource_record_calls": handler_calls, "resource_record_ms": handler_ns / 1e6,
            "pending_tasks_after_cleanup": pending, "unhandled_loop_errors": len(unhandled),
            "observation_created": result is not None}


def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python scripts/benchmark_phase_6_2.py <report.json>")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    results = []
    try:
        with tempfile.TemporaryDirectory() as temporary:
            for pair in range(3):
                for enabled in ((False, True) if pair % 2 == 0 else (True, False)):
                    root = Path(temporary) / f"{pair}-{enabled}"
                    root.mkdir()
                    results.append(asyncio.run(sample(root, server.server_port, enabled)))
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    keys = ("elapsed_s", "python_cpu_s", "python_peak_bytes", "sql_dml_statements", "diagnostic_events",
            "diagnostic_payload_bytes", "resource_record_calls", "resource_record_ms")
    summary = {str(enabled).lower(): {key: median(r[key] for r in results if r["enabled"] == enabled)
               for key in keys} for enabled in (False, True)}
    baseline, observed = summary["false"], summary["true"]
    budgets = {"elapsed_s_max": baseline["elapsed_s"] + max(0.5, baseline["elapsed_s"] * 0.25),
               "python_cpu_s_max": baseline["python_cpu_s"] + max(0.5, baseline["python_cpu_s"] * 0.5),
               "python_peak_bytes_max": baseline["python_peak_bytes"] + 16 * 1024 * 1024,
               "sql_dml_statements_max": baseline["sql_dml_statements"] + 576,
               "diagnostic_events_max": 258, "diagnostic_payload_bytes_max": 256 * 1024,
               "resource_record_ms_max": 256}
    checks = {key: observed[key.removesuffix("_max")] <= limit for key, limit in budgets.items()}
    checks["cleanup"] = all(r["pending_tasks_after_cleanup"] == 0 for r in results)
    checks["no_unhandled_loop_errors"] = all(r["unhandled_loop_errors"] == 0 for r in results)
    checks["no_duplicate_resource_listeners"] = all(r["resource_record_calls"] == 39 for r in results if r["enabled"])
    checks["hard_persistence_bounds"] = all(r["diagnostic_events"] <= budgets["diagnostic_events_max"] and
                                           r["diagnostic_payload_bytes"] <= budgets["diagnostic_payload_bytes_max"]
                                           for r in results)
    checks["observations"] = all(r["observation_created"] for r in results)
    checks["disabled_has_no_diagnostics"] = all(r["diagnostic_events"] == 0 for r in results if not r["enabled"])
    checks["enabled_has_diagnostics"] = all(r["diagnostic_events"] > 0 for r in results if r["enabled"])
    report = {"schema": "tmo.phase6_2.benchmark.v1", "timestamp_utc": datetime.now(timezone.utc).isoformat(),
              "platform": platform.platform(), "python": platform.python_version(), "pairs": 3,
              "fixture": "loopback HTML with 12 SVG resources", "samples": results, "medians": summary,
              "budgets": budgets, "checks": checks, "status": "PASS" if all(checks.values()) else "FAIL",
              "limitations": ["CPU and traced memory cover Python only, excluding Chromium and Playwright processes",
                              "SQL DML counts statements, not physical disk writes",
                              "Resource timing covers diagnostic record processing only",
                              "Budgets are provisional for this machine and fixture"]}
    Path(sys.argv[1]).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"status": report["status"], "medians": summary, "checks": checks}, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
