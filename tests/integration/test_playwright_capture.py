from __future__ import annotations

import asyncio
import threading
import unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import uuid4
from unittest.mock import AsyncMock, patch
import socket

from tmo.application.capture import CaptureFailed, CaptureRetryPolicy, CaptureWorker, FactualCaptureWorkflow, PlaywrightCapture
from tmo.domain.temporal import CaptureWindow
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


def _seed_scheduled_request(store: SQLiteEventStore, request_id: str, url: str,
                            window: CaptureWindow) -> None:
    target = window.start_utc + timedelta(seconds=10)
    requested = EventEnvelope(uuid4(), "CaptureRequested", request_id, 1, window.start_utc,
        {"original_url": url, "accepted_at_utc": window.start_utc.isoformat(),
         "target_utc": target.isoformat()}, request_id)
    scheduled = EventEnvelope(uuid4(), "CaptureScheduled", request_id, 1, window.start_utc,
        {"target_utc": target.isoformat(), "window_start_utc": window.start_utc.isoformat(),
         "window_end_utc": window.end_utc.isoformat()}, request_id, causation_id=requested.event_id)
    store.append_many((EventWrite(requested), EventWrite(scheduled, (requested.event_id,))))


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = b'<!doctype html><html><body><h1>Controlled local capture fixture</h1><img src="http://127.0.0.1:81/blocked-subresource"></body></html>'
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


class _TestOnlyLocalProxy(PinnedEgressProxy):
    def __init__(self, fixture_port: int) -> None:
        super().__init__()
        self.HTTP_PORTS = {80, fixture_port}

    async def _resolve_public(self, host: str, port: int) -> tuple[str, ...]:
        if host not in {"127.0.0.1", "localhost"}:
            raise AssertionError("fixture proxy attempted an unexpected destination")
        return ("127.0.0.1",)


class _TestOnlyLocalGuard(BrowserRequestGuard):
    def __init__(self, fixture_port: int) -> None:
        self.fixture_port = fixture_port
        self.blocked_urls: list[str] = []

    def validate_url(self, url: str) -> None:
        from urllib.parse import urlsplit
        parsed = urlsplit(url)
        if parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port == self.fixture_port:
            return
        BrowserRequestGuard.validate_url(url)

    async def handle(self, route) -> None:
        try:
            self.validate_url(route.request.url)
        except (ValueError, PermissionError):
            self.blocked_urls.append(route.request.url)
            await route.abort("blockedbyclient")
            return
        await route.continue_()


class _LocalFixtureCapture(PlaywrightCapture):
    def __init__(self, media_store: MediaStore, fixture_port: int) -> None:
        super().__init__(media_store, timeout_ms=10_000)
        self.fixture_port = fixture_port
        self.test_guard = _TestOnlyLocalGuard(fixture_port)

    def _proxy(self) -> PinnedEgressProxy:
        return _TestOnlyLocalProxy(self.fixture_port)

    def _request_guard(self) -> BrowserRequestGuard:
        return self.test_guard


class PlaywrightCaptureTests(unittest.IsolatedAsyncioTestCase):
    async def test_real_chromium_captures_controlled_local_page_and_verifies_media(self) -> None:
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            media_root = Path(__file__).resolve().parents[2] / "work" / "phase05-media-fixture"
            service = _LocalFixtureCapture(MediaStore(media_root), server.server_port)
            now = datetime.now(timezone.utc)
            request_id = str(uuid4())
            attempt_id = str(uuid4())
            event_store = SQLiteEventStore(Path(__file__).resolve().parents[2] / "work" / f"phase05-capture-{uuid4()}.sqlite")
            workflow = FactualCaptureWorkflow(CaptureWorker(service), event_store)
            window = CaptureWindow(now - timedelta(seconds=10), now + timedelta(seconds=30))
            _seed_scheduled_request(event_store, request_id, f"http://127.0.0.1:{server.server_port}/", window)
            observation = await workflow.capture_when_due(request_id, attempt_id)
            self.assertIsNotNone(observation)
            forensic = [e.envelope for e in event_store.list_events()
                        if e.envelope.aggregate_id == request_id and e.envelope.event_type.startswith(("Forensic", "Diagnostic"))]
            self.assertEqual(forensic[0].event_type, "ForensicSessionStarted")
            self.assertEqual(forensic[-1].event_type, "ForensicSessionCompleted")
            stages = {e.payload.get("stage") for e in forensic}
            self.assertTrue({"browser_launch", "navigation", "rendering", "screenshot", "storage_and_hash_verification"} <= stages)
            self.assertEqual(len({e.payload["diagnostic_session_id"] for e in forensic}), 1)
            self.assertEqual([event.envelope.event_type for event in event_store.list_events()
                              if event.envelope.aggregate_id == request_id
                              and not event.envelope.event_type.startswith(("Forensic", "Diagnostic"))
                              and event.envelope.event_type not in {"AccessAttemptReserved", "AccessAttemptReleased",
                                  "FactualCaptureFenceClaimed", "FactualCaptureFenceFinished", "ProviderEvidenceStaged"}],
                             ["CaptureRequested", "CaptureScheduled", "CaptureDue", "CaptureStarted",
                              "MediaCaptured", "MediaStored", "MediaVerified", "CaptureCompleted", "AccessGranted"])
            self.assertEqual(event_store.get_observation(request_id, attempt_id), observation)
            self.assertEqual(observation.final_url, f"http://127.0.0.1:{server.server_port}/")
            self.assertGreater(observation.byte_size, 100)
            self.assertEqual(observation.image_format, "PNG")
            self.assertEqual(observation.image_width, 1280)
            self.assertGreaterEqual(observation.image_height, 800)
            self.assertEqual(len(observation.sha256), 64)
            self.assertTrue(Path(observation.media_path).is_file())
            self.assertTrue(any("blocked-subresource" in url for url in service.test_guard.blocked_urls))
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    async def test_failed_attempt_is_durably_recorded_without_observation(self) -> None:
        class FailingCapture:
            viewport = (1280, 800)

            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                raise RuntimeError("controlled browser failure")

        from tmo.domain.clocks import SystemPhysicalClock
        now = datetime.now(timezone.utc)
        request_id, attempt_id = str(uuid4()), str(uuid4())
        store = SQLiteEventStore(Path(__file__).resolve().parents[2] / "work" / f"phase05-failure-{uuid4()}.sqlite")
        workflow = FactualCaptureWorkflow(CaptureWorker(FailingCapture()), store, SystemPhysicalClock())
        window = CaptureWindow(now - timedelta(seconds=10), now + timedelta(seconds=30))
        _seed_scheduled_request(store, request_id, "https://example.com/", window)
        with self.assertRaisesRegex(CaptureFailed, "RuntimeError"):
            await workflow.capture_when_due(request_id, attempt_id)
        events = [event.envelope for event in store.list_events() if event.envelope.aggregate_id == request_id
                  and not event.envelope.event_type.startswith(("Forensic", "Diagnostic"))
                  and event.envelope.event_type not in {"AccessFailureFingerprintGenerated", "RootCauseAssessmentRecorded"}
                  and event.envelope.event_type not in {"AccessAttemptReserved", "AccessAttemptReleased",
                      "FactualCaptureFenceClaimed", "FactualCaptureFenceFinished", "ProviderEvidenceStaged"}]
        self.assertEqual([event.event_type for event in events], [
            "CaptureRequested", "CaptureScheduled", "CaptureDue", "CaptureStarted", "CaptureFailed",
        ])
        self.assertIsNone(store.get_observation(request_id, attempt_id))

    async def test_capture_workflow_rejects_early_and_records_missed_window(self) -> None:
        class FailingCapture:
            viewport = (1280, 800)

            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                raise AssertionError("capture must not start outside the frozen window")

        from tmo.domain.clocks import SystemPhysicalClock
        now = datetime.now(timezone.utc)
        early_id, late_id = str(uuid4()), str(uuid4())
        store = SQLiteEventStore(Path(__file__).resolve().parents[2] / "work" / f"phase05-window-{uuid4()}.sqlite")
        workflow = FactualCaptureWorkflow(CaptureWorker(FailingCapture()), store, SystemPhysicalClock())
        early_window = CaptureWindow(now + timedelta(minutes=1), now + timedelta(minutes=1, seconds=40))
        late_window = CaptureWindow(now - timedelta(minutes=1, seconds=40), now - timedelta(minutes=1))
        _seed_scheduled_request(store, early_id, "https://example.com/", early_window)
        _seed_scheduled_request(store, late_id, "https://example.com/", late_window)
        with self.assertRaisesRegex(CaptureFailed, "has not opened"):
            await workflow.capture_when_due(early_id, str(uuid4()))
        result = await workflow.capture_when_due(late_id, str(uuid4()))
        self.assertIsNone(result)
        self.assertEqual([item.envelope.event_type for item in store.list_events()
                          if item.envelope.aggregate_id == late_id],
                         ["CaptureRequested", "CaptureScheduled", "CaptureWindowMissed"])

    async def test_configured_retry_records_distinct_attempt_linkage(self) -> None:
        class FailingCapture:
            viewport = (1280, 800)

            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                from tmo.infrastructure.access_resilience import TransportFailure
                raise TransportFailure("DNS", url)

        from tmo.domain.clocks import SystemPhysicalClock
        now = datetime.now(timezone.utc)
        request_id = str(uuid4())
        store = SQLiteEventStore(Path(__file__).resolve().parents[2] / "work" / f"phase05-retry-{uuid4()}.sqlite")
        workflow = FactualCaptureWorkflow(CaptureWorker(FailingCapture()), store, SystemPhysicalClock())
        window = CaptureWindow(now - timedelta(seconds=10), now + timedelta(seconds=30))
        _seed_scheduled_request(store, request_id, "https://example.com/", window)
        from tmo.infrastructure.access_resilience import AccessFailure
        with self.assertRaises(AccessFailure):
            await workflow.capture_with_retries(request_id,
                CaptureRetryPolicy(max_attempts=2), first_attempt_id=str(uuid4()))
        persisted = [item for item in store.list_events() if item.envelope.aggregate_id == request_id
                     and not item.envelope.event_type.startswith(("Forensic", "Diagnostic"))
                     and item.envelope.event_type != "RootCauseAssessmentRecorded"
                     and not item.envelope.event_type.startswith(("Access", "FactualCaptureFence"))]
        events = [item.envelope for item in persisted]
        self.assertEqual([item.event_type for item in events], [
            "CaptureRequested", "CaptureScheduled", "CaptureDue", "CaptureStarted", "CaptureFailed", "CaptureRetryScheduled",
            "CaptureDue", "CaptureStarted", "CaptureFailed",
        ])
        first_failure = events[4]
        retry = events[5]
        second_due = events[6]
        second_failure = events[8]
        self.assertEqual(retry.causation_id, first_failure.event_id)
        self.assertEqual(second_due.causation_id, retry.event_id)
        self.assertIn(retry.event_id, persisted[6].causal_predecessors)
        self.assertEqual(retry.payload["attempt_id"], second_due.payload["attempt_id"])
        self.assertEqual(retry.payload["attempt_id"], second_failure.payload["attempt_id"])
        self.assertNotEqual(first_failure.payload["attempt_id"], second_failure.payload["attempt_id"])

    async def test_retry_is_not_scheduled_past_capture_window(self) -> None:
        class FailingCapture:
            viewport = (1280, 800)

            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                from tmo.infrastructure.access_resilience import AccessFailure
                raise AccessFailure(503, url, retry_after="60")

        from tmo.domain.clocks import SystemPhysicalClock
        now = datetime.now(timezone.utc)
        request_id = str(uuid4())
        store = SQLiteEventStore(Path(__file__).resolve().parents[2] / "work" / f"phase05-late-retry-{uuid4()}.sqlite")
        window = CaptureWindow(now - timedelta(seconds=10), now + timedelta(seconds=30))
        _seed_scheduled_request(store, request_id, "https://example.com/", window)
        workflow = FactualCaptureWorkflow(CaptureWorker(FailingCapture()), store, SystemPhysicalClock())
        from tmo.infrastructure.access_resilience import AccessFailure
        with self.assertRaises(AccessFailure):
            await workflow.capture_with_retries(request_id, CaptureRetryPolicy(max_attempts=2, delay_seconds=60))
        event_types = [item.envelope.event_type for item in store.list_events()
                       if item.envelope.aggregate_id == request_id]
        self.assertNotIn("CaptureRetryScheduled", event_types)
        self.assertIn("CaptureFailed", event_types)


class PinnedProxyTests(unittest.IsolatedAsyncioTestCase):
    async def test_dns_answer_is_validated_then_numeric_ip_is_used_for_connect(self) -> None:
        class FakeLoop:
            async def getaddrinfo(self, host, port, *, type):
                self.requested = (host, port, type)
                return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("8.8.8.8", port))]

        fake_loop = FakeLoop()
        proxy = PinnedEgressProxy()
        with patch("asyncio.get_running_loop", return_value=fake_loop):
            addresses = await proxy._resolve_public("public-fixture.invalid", 443)
        self.assertEqual(addresses, ("8.8.8.8",))
        self.assertEqual(fake_loop.requested, ("public-fixture.invalid", 443, socket.SOCK_STREAM))
        with patch("asyncio.open_connection", new=AsyncMock(return_value=("reader", "writer"))) as connect:
            self.assertEqual(await proxy._connect_pinned(addresses[0], 443), ("reader", "writer"))
            connect.assert_awaited_once_with("8.8.8.8", 443)

    async def test_dns_rebinding_to_private_address_is_rejected_on_later_connection(self) -> None:
        class FakeLoop:
            calls = 0

            async def getaddrinfo(self, host, port, *, type):
                self.calls += 1
                address = "8.8.8.8" if self.calls == 1 else "127.0.0.1"
                return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (address, port))]

        fake_loop = FakeLoop()
        proxy = PinnedEgressProxy()
        with patch("asyncio.get_running_loop", return_value=fake_loop):
            self.assertEqual(await proxy._resolve_public("rebind-fixture.invalid", 443), ("8.8.8.8",))
            with self.assertRaises(PermissionError):
                await proxy._resolve_public("rebind-fixture.invalid", 443)
        self.assertEqual(fake_loop.calls, 2)

    async def test_capture_worker_rejects_work_when_bounded_capacity_is_full(self) -> None:
        entered = asyncio.Event()
        release = asyncio.Event()

        class BlockingCapture:
            async def capture(self, request_id, attempt_id, url, window, on_started):
                entered.set()
                await release.wait()
                return "finished"

        worker = CaptureWorker(BlockingCapture(), max_pending=1)
        now = datetime.now(timezone.utc)
        window = CaptureWindow(now - timedelta(minutes=1), now + timedelta(minutes=1))
        async def record_started(started_at):
            return None
        first = asyncio.create_task(worker.capture("request", "attempt-1", "https://example.com", window, record_started))
        await entered.wait()
        with self.assertRaisesRegex(CaptureFailed, "queue is full"):
            await worker.capture("request", "attempt-2", "https://example.com", window, record_started)
        release.set()
        self.assertEqual(await first, "finished")


if __name__ == "__main__":
    unittest.main()
