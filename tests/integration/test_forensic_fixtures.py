"""Loopback-only forensic fixtures. No public DNS or external HTTP requests."""
import asyncio
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch, AsyncMock
from urllib.error import HTTPError
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler
from uuid import uuid4

from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.access_resilience import classify
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from integration.test_playwright_capture import _LocalFixtureCapture, _seed_scheduled_request


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        route = self.path.split("?")[0]
        if route == "/redirect" or route == "/loop":
            self.send_response(302)
            self.send_header("Location", "/200" if route == "/redirect" else "/loop")
            self.end_headers()
            return
        if route == "/slow":
            time.sleep(0.5)
        if route == "/slow-timeout":
            time.sleep(5)
        status = int(route[1:]) if route[1:].isdigit() else 200
        self.send_response(status)
        if status == 429:
            self.send_header("Retry-After", "5")
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        body = (b'<html><img src="/slow-timeout"></html>') if route == "/render-timeout" else (b'<html><img src="/slow"></html>') if route == "/render" else (b'<html><script>throw new Error("fixture")</script>'
                b'<img src="/404"><img src="/403"></html>') if route == "/script" else b"<html><body>Local fixture</body></html>"
        try:
            self.wfile.write(body)
        except OSError:
            pass

    def log_message(self, *args):
        pass


class ShortRedirects(HTTPRedirectHandler):
    max_redirections = 2
    max_repeats = 2


class FixtureTests(unittest.IsolatedAsyncioTestCase):
    def assert_capture_evidence(self, store, request, attempt, url, window, *, stage, outcome, completed,
                                error_class=None):
        """Common section 8.2 assertions on the reopened event history."""
        import json
        from tmo.infrastructure.access_forensics.privacy import clean_evidence
        reopened = SQLiteEventStore(store.database_path)
        history = [item for item in reopened.list_events() if item.envelope.aggregate_id == request]
        events = [item.envelope for item in history]
        original = next(e for e in events if e.event_type == "CaptureRequested")
        scheduled = next(e for e in events if e.event_type == "CaptureScheduled")
        target = (window.start_utc + timedelta(seconds=10)).isoformat()
        self.assertEqual(original.payload["original_url"], url)
        self.assertEqual(original.payload["target_utc"], target)
        self.assertEqual(scheduled.payload["target_utc"], target)
        self.assertEqual(scheduled.payload["window_end_utc"], window.end_utc.isoformat())
        diagnostics = [e for e in events if e.event_type == "DiagnosticEvidenceRecorded"]
        self.assertTrue(diagnostics)
        self.assertEqual(len({e.payload["diagnostic_session_id"] for e in diagnostics}), 1)
        for e in diagnostics:
            self.assertEqual(e.correlation_id, request)
            self.assertEqual(e.payload["attempt_id"], attempt)
            self.assertEqual(e.payload["correlation_id"], request)
            self.assertIsNotNone(e.occurred_at_utc.utcoffset())
            start = datetime.fromisoformat(e.payload["started_at_utc"])
            finish = datetime.fromisoformat(e.payload["finished_at_utc"])
            self.assertEqual(start.utcoffset(), timedelta(0))
            self.assertEqual(finish.utcoffset(), timedelta(0))
            self.assertGreaterEqual(finish, start)
            duration = e.payload["duration_ms"]
            if duration is not None:
                self.assertGreaterEqual(duration, 0)
            evidence = e.payload["evidence"]
            self.assertEqual(evidence, clean_evidence(evidence))
        matches = [e for e in diagnostics if e.payload["stage"] == stage and e.payload["outcome"] == outcome]
        self.assertTrue(matches, (stage, outcome))
        if outcome in {"FAILURE", "TIMEOUT"}:
            self.assertTrue(any(e.payload["error_class"] for e in matches))
            if error_class:
                self.assertTrue(any(e.payload["error_class"] == error_class for e in matches))
        for e in events:
            if e.event_type == "AccessFailureClassified" and e.payload.get("http_status"):
                self.assertEqual(e.payload["category"], classify(e.payload["http_status"]).category)
                if not classify(e.payload["http_status"]).transient:
                    self.assertFalse(e.payload["retry_allowed"])
        self.assertNotIn("secret", json.dumps([dict(e.payload) for e in diagnostics]))
        ids = {e.event_id for e in events}
        self.assertTrue(all(p in ids for item in history for p in item.causal_predecessors))
        self.assertEqual(sum(e.event_type == "CaptureCompleted" for e in events), int(completed))
        self.assertEqual(reopened.get_observation(request, attempt) is not None, completed)
        if not completed:
            self.assertTrue(any(e.event_type in {"CaptureFailed", "CaptureStarted"} for e in events))
            self.assertNotIn("CaptureRetryScheduled", [e.event_type for e in events])
        return events

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()
        self.tmp.cleanup()

    def test_http_status_redirect_loop_and_retry_after(self):
        opener = build_opener(ProxyHandler({}), ShortRedirects())
        expected = {200: "HTTP_SUCCESS", 401: "AUTHENTICATION", 403: "FORBIDDEN_UNKNOWN_CAUSE",
                    404: "NOT_FOUND", 408: "REQUEST_TIMEOUT", 429: "RATE_LIMIT",
                    500: "SERVER_ERROR", 502: "SERVER_ERROR", 503: "SERVER_ERROR", 504: "SERVER_ERROR"}
        for status, category in expected.items():
            with self.subTest(status=status):
                try:
                    response = opener.open(self.base + f"/{status}", timeout=2)
                except HTTPError as error:
                    response = error
                with response:
                    self.assertEqual(response.status, status)
                    self.assertEqual(classify(response.status).category, category)
                    if status == 429:
                        self.assertEqual(response.headers["Retry-After"], "5")
        with opener.open(self.base + "/redirect", timeout=2) as response:
            self.assertEqual(response.url, self.base + "/200")
        with self.assertRaises(HTTPError) as raised:
            opener.open(self.base + "/loop", timeout=2)
        self.assertEqual(raised.exception.code, 302)
        raised.exception.close()

    def test_local_refusal_and_response_timeout(self):
        with socket.socket() as reserved:
            reserved.bind(("127.0.0.1", 0))
            address = reserved.getsockname()
        # Windows firewall policy can turn a closed-port refusal into a timeout.
        with self.assertRaises(OSError) as failure:
            socket.create_connection(address, timeout=0.5)
        self.assertIsInstance(failure.exception, (ConnectionRefusedError, TimeoutError))
        opener = build_opener(ProxyHandler({}))
        with self.assertRaises(TimeoutError):
            opener.open(self.base + "/slow", timeout=0.05)

    async def test_local_untrusted_tls_certificate_is_rejected(self):
        # Ephemeral certificate and key never leave the temporary test directory.
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
        from http.client import HTTPSConnection
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
        now = datetime.now(timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                .public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(hours=1))
                .add_extension(x509.SubjectAlternativeName([x509.IPAddress(__import__("ipaddress").ip_address("127.0.0.1"))]), False)
                .sign(key, hashes.SHA256()))
        cert_path, key_path = Path(self.tmp.name) / "cert.pem", Path(self.tmp.name) / "key.pem"
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        key_path.write_bytes(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                              serialization.NoEncryption()))
        server = ThreadingHTTPServer(("127.0.0.1", 0), FixtureHandler)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert_path, key_path)
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        connection = HTTPSConnection("127.0.0.1", server.server_port, timeout=3)
        try:
            from tmo.application.capture import CaptureFailed
            from tmo.infrastructure.access_forensics import stage
            class LocalTLSProbe:
                viewport = (1280, 800)
                async def capture(self, request, attempt, url, window, on_started):
                    await on_started(datetime.now(timezone.utc))
                    with stage("tls_validation"):
                        await asyncio.to_thread(connection.request, "GET", "/200")
                    raise AssertionError("untrusted certificate was accepted")
            store = SQLiteEventStore(Path(self.tmp.name) / "tls.sqlite")
            now = datetime.now(timezone.utc)
            window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
            request, attempt = str(uuid4()), str(uuid4())
            url = f"https://127.0.0.1:{server.server_port}/200?token=secret"
            _seed_scheduled_request(store, request, url, window)
            with self.assertRaises(CaptureFailed) as raised:
                await FactualCaptureWorkflow(CaptureWorker(LocalTLSProbe()), store).capture_when_due(request, attempt)
            self.assertIsInstance(raised.exception.__cause__, ssl.SSLCertVerificationError)
            events = self.assert_capture_evidence(store, request, attempt, url, window,
                                                  stage="tls_validation", outcome="FAILURE", completed=False,
                                                  error_class="SSLCertVerificationError")
            self.assertTrue(any(e.payload.get("error_class") == "SSLCertVerificationError" for e in events))
        finally:
            connection.close()
            server.shutdown()
            server.server_close()
            thread.join()

    async def test_browser_main_failure_and_subresource_error_persist(self):
        store = SQLiteEventStore(Path(self.tmp.name) / "events.sqlite")
        service = _LocalFixtureCapture(MediaStore(Path(self.tmp.name) / "media"), self.server.server_port)
        workflow = FactualCaptureWorkflow(CaptureWorker(service), store)
        now = datetime.now(timezone.utc)
        window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
        failed, successful = str(uuid4()), str(uuid4())
        failed_attempt, successful_attempt = str(uuid4()), str(uuid4())
        _seed_scheduled_request(store, failed, self.base + "/403", window)
        success_store = SQLiteEventStore(Path(self.tmp.name) / "success.sqlite")
        _seed_scheduled_request(success_store, successful, self.base + "/script", window)
        from tmo.infrastructure.access_resilience import AccessFailure
        with self.assertRaises(AccessFailure):
            await workflow.capture_when_due(failed, failed_attempt)
        success_workflow = FactualCaptureWorkflow(CaptureWorker(service), success_store)
        result = await success_workflow.capture_when_due(successful, successful_attempt)
        self.assert_capture_evidence(store, failed, failed_attempt, self.base + "/403", window,
                                     stage="access_failure", outcome="FAILURE", completed=False, error_class="AccessFailure")
        self.assert_capture_evidence(success_store, successful, successful_attempt, self.base + "/script", window,
                                     stage="page_error", outcome="FAILURE", completed=True, error_class="PageError")
        self.assertIsNotNone(result)
        reopened = SQLiteEventStore(Path(self.tmp.name) / "events.sqlite")
        for request in (failed, successful):
            source = reopened if request == failed else SQLiteEventStore(Path(self.tmp.name) / "success.sqlite")
            events = [e.envelope for e in source.list_events() if e.envelope.aggregate_id == request]
            requested = next(e for e in events if e.event_type == "CaptureRequested")
            self.assertEqual(requested.payload["target_utc"], (window.start_utc + timedelta(seconds=10)).isoformat())
            diagnostics = [e for e in events if e.event_type == "DiagnosticEvidenceRecorded"]
            self.assertTrue(diagnostics)
            sessions = {e.payload["diagnostic_session_id"] for e in diagnostics}
            self.assertEqual(len(sessions), 1)
            for event in diagnostics:
                if event.payload["duration_ms"] is not None:
                    self.assertGreaterEqual(event.payload["duration_ms"], 0)
                if event.payload["stage"] in {"navigation", "browser_launch", "screenshot"}:
                    self.assertIsNotNone(event.payload["duration_ms"])
                self.assertIsNotNone(datetime.fromisoformat(event.payload["started_at_utc"]).utcoffset())
                self.assertEqual(event.correlation_id, request)
            if request == failed:
                self.assertIn("CaptureFailed", [e.event_type for e in events])
                self.assertNotIn("CaptureCompleted", [e.event_type for e in events])
                self.assertTrue(any(e.payload.get("evidence", {}).get("status") == 403 for e in diagnostics))
            else:
                self.assertTrue(any(e.payload.get("stage") == "page_error" for e in diagnostics))
                self.assertTrue(any(e.payload.get("evidence", {}).get("scope") == "SUBRESOURCE"
                                    and e.payload.get("evidence", {}).get("status") == 403
                                    and e.payload.get("evidence", {}).get("disposition") == "ACCESS_DENIED"
                                    for e in diagnostics))
                self.assertNotIn("AccessRecoveryRequired", [e.event_type for e in events])
                self.assertTrue(any(e.payload.get("evidence", {}).get("status") == 404 for e in diagnostics))

    async def test_browser_http_matrix_preserves_requests_and_classifications(self):
        from tmo.infrastructure.access_resilience import AccessFailure
        from tmo.application.capture import CaptureFailed
        routes = ["/200", "/redirect", "/loop"] + [f"/{s}" for s in (401, 403, 404, 408, 429, 500, 502, 503, 504)]
        for index, route in enumerate(routes):
            with self.subTest(route=route):
                root = Path(self.tmp.name) / str(index)
                store = SQLiteEventStore(root / "events.sqlite")
                service = _LocalFixtureCapture(MediaStore(root / "media"), self.server.server_port)
                workflow = FactualCaptureWorkflow(CaptureWorker(service), store)
                now = datetime.now(timezone.utc)
                window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
                request, attempt = str(uuid4()), str(uuid4())
                url = self.base + route + "?token=secret"
                _seed_scheduled_request(store, request, url, window)
                if route in {"/200", "/redirect"}:
                    self.assertIsNotNone(await workflow.capture_when_due(request, attempt))
                else:
                    with self.assertRaises((AccessFailure, CaptureFailed)):
                        await workflow.capture_when_due(request, attempt)
                stage = "navigation" if route in {"/200", "/redirect", "/loop"} else "access_failure"
                outcome = "SUCCESS" if route in {"/200", "/redirect"} else "FAILURE"
                self.assert_capture_evidence(store, request, attempt, url, window,
                                             stage=stage, outcome=outcome, completed=outcome == "SUCCESS",
                                             error_class="AccessFailure" if route[1:].isdigit() and int(route[1:]) >= 400 else None)
                events = [e.envelope for e in SQLiteEventStore(root / "events.sqlite").list_events()]
                original = next(e for e in events if e.event_type == "CaptureRequested")
                self.assertEqual(original.payload["original_url"], url)
                self.assertEqual(original.payload["target_utc"], (window.start_utc + timedelta(seconds=10)).isoformat())
                diagnostics = [e for e in events if e.event_type == "DiagnosticEvidenceRecorded"]
                self.assertTrue(diagnostics)
                self.assertTrue(all(e.correlation_id == request for e in diagnostics))
                self.assertEqual(len({e.payload["diagnostic_session_id"] for e in diagnostics}), 1)
                self.assertTrue(all(e.occurred_at_utc.utcoffset() is not None for e in diagnostics))
                if route not in {"/200", "/redirect"}:
                    self.assertIsNone(store.get_observation(request, attempt))
                    self.assertNotIn("CaptureCompleted", [e.event_type for e in events])
                if route[1:].isdigit():
                    status = int(route[1:])
                    self.assertTrue(any(e.payload.get("evidence", {}).get("status") == status for e in diagnostics))
                    if status >= 400:
                        failure = next(e for e in events if e.event_type == "AccessFailureClassified")
                        self.assertEqual(failure.payload["category"], classify(status).category)
                        if status == 429:
                            self.assertEqual(failure.payload["retry_after_seconds"], "5")
                        if status == 403:
                            self.assertIn("AccessRecoveryRequired", [e.event_type for e in events])
                            with self.assertRaises(CaptureFailed):
                                await workflow.capture_when_due(request, str(uuid4()))

    async def test_injected_browser_and_storage_failures_are_not_observations(self):
        from tmo.application.capture import CaptureFailed
        from tmo.infrastructure.access_resilience import AccessFailure
        from tmo.infrastructure.media_store import MediaIntegrityError
        cases = (
            ("browser_launch", lambda: patch("playwright.async_api.BrowserType.launch",
                                              new=AsyncMock(side_effect=RuntimeError("fixture secret")))),
            ("screenshot", lambda: patch("playwright.async_api.Page.screenshot",
                                        new=AsyncMock(side_effect=RuntimeError("fixture secret")))),
            ("storage_and_hash_verification", lambda: patch.object(MediaStore, "store",
                                            side_effect=MediaIntegrityError("fixture secret"))),
        )
        for stage, inject in cases:
            with self.subTest(stage=stage):
                root = Path(self.tmp.name) / stage
                store = SQLiteEventStore(root / "events.sqlite")
                service = _LocalFixtureCapture(MediaStore(root / "media"), self.server.server_port)
                workflow = FactualCaptureWorkflow(CaptureWorker(service), store)
                now = datetime.now(timezone.utc)
                window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
                request, attempt = str(uuid4()), str(uuid4())
                _seed_scheduled_request(store, request, self.base + "/200", window)
                with inject(), self.assertRaises((CaptureFailed, AccessFailure)):
                    await workflow.capture_when_due(request, attempt)
                self.assert_capture_evidence(store, request, attempt, self.base + "/200", window,
                                             stage=stage, outcome="FAILURE", completed=False,
                                             error_class="MediaIntegrityError" if stage == "storage_and_hash_verification" else "RuntimeError")
                events = [e.envelope for e in SQLiteEventStore(root / "events.sqlite").list_events()
                          if e.envelope.aggregate_id == request]
                self.assertIn("CaptureFailed", [e.event_type for e in events])
                self.assertNotIn("CaptureCompleted", [e.event_type for e in events])
                self.assertIsNone(store.get_observation(request, attempt))
                self.assertTrue(any(e.payload.get("stage") == stage and e.payload.get("outcome") == "FAILURE"
                                    for e in events))
                self.assertNotIn("fixture secret", str([dict(e.payload) for e in events]))

    async def test_navigation_and_rendering_timeouts(self):
        from tmo.infrastructure.access_resilience import AccessFailure
        for route, stage in (("/slow-timeout", "navigation"), ("/render-timeout", "rendering")):
            with self.subTest(stage=stage):
                root = Path(self.tmp.name) / stage
                store = SQLiteEventStore(root / "events.sqlite")
                service = _LocalFixtureCapture(MediaStore(root / "media"), self.server.server_port)
                # Allow DOM navigation to complete on slower Windows hosts while
                # the fixture deliberately delays the selected response for 5 s.
                service.timeout_ms = 1500
                workflow = FactualCaptureWorkflow(CaptureWorker(service), store)
                now = datetime.now(timezone.utc)
                window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
                request, attempt = str(uuid4()), str(uuid4())
                _seed_scheduled_request(store, request, self.base + route, window)
                with self.assertRaises(AccessFailure):
                    await workflow.capture_when_due(request, attempt)
                self.assert_capture_evidence(store, request, attempt, self.base + route, window,
                                             stage=stage, outcome="TIMEOUT", completed=False, error_class="TimeoutError")
                events = [e.envelope for e in SQLiteEventStore(root / "events.sqlite").list_events()]
                self.assertTrue(any(e.payload.get("stage") == stage and e.payload.get("outcome") == "TIMEOUT"
                                    for e in events))
                self.assertIsNone(store.get_observation(request, attempt))
                self.assertNotIn("CaptureCompleted", [e.event_type for e in events])

    async def test_interrupted_attempt_survives_restart_without_completion(self):
        from tmo.application.capture import CaptureFailed
        entered = asyncio.Event()
        class Interrupted:
            viewport = (1280, 800)
            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                entered.set()
                await asyncio.Event().wait()
        path = Path(self.tmp.name) / "interrupted.sqlite"
        store = SQLiteEventStore(path)
        now = datetime.now(timezone.utc)
        window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
        request, attempt = str(uuid4()), str(uuid4())
        _seed_scheduled_request(store, request, self.base + "/200", window)
        workflow = FactualCaptureWorkflow(CaptureWorker(Interrupted()), store)
        task = asyncio.create_task(workflow.capture_when_due(request, attempt))
        await asyncio.wait_for(entered.wait(), 5)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        reopened = SQLiteEventStore(path)
        events = [e.envelope for e in reopened.list_events()]
        self.assertIn("CaptureStarted", [e.event_type for e in events])
        self.assertTrue(any(e.payload.get("error_class") == "CancelledError" for e in events))
        self.assert_capture_evidence(reopened, request, attempt, self.base + "/200", window,
                                     stage="capture_failure", outcome="FAILURE", completed=False, error_class="CancelledError")
        self.assertNotIn("CaptureCompleted", [e.event_type for e in events])
        self.assertIsNone(reopened.get_observation(request, attempt))
        with self.assertRaisesRegex(CaptureFailed, "active or requires recovery"):
            await FactualCaptureWorkflow(CaptureWorker(Interrupted()), reopened).capture_when_due(request, str(uuid4()))

    def test_process_exit_during_capture_is_recovered_as_incomplete(self):
        from tmo.application.capture import CaptureFailed
        path = Path(self.tmp.name) / "process.sqlite"
        store = SQLiteEventStore(path)
        now = datetime.now(timezone.utc)
        window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
        request, attempt = str(uuid4()), str(uuid4())
        _seed_scheduled_request(store, request, self.base + "/200", window)
        root = Path(__file__).resolve().parents[2]
        child = """
import asyncio, os, sys
from datetime import datetime, timezone
sys.path.insert(0, sys.argv[1])
from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
class Interrupted:
    viewport = (1280, 800)
    async def capture(self, request, attempt, url, window, on_started):
        await on_started(datetime.now(timezone.utc))
        os._exit(17)
asyncio.run(FactualCaptureWorkflow(CaptureWorker(Interrupted()), SQLiteEventStore(sys.argv[2]))
            .capture_when_due(sys.argv[3], sys.argv[4]))
"""
        result = subprocess.run([sys.executable, "-c", child, str(root / "src"), str(path), request, attempt],
                                timeout=15, capture_output=True, text=True)
        self.assertEqual(result.returncode, 17, result.stderr)
        reopened = SQLiteEventStore(path)
        events = [e.envelope for e in reopened.list_events()]
        self.assertIn("CaptureStarted", [e.event_type for e in events])
        self.assertNotIn("CaptureCompleted", [e.event_type for e in events])
        self.assertIsNone(reopened.get_observation(request, attempt))
        class RecoveryClock:
            def now_utc(self):
                return window.end_utc + timedelta(seconds=1)
        workflow = FactualCaptureWorkflow(CaptureWorker(None), reopened, RecoveryClock())
        with self.assertRaises(ValueError):
            workflow.recover_interrupted_attempt(request, attempt, "operator-1")
        with self.assertRaises(CaptureFailed):
            FactualCaptureWorkflow(CaptureWorker(None), reopened).recover_interrupted_attempt(
                request, attempt, "operator-1", worker_stopped=True)
        self.assertEqual(reopened.incomplete_attempts()[0].attempt_id, attempt)
        workflow.recover_interrupted_attempt(request, attempt, "operator-1", worker_stopped=True)
        workflow.recover_interrupted_attempt(request, attempt, "operator-1", worker_stopped=True)
        recovered = [e.envelope for e in SQLiteEventStore(path).list_events()]
        self.assertEqual(recovered[:len(events)], events)
        self.assertEqual(sum(e.event_type == "CaptureRecoveryCompleted" for e in recovered), 1)
        self.assertIn("ForensicSessionInterrupted", [e.event_type for e in recovered])
        self.assertIn("AccessAttemptReleased", [e.event_type for e in recovered])
        self.assertFalse(reopened.incomplete_attempts())
        self.assertIsNone(reopened.get_observation(request, attempt))
        self.assertIsNone(asyncio.run(workflow.capture_when_due(request, str(uuid4()))))
        self.assertEqual(next(e for e in recovered if e.event_type == "CaptureRequested").payload["target_utc"],
                         (window.start_utc + timedelta(seconds=10)).isoformat())

    async def test_injected_resolver_and_connect_failures_record_scoped_evidence(self):
        from tmo.infrastructure.access_forensics import ForensicSession, active_session
        from tmo.infrastructure.access_forensics.assessment import assess_failure
        from tmo.infrastructure.egress_proxy import PinnedEgressProxy, EgressDenied
        from tmo.domain.clocks import SystemPhysicalClock
        proxy = PinnedEgressProxy()
        session = ForensicSession(str(uuid4()), str(uuid4()), str(uuid4()), self.base, SystemPhysicalClock())
        token = active_session.set(session)
        try:
            loop = asyncio.get_running_loop()
            with patch.object(loop, "getaddrinfo", new=AsyncMock(side_effect=socket.gaierror("fixture"))):
                with self.assertRaises(EgressDenied):
                    await proxy._resolve_public("fixture.invalid", 443)
            with patch("asyncio.open_connection", new=AsyncMock(side_effect=ConnectionRefusedError())):
                with self.assertRaises(ConnectionRefusedError):
                    await proxy._connect_pinned("127.0.0.1", 80)
            with patch("asyncio.open_connection", new=AsyncMock(side_effect=TimeoutError())):
                with self.assertRaises(TimeoutError):
                    await proxy._connect_pinned("127.0.0.1", 80)
        finally:
            active_session.reset(token)
        self.assertEqual([r.stage for r in session.records], ["proxy_dns", "proxy_tcp_connect", "proxy_tcp_connect"])
        self.assertEqual([r.outcome for r in session.records], ["FAILURE", "FAILURE", "TIMEOUT"])
        self.assertEqual(assess_failure(session.origin, session.records[:1]).confidence, "CONFIRMED")
        self.assertEqual(assess_failure(session.origin, session.records[1:]).confidence, "CONFIRMED")
        store = SQLiteEventStore(Path(self.tmp.name) / "diagnostics.sqlite")
        store.append_many(session.writes(None, finish=True))
        self.assertEqual(len(SQLiteEventStore(store.database_path).list_events()), 5)

    async def test_network_and_hash_faults_in_persisted_workflow(self):
        from tmo.application.capture import CaptureFailed
        from tmo.infrastructure.egress_proxy import PinnedEgressProxy
        proxy = PinnedEgressProxy()
        media = MediaStore(Path(self.tmp.name) / "media")
        class FaultAdapter:
            viewport = (1280, 800)
            def __init__(self, fault):
                self.fault = fault
            async def capture(self, request, attempt, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                if self.fault == "dns":
                    with patch.object(asyncio.get_running_loop(), "getaddrinfo",
                                      new=AsyncMock(side_effect=socket.gaierror("fixture secret"))):
                        await proxy._resolve_public("fixture.invalid", 443)
                elif self.fault in {"refused", "timeout"}:
                    error = ConnectionRefusedError() if self.fault == "refused" else TimeoutError()
                    with patch("asyncio.open_connection", new=AsyncMock(side_effect=error)):
                        await proxy._connect_pinned("127.0.0.1", 80)
                else:
                    with patch.object(Path, "read_bytes", return_value=b"corrupt"):
                        media.store(request, attempt, b"original")
                raise AssertionError("fault must prevent capture")
        for fault, stage, outcome in (("dns", "proxy_dns", "FAILURE"),
                                      ("refused", "proxy_tcp_connect", "FAILURE"),
                                      ("timeout", "proxy_tcp_connect", "TIMEOUT"),
                                      ("hash", "media_hash_verification", "FAILURE")):
            with self.subTest(fault=fault):
                store = SQLiteEventStore(Path(self.tmp.name) / fault / "events.sqlite")
                now = datetime.now(timezone.utc)
                window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
                request, attempt = str(uuid4()), str(uuid4())
                _seed_scheduled_request(store, request, self.base + "/200?token=secret", window)
                with self.assertRaises(CaptureFailed):
                    await FactualCaptureWorkflow(CaptureWorker(FaultAdapter(fault)), store).capture_when_due(request, attempt)
                events = self.assert_capture_evidence(store, request, attempt, self.base + "/200?token=secret",
                                                      window, stage=stage, outcome=outcome, completed=False,
                                                      error_class={"dns": "gaierror", "refused": "ConnectionRefusedError",
                                                                   "timeout": "TimeoutError", "hash": "MediaIntegrityError"}[fault])
                self.assertTrue(any(e.event_type == "AccessFailureFingerprintGenerated" for e in events))

    def test_corrupted_media_readback_is_rejected(self):
        from tmo.infrastructure.media_store import MediaIntegrityError
        media = MediaStore(Path(self.tmp.name) / "media")
        with patch.object(Path, "read_bytes", return_value=b"corrupt"):
            with self.assertRaises(MediaIntegrityError):
                media.store(str(uuid4()), str(uuid4()), b"original")

    async def test_reporting_revisions_follow_capture_and_reconciliation(self):
        import json
        from tmo.domain.temporal import CaptureRequest
        from tmo.application.projection_service import ProjectionService
        from tmo.application.reconciliation import ReconciliationService
        root = Path(self.tmp.name)
        store = SQLiteEventStore(root / "events.sqlite")
        now = datetime.now(timezone.utc)
        target = now + timedelta(seconds=5)
        request = CaptureRequest.create(self.base + "/200?token=secret", target - timedelta(days=1), target)
        ProjectionService(store).commit_request(request)
        service = _LocalFixtureCapture(MediaStore(root / "media"), self.server.server_port)
        attempt = str(uuid4())
        observation = await FactualCaptureWorkflow(CaptureWorker(service), store).capture_when_due(str(request.request_id), attempt)
        reports = root / "diagnostics" / "reports" / str(request.request_id)
        self.assertEqual(len(list(reports.rglob("forensic_report.json"))), 1)
        result = ReconciliationService(store).reconcile(str(request.request_id))
        paths = list(reports.rglob("forensic_report.json"))
        self.assertEqual(len(paths), 2)
        documents = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
        updated = next(d for d in documents if d["integrity"]["reconciliations"])
        self.assertEqual(updated["integrity"]["reconciliations"][0]["outcome"], result.outcome)
        self.assertEqual(updated["coverage"]["reconciliation"], "OBSERVED")
        self.assertTrue(updated["integrity"]["media_verifications"][0]["sha256"])
        self.assertNotIn("secret", json.dumps(updated))
        # A modified artifact must not reconcile successfully.
        Path(observation.media_path).write_bytes(b"corrupted fixture")
        failed = ReconciliationService(SQLiteEventStore(root / "events.sqlite")).reconcile(str(request.request_id))
        self.assertEqual(failed.outcome, "INTEGRITY_FAILURE")
        self.assertEqual(failed.observation_id, observation.observation_id)
        self.assertEqual(failed.target_timestamp_utc, request.target_utc)
        events = [e.envelope for e in SQLiteEventStore(root / "events.sqlite").list_events()
                  if e.envelope.aggregate_id == str(request.request_id)]
        self.assertTrue(any(e.payload.get("stage") == "reconciliation" for e in events))
        self.assertTrue(any(e.payload.get("evidence", {}).get("outcome") == "INTEGRITY_FAILURE" for e in events))
        self.assertEqual(sum(e.event_type == "CaptureCompleted" for e in events), 1)
        self.assertEqual(next(e for e in events if e.event_type == "CaptureRequested").payload["target_utc"],
                         request.target_utc.isoformat())

    def test_reconciliation_without_projection_preserves_request(self):
        from tmo.application.reconciliation import ReconciliationService
        store = SQLiteEventStore(Path(self.tmp.name) / "missing-projection.sqlite")
        now = datetime.now(timezone.utc)
        window = CaptureWindow(now - timedelta(seconds=5), now + timedelta(seconds=35))
        request = str(uuid4())
        _seed_scheduled_request(store, request, self.base + "/200?token=secret", window)
        original = store.list_events()
        service = ReconciliationService(store)
        result = service.reconcile(request)
        self.assertEqual(result.outcome, "RECONCILIATION_FAILED")
        self.assertIsNone(result.observation_id)
        self.assertEqual(service.reconcile(request).reconciliation_id, result.reconciliation_id)
        reopened = SQLiteEventStore(store.database_path)
        history = reopened.list_events()
        self.assertEqual(history[:len(original)], original)
        failure = history[-1].envelope
        self.assertEqual(failure.event_type, "ReconciliationFailed")
        self.assertEqual(failure.correlation_id, request)
        self.assertEqual(failure.occurred_at_utc.utcoffset(), timedelta(0))
        self.assertEqual(failure.payload["observation_integrity_status"], "NOT_APPLICABLE")
        self.assertNotIn("secret", str(dict(failure.payload)))
        self.assertEqual(history[0].envelope.payload["target_utc"], (window.start_utc + timedelta(seconds=10)).isoformat())
