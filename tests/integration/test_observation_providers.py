import hashlib
import json
import struct
import tempfile
import threading
import unittest
import zlib
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from uuid import uuid4

from tmo.application.projection_service import ProjectionService
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType as Kind, ProviderRequest
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.access_resilience import AccessFailure, RetryPolicy
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.browser import BrowserObservationProvider
from tmo.infrastructure.observation_providers.http import HttpObservationProvider, PinnedHttpClient
from tmo.infrastructure.observation_providers.manual import ManualSubmission, ManualVisualObservationProvider, validate_png
from tmo.infrastructure.observation_providers.structured import AuthorizedApiObservationProvider, SearchDiscoveryProvider


def png_fixture():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b""))


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = urlsplit(self.path).path
        if path in {"/301", "/302"}:
            self.send_response(int(path[1:]))
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if path == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if path == "/redirect-out":
            self.send_response(302)
            self.send_header("Location", "http://example.org/not-authorized")
            self.end_headers()
            return
        status = int(path[1:]) if path[1:].isdigit() else 200
        body = {"/api": b'{"value": 12}', "/search": b'{"results":[{"url":"https://example.org/"}]}',
                "/invalid": b'{"value":"bad"}', "/malformed": b'not-json'}.get(path, b"<!doctype html><h1>Local provider fixture</h1>")
        self.send_response(status)
        self.send_header("Content-Type", "application/json" if path in {"/api", "/search", "/invalid"} else "text/html")
        if status == 429:
            self.send_header("Retry-After", "0")
        self.send_header("Set-Cookie", "secret=value")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


class ProviderTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self.stop_server)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"
        port = self.server.server_port

        class LocalProxy(PinnedEgressProxy):
            HTTP_PORTS = {port}

            async def _resolve_public(self, host, requested_port):
                if host != "127.0.0.1" or requested_port != port:
                    raise PermissionError("unexpected fixture destination")
                return ("127.0.0.1",)

        self.proxy = LocalProxy
        self.clock = SystemPhysicalClock()
        self.store = SQLiteEventStore(Path(self.temp.name) / "events.sqlite3")
        self.artifacts = ProviderArtifactStore(Path(self.temp.name) / "blobs")
        self.client = PinnedHttpClient(self.store, self.authorize, self.clock, proxy_factory=LocalProxy,
            policy=RetryPolicy(max_attempts=2, base_seconds=0.01, max_seconds=0.1,
                               max_duration_seconds=2, min_host_interval_seconds=0.001))

    def stop_server(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)

    def authorize(self, url, kind):
        return AuthorizationCheck(AuthorizationState.VERIFIED, "fixture-permit") if url.startswith(self.origin + "/") else AuthorizationCheck(AuthorizationState.UNKNOWN)

    def request(self, path, kind):
        return ProviderRequest(str(uuid4()), self.origin + path, datetime.now(timezone.utc), kind)

    async def test_orchestrated_http_persists_selection_and_evidence(self):
        from tmo.application.observation_orchestrator import ObservationOrchestrator
        from tmo.application.source_planning import SourceAdapterRegistry, SourceCapabilityRegistry, SourcePlanner
        from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability
        now = datetime.now(timezone.utc)
        capture = CaptureRequest.create(self.origin + "/ok", now - timedelta(days=1), now)
        ProjectionService(self.store).commit_request(capture)
        sources = SourceCapabilityRegistry(
            [SourceCapability("fixture", self.origin, "http", "1", Kind.HTTP_DOCUMENT,
                              TechnicalCapability.SOURCE_ADDRESSABLE, 1, 0.001, 60)],
            [SourceAuthorization("fixture", "http", Kind.HTTP_DOCUMENT, self.origin + "/ok", False,
                                 AuthorizationState.VERIFIED, "fixture-permit", retention_seconds=60)])
        authorize = sources.authorizer("http")
        self.client.authorize = authorize
        provider = HttpObservationProvider(self.client, authorize, self.artifacts)
        adapters = SourceAdapterRegistry([provider])
        planner = SourcePlanner(sources, adapters)
        orchestrator = ObservationOrchestrator(self.store, planner, adapters)
        request = ProviderRequest(str(capture.request_id), capture.original_url, capture.target_utc, Kind.HTTP_DOCUMENT)
        result = await orchestrator.observe(request)
        self.assertEqual(result.status, "OBSERVED")
        self.assertTrue((await orchestrator.observe(request)).reused)
        self.assertTrue(any(e.envelope.event_type == "ProviderObservationRecorded" for e in self.store.list_events()))
        self.assertEqual(self.store.get_provider_result(request.capture_id), result.normalized)
        self.assertEqual(result.normalized.response_status, 200)
        self.assertEqual(result.normalized.content_type, "text/html")

    async def test_discovery_persists_as_discovered(self):
        from tmo.application.observation_orchestrator import ObservationOrchestrator
        from tmo.application.source_planning import SourceAdapterRegistry, SourceCapabilityRegistry, SourcePlanner
        from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability
        from tmo.domain.observation_result import ResultStatus
        now = datetime.now(timezone.utc)
        capture = CaptureRequest.create(self.origin + "/page", now - timedelta(days=1), now)
        ProjectionService(self.store).commit_request(capture)
        kind = Kind.SEARCH_DISCOVERY
        sources = SourceCapabilityRegistry(
            [SourceCapability("fixture", self.origin, "search-discovery", "1", kind,
                              TechnicalCapability.SOURCE_ADDRESSABLE, 1, 0, 60)],
            [SourceAuthorization("fixture", "search-discovery", kind, self.origin + "/", True,
                                 AuthorizationState.VERIFIED, "fixture-permit", retention_seconds=60)])
        authorize = sources.authorizer("search-discovery")
        self.client.authorize = authorize
        provider = SearchDiscoveryProvider(self.client, authorize, self.artifacts, endpoint=self.origin + "/search",
            service_name="fixture", query="clock", parse_results=lambda data: data["results"])
        adapters = SourceAdapterRegistry([provider])
        orchestrator = ObservationOrchestrator(self.store, SourcePlanner(sources, adapters), adapters)
        request = ProviderRequest(str(capture.request_id), capture.original_url, capture.target_utc, kind)
        result = await orchestrator.observe(request)
        self.assertEqual(result.status, "DISCOVERED")
        self.assertEqual(result.normalized.result_status, ResultStatus.DISCOVERED)
        self.assertEqual((await orchestrator.observe(request)).status, "DISCOVERED")
        from tmo.application.reconciliation import ReconciliationService
        reconciliation = ReconciliationService(self.store, artifact_store=self.artifacts).reconcile(request.capture_id)
        self.assertEqual(reconciliation.outcome, "OBSERVATION_UNAVAILABLE")
        self.assertEqual(reconciliation.provider_evidence.observation_type, Kind.SEARCH_DISCOVERY.value)

    async def test_http_redirect_hash_and_denial(self):
        provider = HttpObservationProvider(self.client, self.authorize, self.artifacts)
        evidence = await provider.observe(self.request("/redirect", Kind.HTTP_DOCUMENT))
        manifest = provider.get_provenance(evidence)
        self.assertEqual(manifest["final_url"], self.origin + "/ok")
        self.assertEqual(manifest["redirects"], [self.origin + "/redirect"])
        self.assertNotIn("set-cookie", manifest["headers"])
        self.assertEqual(hashlib.sha256(provider.retrieve_artifact(evidence.artifact_reference)).hexdigest(), evidence.artifact_sha256)
        self.assertFalse(provider.capabilities.can_produce_screenshot)
        with self.assertRaises(AccessFailure) as denied:
            await provider.observe(self.request("/403", Kind.HTTP_DOCUMENT))
        self.assertEqual(denied.exception.classification.category, "FORBIDDEN_UNKNOWN_CAUSE")
        with self.assertRaises(PermissionError):
            await provider.observe(self.request("/ok", Kind.HTTP_DOCUMENT))

    async def test_http_statuses_and_bounded_retry(self):
        for status in (401, 404, 408, 429, 500, 503):
            with self.subTest(status=status):
                # Separate database keeps persistent denial scoped to its own scenario.
                self.store = SQLiteEventStore(Path(self.temp.name) / f"{status}.sqlite3")
                self.client = PinnedHttpClient(self.store, self.authorize, self.clock, proxy_factory=self.proxy,
                    policy=RetryPolicy(max_attempts=2, base_seconds=0.01, max_seconds=0.1,
                                       max_duration_seconds=2, min_host_interval_seconds=0.001))
                provider = HttpObservationProvider(self.client, self.authorize, self.artifacts)
                with self.assertRaises(AccessFailure) as failure:
                    await provider.observe(self.request(f"/{status}", Kind.HTTP_DOCUMENT))
                self.assertEqual(failure.exception.status, status)
                responses = [e for e in self.store.list_events() if e.envelope.event_type == "ProviderHttpResponse"]
                self.assertEqual(len(responses), 1 if status in (401, 404) else 2)

    async def test_redirect_authorization_and_transport_failure(self):
        import ssl
        from tmo.infrastructure.access_resilience import TransportFailure
        provider = HttpObservationProvider(self.client, self.authorize, self.artifacts)
        with self.assertRaises(PermissionError):
            await provider.observe(self.request("/redirect-out", Kind.HTTP_DOCUMENT))
        with patch.object(self.client, "_exchange", side_effect=ssl.SSLError("fixture")):
            with self.assertRaises(TransportFailure) as failure:
                await provider.observe(self.request("/ok", Kind.HTTP_DOCUMENT))
        self.assertEqual(failure.exception.classification.category, "TLS")
        events = [e.envelope for e in self.store.list_events()]
        self.assertTrue(any(e.event_type == "DiagnosticEvidenceRecorded" and
                            e.payload["stage"] == "http_retrieval" for e in events))

    async def test_redirect_codes_and_transport_failure_matrix(self):
        import socket
        import ssl
        from tmo.infrastructure.access_resilience import TransportFailure
        provider = HttpObservationProvider(self.client, self.authorize, self.artifacts)
        for status in (301, 302):
            with self.subTest(status=status):
                evidence = await provider.observe(self.request(f"/{status}", Kind.HTTP_DOCUMENT))
                self.assertEqual(provider.get_provenance(evidence)["final_url"], self.origin + "/ok")
        for error, category in ((socket.gaierror("fixture DNS"), "DNS"),
                                (ssl.SSLError("fixture TLS"), "TLS"),
                                (ConnectionResetError("fixture reset"), "CONNECTION_RESET")):
            with self.subTest(category=category):
                store = SQLiteEventStore(Path(self.temp.name) / (category + ".sqlite3"))
                client = PinnedHttpClient(store, self.authorize, self.clock, proxy_factory=self.proxy,
                    policy=RetryPolicy(max_attempts=1, base_seconds=0.01, max_seconds=0.1,
                                       max_duration_seconds=2, min_host_interval_seconds=0.001))
                provider = HttpObservationProvider(client, self.authorize, self.artifacts)
                with patch.object(client, "_exchange", side_effect=error):
                    with self.assertRaises(TransportFailure) as failure:
                        await provider.observe(self.request("/ok", Kind.HTTP_DOCUMENT))
                self.assertEqual(failure.exception.classification.category, category)

    async def test_api_failure_matrix(self):
        for route, expected in (("/401", 401), ("/429", 429)):
            with self.subTest(route=route):
                store = SQLiteEventStore(Path(self.temp.name) / ("api" + route[1:] + ".sqlite3"))
                client = PinnedHttpClient(store, self.authorize, self.clock, proxy_factory=self.proxy,
                    policy=RetryPolicy(max_attempts=1, base_seconds=0.01, max_seconds=0.1,
                                       max_duration_seconds=2, min_host_interval_seconds=0.001))
                provider = AuthorizedApiObservationProvider(client, self.authorize, self.artifacts,
                    endpoint=self.origin + route, api_identity="fixture", api_version="1",
                    validate_schema=lambda value: value)
                with self.assertRaises(AccessFailure) as failure:
                    await provider.observe(self.request("/page", Kind.STRUCTURED_API_OBSERVATION))
                self.assertEqual(failure.exception.status, expected)
        import json
        provider = AuthorizedApiObservationProvider(self.client, self.authorize, self.artifacts,
            endpoint=self.origin + "/malformed", api_identity="fixture", api_version="1", validate_schema=lambda v: v)
        with self.assertRaises(json.JSONDecodeError):
            await provider.observe(self.request("/page", Kind.STRUCTURED_API_OBSERVATION))

    async def test_manual_invalid_submission_matrix(self):
        from dataclasses import replace
        provider = ManualVisualObservationProvider(self.authorize, self.artifacts, self.store,
                                                   lambda operator, ref: operator == "operator-1")
        for invalid in ({"declaration": ""}, {"png": b"invalid"}, {"operator_id": "unknown"},
                        {"observed_at_utc": None}):
            with self.subTest(fields=tuple(invalid)):
                request = self.request("/page", Kind.MANUAL_SCREENSHOT)
                submission = ManualSubmission("operator-1", "fixture-permit", request.requested_url,
                    request.target_utc, png_fixture(), "Operator declaration")
                with self.assertRaises((PermissionError, ValueError)):
                    await provider.observe(request, replace(submission, **invalid))

    async def test_api_schema_and_discovery_are_distinct(self):
        def validate(data):
            if type(data.get("value")) is not int:
                raise ValueError("invalid value")
            return {"value": data["value"]}
        api = AuthorizedApiObservationProvider(self.client, self.authorize, self.artifacts,
            endpoint=self.origin + "/api", api_identity="fixture", api_version="1", validate_schema=validate)
        result = await api.observe(self.request("/page", Kind.STRUCTURED_API_OBSERVATION))
        self.assertEqual(json.loads(api.retrieve_artifact(result.artifact_reference)), {"value": 12})
        self.assertNotIn("Bearer secret", str(api.get_provenance(result)))
        with self.assertRaises(ValueError):
            AuthorizedApiObservationProvider(self.client, self.authorize, self.artifacts,
                endpoint=self.origin + "/api", api_identity="fixture", api_version="1", validate_schema=validate,
                headers_factory=lambda _: {"Authorization": "Bearer secret"})
        api.endpoint = self.origin + "/invalid"
        with self.assertRaises(ValueError):
            await api.observe(self.request("/page", Kind.STRUCTURED_API_OBSERVATION))
        search = SearchDiscoveryProvider(self.client, self.authorize, self.artifacts, endpoint=self.origin + "/search",
            service_name="fixture", query="clock", parse_results=lambda data: data["results"])
        result = await search.observe(self.request("/page", Kind.SEARCH_DISCOVERY))
        self.assertEqual(result.observation_type, Kind.SEARCH_DISCOVERY)
        self.assertFalse(search.capability_check(self.request("/page", Kind.BROWSER_SCREENSHOT)))

    async def test_manual_import_and_tamper(self):
        provider = ManualVisualObservationProvider(self.authorize, self.artifacts, self.store,
                                                   lambda operator, ref: operator == "operator-1")
        request = self.request("/page", Kind.MANUAL_SCREENSHOT)
        submission = ManualSubmission("operator-1", "fixture-permit", request.requested_url,
            request.target_utc, png_fixture(), "Operator captured the authorized page")
        result = await provider.observe(request, submission)
        self.assertEqual(validate_png(provider.retrieve_artifact(result.artifact_reference)), (1, 1))
        with self.assertRaises(ValueError):
            validate_png(submission.png[:-1])
        from dataclasses import replace
        invalid_request = self.request("/page", Kind.MANUAL_SCREENSHOT)
        with self.assertRaises(PermissionError):
            await provider.observe(invalid_request, replace(submission, declaration=""))
        with self.assertRaises(ValueError):
            await provider.observe(request, submission)
        with self.assertRaises(ValueError):
            await provider.observe(self.request("/page", Kind.MANUAL_SCREENSHOT), submission)
        path = Path(self.temp.name) / "blobs" / (result.artifact_reference + ".blob")
        path.write_bytes(b"tampered")
        with self.assertRaises(IOError):
            provider.retrieve_artifact(result.artifact_reference)

    async def test_browser_real_chromium_uses_existing_fence(self):
        now = datetime.now(timezone.utc)
        request = CaptureRequest.create(self.origin + "/ok", now - timedelta(days=1), now)
        ProjectionService(self.store).commit_request(request)
        provider = BrowserObservationProvider(self.store, MediaStore(Path(self.temp.name) / "media"),
                                             self.authorize, self.artifacts)
        local_proxy = self.proxy
        def fixture_guard(url):
            if not url.startswith(self.origin + "/"):
                raise PermissionError("unexpected fixture URL")
        with patch("tmo.infrastructure.observation_providers.browser.ScopedPlaywrightCapture._proxy",
                   lambda _: local_proxy()), patch.object(BrowserRequestGuard, "validate_url", side_effect=fixture_guard):
            result = await provider.observe(ProviderRequest(str(request.request_id), request.original_url,
                                                            request.target_utc, Kind.BROWSER_SCREENSHOT))
        self.assertTrue(provider.retrieve_artifact(result.artifact_reference).startswith(b"\x89PNG"))
        self.assertEqual(provider.get_provenance(result)["format"], "PNG")
        reopened = BrowserObservationProvider(SQLiteEventStore(self.store.database_path),
            MediaStore(Path(self.temp.name) / "media"), self.authorize, self.artifacts)
        with patch("playwright.async_api.BrowserType.launch", side_effect=AssertionError("duplicate launch")):
            with self.assertRaises(ValueError):
                await reopened.observe(ProviderRequest(str(request.request_id), request.original_url,
                                                       request.target_utc, Kind.BROWSER_SCREENSHOT))
        self.assertEqual(provider.get_provenance(result)["final_url"], request.original_url)
        self.assertEqual(provider.get_provenance(result)["main_document_status"], 200)
        self.assertTrue(provider.get_provenance(result)["browser_observation_id"])
        from tmo.application.evidence_validation import validate_evidence
        validate_evidence(Kind.BROWSER_SCREENSHOT, result, provider.get_provenance(result),
                          provider.retrieve_artifact(result.artifact_reference))
        with self.assertRaises(ValueError):
            await provider.observe(ProviderRequest(str(request.request_id), request.original_url,
                                                   request.target_utc, Kind.BROWSER_SCREENSHOT))

    async def test_browser_main_document_denial_has_no_screenshot(self):
        now = datetime.now(timezone.utc)
        request = CaptureRequest.create(self.origin + "/403", now - timedelta(days=1), now)
        ProjectionService(self.store).commit_request(request)
        provider = BrowserObservationProvider(self.store, MediaStore(Path(self.temp.name) / "media"),
                                             self.authorize, self.artifacts)
        local_proxy = self.proxy
        def fixture_guard(url):
            if not url.startswith(self.origin + "/"):
                raise PermissionError("unexpected fixture URL")
        with patch("tmo.infrastructure.observation_providers.browser.ScopedPlaywrightCapture._proxy",
                   lambda _: local_proxy()), patch.object(BrowserRequestGuard, "validate_url", side_effect=fixture_guard):
            with self.assertRaises(AccessFailure):
                await provider.observe(ProviderRequest(str(request.request_id), request.original_url,
                                                       request.target_utc, Kind.BROWSER_SCREENSHOT))
        self.assertFalse(any(e.envelope.event_type == "CaptureCompleted" for e in self.store.list_events()))
