"""Measure local Phase 12 operations on isolated fixture data."""
import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
import tracemalloc

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QColor, QImage
from tmo.application.browser_execution import browser_execution_lock
from tmo.application.pixel_decomposition import png_bytes
from tmo.application.pixel_projection import create_pixel_projection
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


def measure(function):
    start = perf_counter()
    result = function()
    return result, round((perf_counter() - start) * 1000, 3)


def main():
    tracemalloc.start()
    with TemporaryDirectory() as directory:
        root = Path(directory)
        now = datetime.now(timezone.utc)
        pipeline = CapturePipeline(SQLiteEventStore(root / "fixture.sqlite3"), root)
        target = now + timedelta(days=2)
        _, write_ms = measure(lambda: [pipeline.submit("https://example.org/", target,
                                      request_reconstruction=False) for _ in range(12)])
        events, scan_ms = measure(pipeline.events)
        _, recovery_ms = measure(pipeline.recover)
        def acquire():
            acquired = browser_execution_lock.acquire(timeout=1)
            if acquired:
                browser_execution_lock.release()
            return acquired
        acquired, lock_ms = measure(acquire)
        image = QImage(1280, 800, QImage.Format_RGB32)
        image.fill(QColor("#238b85"))
        source = png_bytes(image)
        (output, evidence), projection_ms = measure(lambda: create_pixel_projection(
            root, "fixture", "source", target.isoformat(), source, now, now))
        _, peak = tracemalloc.get_traced_memory()
        report = dict(requests=12, events=len(events), request_write_ms=write_ms,
            event_scan_ms=scan_ms, recovery_ms=recovery_ms, uncontended_browser_lock_ms=lock_ms,
            lock_acquired=acquired, fixture_projection_ms=projection_ms,
            python_traced_peak_bytes=peak, filesystem_bytes=sum(
                p.stat().st_size for p in root.rglob("*") if p.is_file()),
            projection_sha256=hashlib.sha256(output).hexdigest(),
            selected_regions=len(evidence["selected_versions"]),
            browser_execution="NOT_RUN", native_memory="NOT_MEASURED")
        print(json.dumps(report, indent=2))
    tracemalloc.stop()


if __name__ == "__main__":
    main()
