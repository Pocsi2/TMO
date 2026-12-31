"""Sequential loopback provider benchmark. No external sources are contacted."""
import asyncio
import ctypes
import json
import os
import platform
import sqlite3
import statistics
import struct
import sys
import tempfile
import threading
import time
import tracemalloc
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4
from zlib import compress, crc32

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from tmo.application.observation_orchestrator import ObservationOrchestrator
from tmo.application.projection_service import ProjectionService
from tmo.application.source_planning import SourceAdapterRegistry, SourceCapabilityRegistry, SourcePlanner
from tmo.domain.events import EventEnvelope
from tmo.domain.provider_contracts import AuthorizationState, ObservationType as Kind, ProviderRequest
from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.capture_fence import CaptureFence
from tmo.infrastructure.egress_proxy import PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.browser import BrowserObservationProvider
from tmo.infrastructure.observation_providers.http import HttpObservationProvider, PinnedHttpClient
from tmo.infrastructure.observation_providers.manual import ManualSubmission, ManualVisualObservationProvider
from tmo.infrastructure.observation_providers.structured import AuthorizedApiObservationProvider, SearchDiscoveryProvider
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.domain.clocks import SystemPhysicalClock


def process_memory():
    """Sample working sets for this process and descendants on Windows."""
    if os.name != "nt":
        return None
    from ctypes import wintypes as w
    class Entry(ctypes.Structure):
        _fields_ = [("size", w.DWORD), ("usage", w.DWORD), ("pid", w.DWORD),
                    ("heap", ctypes.c_size_t), ("module", w.DWORD), ("threads", w.DWORD),
                    ("parent", w.DWORD), ("priority", w.LONG), ("flags", w.DWORD), ("exe", w.WCHAR * 260)]
    class Counters(ctypes.Structure):
        _fields_ = [("cb", w.DWORD), ("faults", w.DWORD)] + [
            (name, ctypes.c_size_t) for name in ("peak", "working", "paged_peak", "paged", "nonpaged_peak",
                                                "nonpaged", "pagefile", "pagefile_peak")]
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    psapi = ctypes.WinDLL("psapi", use_last_error=True)
    kernel.CreateToolhelp32Snapshot.restype = w.HANDLE
    kernel.CreateToolhelp32Snapshot.argtypes = [w.DWORD, w.DWORD]
    kernel.Process32FirstW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    kernel.Process32NextW.argtypes = [w.HANDLE, ctypes.POINTER(Entry)]
    kernel.OpenProcess.restype = w.HANDLE
    kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    psapi.GetProcessMemoryInfo.argtypes = [w.HANDLE, ctypes.POINTER(Counters), w.DWORD]
    snapshot = kernel.CreateToolhelp32Snapshot(2, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        return None
    parents = {}
    try:
        entry = Entry()
        entry.size = ctypes.sizeof(entry)
        ok = kernel.Process32FirstW(snapshot, ctypes.byref(entry))
        while ok:
            parents[entry.pid] = entry.parent
            ok = kernel.Process32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    descendants = {os.getpid()}
    while True:
        expanded = descendants | {pid for pid, parent in parents.items() if parent in descendants}
        if expanded == descendants:
            break
        descendants = expanded
    total = own = 0
    for pid in descendants:
        handle = kernel.OpenProcess(0x1000 | 0x0010, False, pid)
        if not handle:
            continue
        try:
            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            if psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                total += counters.working
                if pid == os.getpid():
                    own = counters.working
        finally:
            kernel.CloseHandle(handle)
    return own, total


async def measure(operation):
    baseline = process_memory()
    peaks = list(baseline or (0, 0))
    stop = threading.Event()
    def sample():
        while not stop.wait(0.02):
            value = process_memory()
            if value:
                peaks[0] = max(peaks[0], value[0])
                peaks[1] = max(peaks[1], value[1])
    tracemalloc.start()
    thread = threading.Thread(target=sample, daemon=True)
    thread.start()
    start = time.perf_counter()
    try:
        value = operation()
        if hasattr(value, "__await__"):
            value = await value
        elapsed = (time.perf_counter() - start) * 1000
        _, peak = tracemalloc.get_traced_memory()
    finally:
        stop.set()
        thread.join()
        tracemalloc.stop()
    return value, {"elapsed_ms": round(elapsed, 3), "python_traced_peak_bytes": peak,
                   "windows_working_set_baseline_bytes": baseline,
                   "windows_working_set_peak_bytes": peaks if baseline else None,
                   "working_set_order": ["python", "process_tree"]}


def png():
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc32(kind + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b""))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        content = {"/api": b'{"value":12}', "/search": b'{"results":[{"url":"http://localhost/fixture"}]}'}.get(
            self.path.split("?")[0], b"<!doctype html><h1>Local benchmark fixture</h1>")
        self.send_response(200)
        self.send_header("Content-Type", "application/json" if self.path.startswith(("/api", "/search")) else "text/html")
        self.end_headers()
        self.wfile.write(content)

    def log_message(self, *args):
        pass


async def run(root, port):
    origin = f"http://127.0.0.1:{port}"
    class LocalProxy(PinnedEgressProxy):
        HTTP_PORTS = {port}
        async def _resolve_public(self, host, requested_port):
            if host != "127.0.0.1" or requested_port != port:
                raise PermissionError("benchmark is loopback only")
            return ("127.0.0.1",)
    def guard(self, url):
        if not url.startswith(origin + "/"):
            raise PermissionError("benchmark is loopback only")
    clock = SystemPhysicalClock()
    store = SQLiteEventStore(root / "events.sqlite")
    artifacts = ProviderArtifactStore(root / "blobs")
    kinds = {"http": Kind.HTTP_DOCUMENT, "browser": Kind.BROWSER_SCREENSHOT,
             "authorized-api": Kind.STRUCTURED_API_OBSERVATION, "manual-visual": Kind.MANUAL_SCREENSHOT,
             "search-discovery": Kind.SEARCH_DISCOVERY}
    caps = [SourceCapability("loopback", origin, name, "1", kind, TechnicalCapability.SOURCE_ADDRESSABLE,
                             1, 0, 3600) for name, kind in kinds.items()]
    grants = [SourceAuthorization("loopback", name, kind, origin + "/", True, AuthorizationState.VERIFIED,
                                  "local-fixture", retention_seconds=3600) for name, kind in kinds.items()]
    sources = SourceCapabilityRegistry(caps, grants, clock=clock)
    client = PinnedHttpClient(store, sources.authorizer("http"), clock, proxy_factory=LocalProxy)
    def auth(name):
        return sources.authorizer(name)
    providers = {
        "http": HttpObservationProvider(client, auth("http"), artifacts),
        "browser": BrowserObservationProvider(store, MediaStore(root / "media"), auth("browser"), artifacts),
        "authorized-api": AuthorizedApiObservationProvider(client, auth("authorized-api"), artifacts,
            endpoint=origin + "/api", api_identity="local-fixture", api_version="1", validate_schema=lambda x: x),
        "manual-visual": ManualVisualObservationProvider(auth("manual-visual"), artifacts, store, lambda op, ref: op == "operator"),
        "search-discovery": SearchDiscoveryProvider(client, auth("search-discovery"), artifacts,
            endpoint=origin + "/search", service_name="local-fixture", query="fixture", parse_results=lambda x: x["results"]),
    }
    # The client checks each provider's scoped authorization for its own request.
    # Separate clients avoid sharing an adapter's authorization callback.
    for name in ("authorized-api", "search-discovery"):
        providers[name].client = PinnedHttpClient(store, auth(name), clock, proxy_factory=LocalProxy)
    adapters = SourceAdapterRegistry(providers.values())
    planner = SourcePlanner(sources, adapters, clock=clock)
    def request(kind):
        now = clock.now_utc()
        capture = CaptureRequest.create(origin + "/page", now - timedelta(days=1), now)
        ProjectionService(store).commit_request(capture)
        return ProviderRequest(str(capture.request_id), capture.original_url, capture.target_utc, kind)
    results = {}
    evidence = {}
    with patch("tmo.infrastructure.observation_providers.browser.ScopedPlaywrightCapture._proxy", lambda _: LocalProxy()),          patch("tmo.infrastructure.observation_providers.browser.ScopedBrowserGuard.validate_url", guard):
        for name, provider in providers.items():
            req = request(kinds[name])
            if name == "manual-visual":
                submission = ManualSubmission("operator", "local-fixture", req.requested_url, clock.now_utc(), png(),
                                              "Controlled benchmark image")
                operation = lambda p=provider, r=req, s=submission: p.observe(r, s)
            else:
                operation = lambda p=provider, r=req: p.observe(r)
            evidence[name], results[name] = await measure(operation)
    browser_events = [e.envelope for e in store.list_events()
                      if e.envelope.aggregate_id == evidence["browser"].capture_id]
    durations = {}
    for event in browser_events:
        if event.event_type == "DiagnosticEvidenceRecorded" and event.payload.get("duration_ms") is not None:
            stage = event.payload.get("stage")
            if stage in {"browser_launch", "screenshot", "storage_and_hash_verification"}:
                durations.setdefault(stage, []).append(event.payload["duration_ms"])
    req = request(Kind.HTTP_DOCUMENT)
    orchestrator = ObservationOrchestrator(store, planner, adapters, clock=clock)
    _, orchestration = await measure(lambda: orchestrator.observe(req))
    _, recovery = await measure(lambda: CaptureFence(store, clock).recover_media(req.capture_id, artifacts))
    planning = []
    transactions = []
    for i in range(25):
        start = time.perf_counter()
        planner.plan(req)
        planning.append((time.perf_counter() - start) * 1000)
        start = time.perf_counter()
        store.append(EventEnvelope(uuid4(), "BenchmarkTransaction", "benchmark", 1, clock.now_utc(), {}, "benchmark"))
        transactions.append((time.perf_counter() - start) * 1000)
    content = artifacts.get(evidence["http"].artifact_reference)
    before = sum(p.stat().st_size for p in artifacts.root.rglob("*") if p.is_file())
    _, staging = await measure(lambda: artifacts.stage_evidence(evidence["http"].capture_id, str(uuid4()),
        Kind.HTTP_DOCUMENT, content, evidence["http"].provenance_reference))
    after = sum(p.stat().st_size for p in artifacts.root.rglob("*") if p.is_file())
    def stats(values):
        return {"samples": len(values), "median_ms": round(statistics.median(values), 3),
                "max_ms": round(max(values), 3)}
    return {"providers": results, "browser_diagnostic_ms": durations, "orchestration": orchestration,
            "recovery_verification": recovery, "artifact_staging": staging, "artifact_storage_delta_bytes": after - before,
            "staged_content_bytes": len(content), "planner": stats(planning), "sqlite_append": stats(transactions)}


def main():
    output = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/phase-gates/PHASE_6_3_MOVEMENT_12_BENCHMARK.json"
    head = __import__("subprocess").check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    started = datetime.now(timezone.utc).isoformat()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with tempfile.TemporaryDirectory() as root:
            measurements = asyncio.run(run(Path(root), server.server_port))
        report = {"status": "PASS", "git_head": head, "started_at_utc": started,
                  "finished_at_utc": datetime.now(timezone.utc).isoformat(), "platform": platform.platform(),
                  "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                  "external_network": "NOT_USED", "browser_workers": 1, "measurements": measurements,
                  "limitations": ["One sequential run per provider on loopback; timings are environment dependent",
                    "Working set samples may miss short peaks and include shared pages more than once",
                    "Python tracemalloc excludes native allocations; Windows tree sampling is approximate",
                    "No external latency or sustained load was measured"]}
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {output}")

if __name__ == "__main__":
    main()
