from __future__ import annotations

import asyncio
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4

from integration.test_playwright_capture import _LocalFixtureCapture
from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow
from tmo.application.projection_service import ProjectionService
from tmo.application.reconciliation import ReconciliationService
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


ROOT = Path(__file__).resolve().parents[2]
UTC = timezone.utc


class _RedirectFixture(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/final")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        body = b"<!doctype html><html><body><h1>Controlled reconciliation fixture</h1></body></html>"
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


class _SlowFixture(_RedirectFixture):
    def do_GET(self) -> None:
        if self.path == "/slow":
            time.sleep(12)
        super().do_GET()


class ReconciliationTests(unittest.TestCase):
    def make_store(self) -> SQLiteEventStore:
        return SQLiteEventStore(ROOT / "work" / f"phase06-reconciliation-{uuid4()}.sqlite")

    def commit_request(self, store: SQLiteEventStore, url: str, *, target_delta: timedelta) -> CaptureRequest:
        now = datetime.now(UTC)
        target = now + target_delta
        request = CaptureRequest.create(url, target - timedelta(days=1), target)
        ProjectionService(store).commit_request(request)
        return request

    def test_pending_and_unavailable_outcomes_are_persisted_and_idempotent(self) -> None:
        store = self.make_store()
        service = ReconciliationService(store)
        pending = self.commit_request(store, "https://example.test/", target_delta=timedelta(days=1))
        result = service.reconcile(str(pending.request_id))
        self.assertEqual(result.outcome, "PENDING_OBSERVATION")
        self.assertEqual(store.get_reconciliation(result.reconciliation_id), result)
        count = len(store.list_reconciliations(str(pending.request_id)))
        self.assertEqual(service.reconcile(str(pending.request_id)), result)
        self.assertEqual(len(store.list_reconciliations(str(pending.request_id))), count)

        unavailable = self.commit_request(store, "https://example.test/", target_delta=timedelta(days=-1))
        result = service.reconcile(str(unavailable.request_id))
        self.assertEqual(result.outcome, "OBSERVATION_UNAVAILABLE")
        self.assertTrue(result.failure_reason)

    def test_concurrent_identical_reconciliations_share_one_record(self) -> None:
        store = self.make_store()
        request = self.commit_request(store, "https://example.test/", target_delta=timedelta(days=1))
        original_list = store.list_reconciliations
        barrier = threading.Barrier(2, timeout=10)
        lock = threading.Lock()
        calls = 0

        def synchronized_list(request_id):
            nonlocal calls
            result = original_list(request_id)
            with lock:
                calls += 1
                synchronize = calls <= 2
            if synchronize:
                barrier.wait()
            return result

        with patch.object(store, "list_reconciliations", side_effect=synchronized_list):
            with ThreadPoolExecutor(max_workers=2) as executor:
                futures = [executor.submit(ReconciliationService(store).reconcile, str(request.request_id))
                           for _ in range(2)]
                results = [future.result(timeout=15) for future in futures]
        self.assertEqual(results[0].reconciliation_id, results[1].reconciliation_id)
        self.assertEqual(len(store.list_reconciliations(str(request.request_id))), 1)

    def test_missing_projection_records_reconciliation_failure(self) -> None:
        store = self.make_store()
        result = ReconciliationService(store).reconcile("missing-projection")
        self.assertEqual(result.outcome, "RECONCILIATION_FAILED")
        events = [item.envelope for item in store.list_events()]
        self.assertEqual([item.event_type for item in events], ["ReconciliationFailed"])
        self.assertEqual(store.get_reconciliation(result.reconciliation_id), result)

    def test_capture_finishing_after_window_reports_signed_temporal_deviation(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _SlowFixture)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            store = self.make_store()
            url = f"http://127.0.0.1:{server.server_port}/slow"
            now = datetime.now(UTC)
            target = now - timedelta(seconds=20)
            request = CaptureRequest.create(url, target - timedelta(days=1), target)
            projected = ProjectionService(store).commit_request(request)
            capture = _LocalFixtureCapture(MediaStore(ROOT / "work" / f"phase06-late-media-{uuid4()}"),
                                           server.server_port)
            capture.timeout_ms = 20_000
            workflow = FactualCaptureWorkflow(CaptureWorker(capture), store)
            observation = asyncio.run(workflow.capture_when_due(str(request.request_id), str(uuid4())))
            self.assertIsNotNone(observation)
            self.assertTrue(projected.projection.window_end_utc < observation.captured_at_utc)
            record = ReconciliationService(store).reconcile(str(request.request_id))
            self.assertEqual(record.outcome, "RECONCILED_WITH_DIFFERENCES")
            self.assertIn("actual capture timestamp is outside the frozen capture window", record.findings)
            expected = (observation.captured_at_utc - projected.projection.target_utc).total_seconds()
            self.assertAlmostEqual(record.temporal_deviation_seconds, expected)
            self.assertGreater(record.temporal_deviation_seconds, 30)
            self.assertEqual(store.get_observation(str(request.request_id), observation.attempt_id), observation)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_real_capture_redirect_and_integrity_findings_preserve_source_artifacts(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _RedirectFixture)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            store = self.make_store()
            original_url = f"http://127.0.0.1:{server.server_port}/redirect"
            now = datetime.now(UTC)
            request = CaptureRequest.create(
                original_url, now - timedelta(days=1), now + timedelta(seconds=10),
            )
            projection_result = ProjectionService(store).commit_request(request)
            media_root = ROOT / "work" / f"phase06-media-{uuid4()}"
            capture = _LocalFixtureCapture(MediaStore(media_root), server.server_port)
            workflow = FactualCaptureWorkflow(CaptureWorker(capture), store)
            observation = asyncio.run(workflow.capture_when_due(str(request.request_id), str(uuid4())))
            self.assertIsNotNone(observation)
            self.assertEqual(observation.final_url, f"http://127.0.0.1:{server.server_port}/final")

            reconciliation = ReconciliationService(store)
            result = reconciliation.reconcile(str(request.request_id))
            self.assertEqual(result.outcome, "RECONCILED_WITH_DIFFERENCES")
            self.assertIn("final URL differs from projected request URL", result.findings)
            self.assertEqual(result.projection_id, projection_result.projection.projection_id)
            self.assertEqual(result.observation_id, observation.observation_id)
            self.assertEqual(result.observation_integrity_status, "PASS")
            first_event = [item.envelope for item in store.list_events()
                           if item.envelope.event_type == "ProjectionReconciled"][-1]
            self.assertEqual(set(store.get(first_event.event_id).causal_predecessors), {
                item.envelope.event_id for item in store.list_events()
                if item.envelope.event_type in {"ProjectionGenerated", "CaptureCompleted"}
                and item.envelope.aggregate_id == str(request.request_id)
            })

            Path(observation.media_path).write_bytes(b"tampered after the actual capture")
            integrity = reconciliation.reconcile(str(request.request_id))
            self.assertEqual(integrity.outcome, "INTEGRITY_FAILURE")
            self.assertEqual(integrity.observation_integrity_status, "FAIL")
            self.assertEqual(store.get_projection_for_request(str(request.request_id)), projection_result.projection)
            self.assertEqual(store.get_observation(str(request.request_id), observation.attempt_id), observation)
            self.assertEqual(len(store.list_reconciliations(str(request.request_id))), 2)

            clean_url = f"http://127.0.0.1:{server.server_port}/final"
            clean_now = datetime.now(UTC)
            clean_request = CaptureRequest.create(
                clean_url, clean_now - timedelta(days=1), clean_now + timedelta(seconds=10),
            )
            ProjectionService(store).commit_request(clean_request)
            clean_observation = asyncio.run(
                workflow.capture_when_due(str(clean_request.request_id), str(uuid4()))
            )
            self.assertIsNotNone(clean_observation)
            clean_result = reconciliation.reconcile(str(clean_request.request_id))
            self.assertEqual(clean_result.outcome, "RECONCILED")
            self.assertEqual(clean_result.findings, ())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
