"""Bounded, authorized GET requests through the existing pinned egress proxy."""
import asyncio
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import timedelta
import http.client
import socket
import ssl
import time
from urllib.parse import urljoin, urlsplit
from uuid import uuid4

from tmo.domain.events import EventEnvelope
from tmo.domain.provider_contracts import ObservationType as Kind, ProviderCapabilities
from tmo.infrastructure.access_resilience import (
    AccessFailure, RetryPolicy, TransportFailure, classify, filtered_headers, retry_after_seconds, safe_endpoint,
)
from tmo.infrastructure.access_resilience.admission import HostAdmission
from tmo.infrastructure.egress_proxy import PinnedEgressProxy
from tmo.infrastructure.access_forensics import ForensicSession, active_session
from .base import fenced_observation, AuthorizedProvider, validate_endpoint


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: dict
    body: bytes


class PinnedHttpClient:
    def __init__(self, store, authorize, clock, *, policy=RetryPolicy(), timeout=10, max_bytes=8*1024*1024,
                 proxy_factory=PinnedEgressProxy):
        if not 0 < timeout <= 60 or not 0 < max_bytes <= 32*1024*1024:
            raise ValueError("invalid HTTP limits")
        self.store, self.authorize, self.clock = store, authorize, clock
        self.policy, self.timeout, self.max_bytes = policy, timeout, max_bytes
        self.proxy_factory = proxy_factory
        self.admission = HostAdmission(store, clock, default_interval=policy.min_host_interval_seconds)

    def _event(self, capture_id, kind, payload):
        return self.store.append(EventEnvelope(uuid4(), kind, capture_id, 1, self.clock.now_utc(), payload, capture_id))

    @contextmanager
    def _forensics(self, capture_id, attempt_id, url, predecessor):
        session = ForensicSession(capture_id, attempt_id, capture_id, url, self.clock)
        start = session.event("ForensicSessionStarted", {}, predecessor)
        self.store.append(start)
        token = active_session.set(session)
        try:
            with session.span("http_retrieval", method="GET"):
                yield
        except BaseException:
            session.failed = True
            raise
        finally:
            active_session.reset(token)
            self.store.append_many(session.writes(start.event_id, continuation=True, finish=True))

    def _exchange(self, proxy_address, url, headers):
        proxy, dest = urlsplit(proxy_address), urlsplit(url)
        if dest.scheme == "https":
            conn = http.client.HTTPSConnection(proxy.hostname, proxy.port, timeout=self.timeout,
                                               context=ssl.create_default_context())
            conn.set_tunnel(dest.hostname, dest.port or 443)
            path = (dest.path or "/") + ("?" + dest.query if dest.query else "")
        else:
            conn = http.client.HTTPConnection(proxy.hostname, proxy.port, timeout=self.timeout)
            path = url
        try:
            conn.request("GET", path, headers=headers)
            response = conn.getresponse()
            fields = {k.lower(): v for k, v in response.getheaders()}
            deadline = time.monotonic() + self.timeout
            body = bytearray()
            while True:
                if time.monotonic() > deadline:
                    raise TimeoutError("HTTP response exceeded its read budget")
                chunk = response.read1(min(64 * 1024, self.max_bytes + 1 - len(body)))
                if not chunk:
                    break
                body.extend(chunk)
                if len(body) > self.max_bytes:
                    raise ValueError("HTTP response exceeds the configured byte limit")
            return HttpResponse(response.status, fields, bytes(body))
        finally:
            conn.close()

    async def get(self, request, kind, *, headers_factory=None, parameters=None):
        url = validate_endpoint(request.requested_url)
        redirects, started = [], time.monotonic()
        for attempt in range(1, self.policy.max_attempts + 1):
            while True:
                now = self.clock.now_utc()
                if not request.target_utc - timedelta(seconds=10) <= now <= request.target_utc + timedelta(seconds=30):
                    raise TimeoutError("HTTP observation window is closed")
                check = self.authorize(url, kind)
                if check.state.value != "AUTHORIZATION_VERIFIED" or not check.evidence_reference:
                    raise PermissionError("HTTP destination lacks documented authorization")
                endpoint = safe_endpoint(url)
                attempt_id = str(uuid4())
                reservation, delay = self.admission.reserve(request.capture_id, attempt_id, endpoint,
                    self.clock.now_utc() + timedelta(seconds=self.policy.max_duration_seconds))
                if reservation:
                    break
                if time.monotonic() - started + delay >= self.policy.max_duration_seconds:
                    raise TimeoutError("HTTP admission exceeded its time budget")
                await asyncio.sleep(min(delay, 1))
            try:
                started_event = self._event(request.capture_id, "ProviderHttpStarted", {"endpoint": endpoint, "method": "GET", "attempt": attempt})
                headers = headers_factory(url) if headers_factory else {}
                with self._forensics(request.capture_id, attempt_id, url, started_event.envelope.event_id):
                    async with self.proxy_factory() as proxy:
                        try:
                            from urllib.parse import urlencode
                            wire_url = url + ("?" + urlencode(parameters) if parameters else "")
                            response = await asyncio.to_thread(self._exchange, proxy.address, wire_url, headers)
                        except (OSError, http.client.HTTPException) as error:
                            category = ("TLS" if isinstance(error, ssl.SSLError) else
                                        "DNS" if isinstance(error, socket.gaierror) else
                                        "CONNECTION_TIMEOUT" if isinstance(error, TimeoutError) else "CONNECTION_RESET")
                            raise TransportFailure(category, url) from error
                stamp = self.clock.now_utc()
                self._event(request.capture_id, "ProviderHttpResponse", {
                    "endpoint": endpoint, "status": response.status, "headers": filtered_headers(response.headers),
                    "attempt": attempt, "observed_at_utc": stamp.isoformat()})
                if response.status in {301, 302, 303, 307, 308}:
                    if headers_factory or parameters or len(redirects) >= 5 or not response.headers.get("location"):
                        raise AccessFailure(response.status, url)
                    destination = validate_endpoint(urljoin(url, response.headers["location"]))
                    if destination == url or destination in redirects:
                        raise ValueError("HTTP redirect loop")
                    redirects.append(url)
                    url = destination
                    # Redirects consume the bounded request budget and are authorized on the next iteration.
                    continue
                if 200 <= response.status < 300:
                    if stamp > request.target_utc + timedelta(seconds=30):
                        raise TimeoutError("HTTP response arrived after the observation window")
                    return response, url, tuple(redirects), stamp
                retry = retry_after_seconds(response.headers.get("retry-after"), stamp)
                failure = AccessFailure(response.status, url, retry_after=retry, redirects=tuple(redirects),
                                        headers=response.headers)
            except TransportFailure as error:
                failure, retry = error, None
            finally:
                self.admission.release(request.capture_id, attempt_id, endpoint, reservation)
            classification = failure.classification
            delay = self.policy.delay(classification, attempt, time.monotonic() - started,
                                     int(retry) if retry else None)
            self._event(request.capture_id, "AccessFailureClassified", {
                "endpoint": endpoint, "category": classification.category, "http_status": failure.status,
                "scope": failure.scope, "disposition": failure.disposition, "headers": failure.headers,
                "redirect_origins": list(failure.redirects), "retry_allowed": delay is not None})
            if delay is None:
                history = self.store.list_events()
                failures = 0
                for entry in reversed(history):
                    event = entry.envelope
                    if event.payload.get("endpoint") != endpoint:
                        continue
                    if event.event_type in {"AccessGranted", "AccessRecoveryAuthorized"}:
                        break
                    if event.event_type == "AccessFailureClassified":
                        failures += 1
                if classification.category in {"FORBIDDEN_UNKNOWN_CAUSE", "AUTHENTICATION"} or failures >= 3:
                    self._event(request.capture_id, "AccessRecoveryRequired", {"endpoint": endpoint,
                                "reason": classification.category if not classification.transient else "circuit_open"})
                raise failure
            await asyncio.sleep(delay)
        raise ValueError("HTTP redirect or retry budget exhausted")


class HttpObservationProvider(AuthorizedProvider):
    provider_id = "http"
    capabilities = ProviderCapabilities(frozenset({Kind.HTTP_DOCUMENT}), ("No browser rendering or screenshot",),
        False, ("Exact endpoint and response retention permission",), ("request_url", "response_status", "sha256"))

    def __init__(self, client, authorize, artifacts, *, clock=None):
        super().__init__(authorize, artifacts, clock=clock or client.clock)
        self.client = client

    @fenced_observation
    async def observe(self, request):
        self.require_type(request)
        self.require_authorized(request.requested_url, Kind.HTTP_DOCUMENT)
        self.require_window(request)
        response, final, redirects, stamp = await self.client.get(request, Kind.HTTP_DOCUMENT)
        return self.record(request, Kind.HTTP_DOCUMENT, stamp,
            self.require_authorized(final, Kind.HTTP_DOCUMENT), response.body,
            {"requested_url": request.requested_url, "final_url": final, "redirects": redirects, "method": "GET",
             "status": response.status, "headers": filtered_headers(response.headers)})
