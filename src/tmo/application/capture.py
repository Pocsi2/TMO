"""Playwright factual capture orchestration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from importlib.metadata import version as package_version
import struct
import platform
import time
import warnings
from typing import Awaitable, Callable
from uuid import UUID, uuid4

from tmo.domain.observation import ObservationArtifact
from tmo.domain.events import EventEnvelope, EventWrite, MediaMetadata
from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow, require_aware_utc
from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict, active_fence
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict, SQLiteEventStore
from tmo.infrastructure.access_resilience import AccessFailure, RetryPolicy, TransportFailure, transport_category, safe_endpoint, retry_after_seconds
from tmo.infrastructure.access_resilience.admission import HostAdmission
from tmo.infrastructure.access_resilience.authorized import AuthorizedSession, AuthorizedAPI
from tmo.infrastructure.access_forensics import ForensicSession, Outcome, active_session, stage
from tmo.infrastructure.access_forensics.reporting import publish_session


class CaptureFailed(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class CaptureRetryPolicy:
    max_attempts: int = 1
    delay_seconds: float = 0.0

    def __post_init__(self) -> None:
        if not 1 <= self.max_attempts <= 10 or not 0 <= self.delay_seconds <= 60:
            raise ValueError("retry policy requires 1–10 attempts and a 0–60 second delay")


class PlaywrightCapture:
    def __init__(self, media_store: MediaStore, *, timeout_ms: int = 15_000,
                 viewport: tuple[int, int] = (1280, 800),
                 clock: PhysicalClock | None = None, max_screenshot_bytes: int = 32 * 1024 * 1024,
                 visible_page_observer: Callable[[str, str, datetime], None] | None = None,
                 browser_launched: Callable[[datetime], None] | None = None,
                 authorized_session: AuthorizedSession | None = None,
                 block_service_workers: bool = False,
                 navigation_observer: Callable[[str, str, dict], None] | None = None,
                 resource_observer=None, capture_mode="VIEWPORT", extended_height=2400) -> None:
        if not 1 <= timeout_ms <= 120_000 or min(viewport) <= 0 or viewport[0] > 3840 or viewport[1] > 2160:
            raise ValueError("capture timeout or viewport is outside its supported bound")
        if not 1 <= max_screenshot_bytes <= 32 * 1024 * 1024:
            raise ValueError("screenshot byte cap must be between 1 byte and 32 MiB")
        self.media_store = media_store
        self.timeout_ms = timeout_ms
        self.viewport = viewport
        self.clock = clock or SystemPhysicalClock()
        self.max_screenshot_bytes = max_screenshot_bytes
        self.visible_page_observer = visible_page_observer
        self.browser_launched = browser_launched
        self.authorized_session = authorized_session
        self.block_service_workers = block_service_workers
        self.navigation_observer = navigation_observer
        self.resource_observer = resource_observer
        from tmo.application.vertical_capture import validate_mode
        validate_mode(capture_mode, extended_height)
        self.capture_mode = capture_mode
        self.extended_height = extended_height
        self.last_render_metadata = None

    def _proxy(self) -> PinnedEgressProxy:
        return PinnedEgressProxy()

    def _request_guard(self) -> BrowserRequestGuard:
        return BrowserRequestGuard()

    @staticmethod
    def _png_dimensions(content: bytes) -> tuple[int, int]:
        if len(content) < 24 or content[:8] != b"\x89PNG\r\n\x1a\n" or content[12:16] != b"IHDR":
            raise CaptureFailed("browser did not return a valid PNG screenshot")
        width, height = struct.unpack(">II", content[16:24])
        if width < 1 or height < 1:
            raise CaptureFailed("screenshot PNG dimensions are invalid")
        return width, height

    async def capture(self, request_id: str, attempt_id: str, url: str, window: CaptureWindow,
                      on_started: Callable[[datetime], Awaitable[None]]) -> ObservationArtifact:
        self._request_guard().validate_url(url)
        if not window.contains(self.clock.now_utc()):
            raise CaptureFailed("capture attempt did not start inside the physical capture window")
        from playwright.async_api import async_playwright

        async with self._proxy() as proxy:
            async with async_playwright() as playwright:
                started = self.clock.now_utc()
                if not window.contains(started):
                    raise CaptureFailed("capture attempt did not start inside the physical capture window")
                await on_started(started)
                try:
                    with stage("browser_launch"):
                        browser = await playwright.chromium.launch(
                            headless=True, proxy={"server": proxy.address},
                            args=["--disable-quic", "--disable-webrtc", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
                        )
                except Exception as error:
                    raise TransportFailure("BROWSER_INITIALIZATION", url) from error
                result = None
                try:
                    if self.browser_launched is not None:
                        self.browser_launched(self.clock.now_utc())
                    if active_session.get() is not None:
                        active_session.get().record_safely("browser_tls_details", Outcome.NOT_SUPPORTED)
                    options = {"viewport": {"width": self.viewport[0], "height": self.viewport[1]}}
                    if self.block_service_workers:
                        options["service_workers"] = "block"
                    if self.authorized_session is not None:
                        options["storage_state"] = self.authorized_session.state_for(url)
                    with stage("browser_context"):
                        context = await browser.new_context(**options)
                    try:
                        await context.route("**/*", self._request_guard().handle)
                        page = await context.new_page()
                        adapter = getattr(self, "composition_adapter", None)
                        if adapter:
                            adapter.attach(page)
                        counts = {"page_errors": 0, "console_errors": 0, "failed_resources": 0,
                                  "failed_subresources": 0, "subresource_http_errors": 0,
                                  "subresource_access_denials": []}
                        if self.navigation_observer is not None:
                            def count_error(key):
                                counts[key] += 1
                            page.on("pageerror", lambda _: count_error("page_errors"))
                            page.on("console", lambda message: count_error("console_errors") if message.type == "error" else None)
                            def count_failure(request):
                                counts["failed_resources"] += 1
                                if not request.is_navigation_request() or request.frame != page.main_frame:
                                    counts["failed_subresources"] += 1
                            page.on("requestfailed", count_failure)
                            def count_response(response):
                                request = response.request
                                main = request.is_navigation_request() and request.frame == page.main_frame
                                if not main and response.status >= 400:
                                    counts["subresource_http_errors"] += 1
                                    if response.status in {401, 403} and len(counts["subresource_access_denials"]) < 32:
                                        counts["subresource_access_denials"].append({
                                            "origin": safe_endpoint(request.url), "status": response.status,
                                            "scope": "SUBRESOURCE", "disposition": "ACCESS_DENIED",
                                            "resource_type": request.resource_type})
                            page.on("response", count_response)
                        render_resources = {}
                        resource_overflow = [False]
                        if self.resource_observer is not None:
                            def report_resource(request, status=None, failed=False):
                                from urllib.parse import urlsplit
                                if urlsplit(request.url).scheme not in ("http", "https"):
                                    return
                                key = (request.url, request.resource_type)
                                if key not in render_resources and len(render_resources) >= 2048:
                                    resource_overflow[0] = True
                                    return
                                render_resources[key] = {"url": request.url, "resource_type": request.resource_type,
                                    "main": request.is_navigation_request() and request.frame == page.main_frame,
                                    "status": status, "failed": failed or (status is not None and status >= 400)}
                            page.on("response", lambda response: report_resource(response.request, response.status))
                            page.on("requestfailed", lambda request: report_resource(request, failed=True))
                        session = active_session.get()
                        if session is not None:
                            def resource_event(kind, request, status=None):
                                try:
                                    evidence = {"origin": safe_endpoint(request.url), "resource_type": request.resource_type,
                                                "main": request.is_navigation_request() and request.frame == page.main_frame}
                                    if status is not None:
                                        evidence["status"] = status
                                        evidence["scope"] = "MAIN_DOCUMENT" if evidence["main"] else "SUBRESOURCE"
                                        if status in {401, 403}:
                                            evidence["disposition"] = "ACCESS_DENIED"
                                    failed = kind == "resource_failed" or (status is not None and status >= 400)
                                    session.record_safely(kind, Outcome.FAILURE if failed else Outcome.SUCCESS,
                                                          evidence=evidence)
                                except Exception:
                                    session.dropped += 1
                            page.on("request", lambda request: resource_event("resource_requested", request))
                            page.on("response", lambda response: resource_event("resource_response", response.request, response.status))
                            page.on("requestfailed", lambda request: resource_event("resource_failed", request))
                            page.on("requestfinished", lambda request: resource_event("resource_finished", request))
                            page.on("pageerror", lambda _: session.record_safely("page_error", Outcome.FAILURE, error_class="PageError"))
                        navigation_started = self.clock.now_utc()
                        with stage("navigation", origin=url, readiness="domcontentloaded"):
                            response = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                        navigation_finished = self.clock.now_utc()
                        if response is None:
                            raise CaptureFailed("navigation did not return an HTTP response")
                        if self.navigation_observer is not None:
                            redirects, previous = [], response.request.redirected_from
                            while previous is not None and len(redirects) < 20:
                                redirects.append(safe_endpoint(previous.url))
                                previous = previous.redirected_from
                            self.navigation_observer(request_id, attempt_id, {
                                "navigation_started_at_utc": navigation_started.isoformat(),
                                "navigation_finished_at_utc": navigation_finished.isoformat(),
                                "main_document_status": response.status, "redirect_origins": list(reversed(redirects)),
                            })
                        if session is not None:
                            session.record_safely("main_http_response", Outcome.SUCCESS, evidence={"status": response.status})
                        if not response.ok:
                            headers = await response.all_headers()
                            redirects = []
                            previous = response.request.redirected_from
                            while previous is not None and len(redirects) < 20:
                                redirects.append(previous.url)
                                previous = previous.redirected_from
                            raise AccessFailure(response.status, response.url,
                                                retry_after=retry_after_seconds(headers.get("retry-after"), self.clock.now_utc()),
                                                redirects=tuple(reversed(redirects)), browser_version=browser.version,
                                                headers=headers, scope="MAIN_DOCUMENT")
                        from tmo.application.vertical_capture import prepare_vertical, take_vertical
                        with stage("rendering", readiness="load"):
                            if self.capture_mode == "VIEWPORT":
                                await page.wait_for_load_state("load", timeout=self.timeout_ms)
                            else:
                                from playwright.async_api import TimeoutError as PlaywrightTimeout
                                try:
                                    await page.wait_for_load_state("load", timeout=min(1000, self.timeout_ms))
                                except PlaywrightTimeout:
                                    pass  # Optional third-party resources may still be loading.
                            render = await prepare_vertical(page, self.capture_mode, self.extended_height,
                                                            self.viewport, self.timeout_ms)
                            self.last_render_metadata = {"capture_mode": self.capture_mode,
                                "extended_height": self.extended_height, "document_scroll_height": render["height"],
                                "viewport": list(self.viewport), "device_scale_factor": render["scale"],
                                "lazy_scroll_steps": render["steps"],
                                "capture_dimensions": [render["captureWidth"], render["captureHeight"]]}
                        if self.resource_observer is not None:
                            from tmo.infrastructure.render_dependencies import classify_resource, VIEWPORT_EVIDENCE
                            urls = list(dict.fromkeys(key[0] for key in render_resources))
                            evidence = await page.evaluate(VIEWPORT_EVIDENCE,
                                {"urls": urls, "height": render["captureHeight"] if self.capture_mode != "VIEWPORT" else None,
                                 "width": render["captureWidth"] if self.capture_mode != "VIEWPORT" else None})
                            for item in render_resources.values():
                                self.resource_observer(classify_resource(item, evidence["found"].get(item["url"], {}),
                                                                        evidence["rendered"]))
                            for broken in evidence.get("broken", []):
                                item = {"url": broken["url"], "resource_type": "image", "failed": True, "status": None}
                                self.resource_observer(classify_resource(item, broken["evidence"], evidence["rendered"]))
                            if resource_overflow[0]:
                                self.resource_observer({"url": "resource-limit", "resource_type": "unknown",
                                    "status": None, "failed": True, "importance": "CRITICAL",
                                    "reason": "resource evidence limit exceeded", "visible": False, "fallback": False})
                        if self.visible_page_observer is not None:
                            try:
                                visible_text = await page.locator("body").inner_text(timeout=min(self.timeout_ms, 3_000))
                            except Exception:
                                visible_text = ""
                            self.visible_page_observer(page.url, visible_text[:32_768], self.clock.now_utc())
                        with stage("screenshot"):
                            screenshot = await take_vertical(page, self.capture_mode, render, self.timeout_ms)
                        if self.navigation_observer is not None:
                            self.navigation_observer(request_id, attempt_id, dict(counts))
                        if len(screenshot) > self.max_screenshot_bytes:
                            raise CaptureFailed("screenshot exceeds the configured byte limit")
                        image_width, image_height = self._png_dimensions(screenshot)
                        if (image_width, image_height) != (render["captureWidth"], render["captureHeight"]):
                            raise CaptureFailed("Screenshot dimensions differ from the requested document region")
                        captured = self.clock.now_utc()
                        if adapter:
                            try:
                                await adapter.finish(page, screenshot, captured)
                            except Exception as error:
                                # Optional composition evidence cannot invalidate the physical capture.
                                adapter.layout_sha256 = None
                                adapter.error_class = type(error).__name__
                        with stage("storage_and_hash_verification"):
                            path, size, digest = await asyncio.to_thread(self.media_store.store, request_id, attempt_id, screenshot)
                        result = (page.url, captured, browser.version, image_width, image_height, path, size, digest)
                    finally:
                        with stage("browser_context_close"):
                            await context.close()
                finally:
                    with stage("browser_close"):
                        await browser.close()
                if result is None:
                    raise CaptureFailed("browser capture produced no screenshot result")
                final_url, captured, browser_version, image_width, image_height, path, size, digest = result
                finished = self.clock.now_utc()
                return ObservationArtifact(
                    uuid4(), request_id, attempt_id, url, final_url, started, captured, finished,
                    browser_version, self.viewport[0], self.viewport[1],
                    image_width, image_height, "PNG", size, digest, str(path),
                )


class CaptureWorker:
    """Single-worker bounded queue; every job gets an isolated capture context."""

    def __init__(self, capture: PlaywrightCapture, *, max_pending: int = 4) -> None:
        if not 1 <= max_pending <= 32:
            raise ValueError("max_pending must be between 1 and 32")
        self.capture_service = capture
        self._lock = asyncio.Lock()
        self._max_pending = max_pending
        self._pending = 0

    async def capture(self, request_id: str, attempt_id: str, url: str,
                      window: CaptureWindow,
                      on_started: Callable[[datetime], Awaitable[None]]) -> ObservationArtifact:
        if self._pending >= self._max_pending:
            raise CaptureFailed("bounded capture queue is full")
        self._pending += 1
        try:
            async with self._lock:
                return await self.capture_service.capture(request_id, attempt_id, url, window, on_started)
        except Exception as error:
            if isinstance(error, (CaptureFailed, AccessFailure)):
                raise
            if type(error).__module__.startswith("playwright"):
                raise TransportFailure(transport_category(str(error)), url) from error
            raise CaptureFailed(f"capture attempt {attempt_id} failed: {type(error).__name__}") from error
        finally:
            self._pending -= 1


class FactualCaptureWorkflow:
    """Window-gated capture with append-only attempt and artifact events."""

    def __init__(self, worker: CaptureWorker, event_store: SQLiteEventStore,
                 clock: PhysicalClock | None = None, *, host_intervals: dict[str, float] | None = None,
                 diagnostics_enabled: bool = True) -> None:
        self.worker = worker
        self.event_store = event_store
        self.clock = clock or SystemPhysicalClock()
        self.host_intervals = dict(host_intervals or {})
        self.diagnostics_enabled = diagnostics_enabled

    @staticmethod
    def _event(request_id: str, event_type: str, payload: dict[str, object],
               occurred_at: datetime, *, causation_id: UUID | None = None,
               idempotency_key: str | None = None) -> EventEnvelope:
        return EventEnvelope(uuid4(), event_type, request_id, 1, occurred_at, payload,
                             request_id, causation_id=causation_id, idempotency_key=idempotency_key)

    def _scheduled_request(self, request_id: str) -> tuple[str, CaptureWindow, UUID]:
        events = [event for event in self.event_store.list_events()
                  if event.envelope.aggregate_id == request_id]
        requested = [event for event in events if event.envelope.event_type == "CaptureRequested"]
        scheduled = [event for event in events if event.envelope.event_type == "CaptureScheduled"]
        if len(requested) != 1 or len(scheduled) != 1:
            raise CaptureFailed("capture requires exactly one persisted request and schedule")
        request_event, schedule_event = requested[0], scheduled[0]
        if (schedule_event.envelope.causation_id != request_event.envelope.event_id
                and request_event.envelope.event_id not in schedule_event.causal_predecessors):
            raise CaptureFailed("persisted schedule is not causally linked to its request")
        url = request_event.envelope.payload.get("original_url")
        request_target = request_event.envelope.payload.get("target_utc")
        schedule_target = schedule_event.envelope.payload.get("target_utc")
        if not isinstance(url, str) or not url or not isinstance(request_target, str) or request_target != schedule_target:
            raise CaptureFailed("persisted request and schedule coordinates are inconsistent")
        try:
            target = require_aware_utc(
                datetime.fromisoformat(str(schedule_event.envelope.payload["target_utc"])), "target_utc"
            )
            window = CaptureWindow(
                datetime.fromisoformat(str(schedule_event.envelope.payload["window_start_utc"])),
                datetime.fromisoformat(str(schedule_event.envelope.payload["window_end_utc"])),
            )
        except (KeyError, TypeError, ValueError) as error:
            raise CaptureFailed("persisted capture window is invalid") from error
        if (window.start_utc != target - timedelta(seconds=10)
                or window.end_utc != target + timedelta(seconds=30)):
            raise CaptureFailed("persisted schedule does not match the frozen capture-window policy")
        return url, window, schedule_event.envelope.event_id

    def authorize_access_recovery(self, request_id: str, authorization_reference: str) -> UUID:
        # References are opaque identifiers supplied by the authorized operator.
        import re
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", authorization_reference):
            raise ValueError("a non-secret authorization reference is required")
        history = [e for e in self.event_store.list_events() if e.envelope.aggregate_id == request_id]
        required = next((e for e in reversed(history) if e.envelope.event_type in
                         {"AccessRecoveryRequired", "AccessRecoveryAuthorized"}), None)
        if required is None or required.envelope.event_type != "AccessRecoveryRequired":
            raise CaptureFailed("no access recovery is pending")
        event = self._event(request_id, "AccessRecoveryAuthorized", {
            "authorization_reference": authorization_reference, "method": "manual_authorized_retry",
            "endpoint": required.envelope.payload.get("endpoint"),
        }, self.clock.now_utc(), causation_id=required.envelope.event_id,
            idempotency_key=f"access-authorization:{required.envelope.event_id}")
        self.event_store.append(event, causal_predecessors=(required.envelope.event_id,))
        return event.event_id

    def run_authorized_api_recovery(self, request_id: str, provider: AuthorizedAPI) -> object:
        """Retrieve authorized API data separately from factual page capture."""
        url, _, _ = self._scheduled_request(request_id)
        provider.validate(url)
        history = [e.envelope for e in self.event_store.list_events()
                   if e.envelope.aggregate_id == request_id]
        required = next((e for e in reversed(history) if e.event_type in
                         {"AccessRecoveryRequired", "AccessRecoveryAuthorized"}), None)
        if required is None or required.event_type != "AccessRecoveryRequired":
            raise CaptureFailed("no access recovery is pending")
        if any(e.event_type == "AccessRecoveryStarted" and e.causation_id == required.event_id
               for e in history):
            raise CaptureFailed("API recovery already attempted for this denial")
        # API authorization never authorizes a browser retry or clears host admission.
        payload = {"method": "authorized_api", "authorization_reference": provider.authorization_reference,
                   "endpoint": safe_endpoint(url)}
        started = self._event(request_id, "AccessRecoveryStarted", payload, self.clock.now_utc(),
                              causation_id=required.event_id)
        self.event_store.append(started)
        try:
            result = provider.execute(url)
        except Exception:
            failed = self._event(request_id, "AccessRecoveryFailed", payload, self.clock.now_utc(),
                                 causation_id=started.event_id)
            self.event_store.append(failed)
            raise
        completed = self._event(request_id, "AccessRecoveryCompleted", payload, self.clock.now_utc(),
                                causation_id=started.event_id)
        self.event_store.append(completed)
        return result

    def recover_interrupted_attempt(self, request_id: str, attempt_id: str, authorization_reference: str,
                                    *, worker_stopped: bool = False) -> None:
        """Close an abandoned attempt after its window and confirmed worker shutdown.

        This records interruption only. It never creates an observation or changes a target.
        """
        import re
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", authorization_reference) or worker_stopped is not True:
            raise ValueError("documented authorization and stopped-worker confirmation required")
        _, window, _ = self._scheduled_request(request_id)
        now = self.clock.now_utc()
        if now <= window.end_utc:
            raise CaptureFailed("capture window is still open; recovery is deferred")
        history = [e.envelope for e in self.event_store.list_events() if e.envelope.aggregate_id == request_id]
        attempt = [e for e in history if e.payload.get("attempt_id") == attempt_id]
        if any(e.event_type == "CaptureRecoveryCompleted" for e in attempt):
            return
        if any(e.event_type in {"CaptureCompleted", "CaptureFailed", "CaptureWindowMissed", "MediaVerified"}
               for e in attempt):
            raise CaptureFailed("attempt is terminal or requires separate verified-media review")
        started = next((e for e in reversed(attempt) if e.event_type == "CaptureStarted"), None)
        if started is None:
            raise CaptureFailed("no interrupted capture start found")
        reservations = [e for e in attempt if e.event_type == "AccessAttemptReserved"]
        released = {e.payload.get("reservation_id") for e in attempt if e.event_type == "AccessAttemptReleased"}
        if any(datetime.fromisoformat(e.payload["expires_at_utc"]) >= now for e in reservations
               if e.payload.get("reservation_id") not in released):
            raise CaptureFailed("host reservation has not expired")
        payload = {"attempt_id": attempt_id, "authorization_reference": authorization_reference,
                   "reason": "interrupted_worker_confirmed_stopped"}
        recovery = self._event(request_id, "CaptureRecoveryStarted", payload, now, causation_id=started.event_id,
                               idempotency_key=f"interrupted-recovery:{started.event_id}")
        failed = self._event(request_id, "CaptureFailed", {
            "attempt_id": attempt_id, "stage": "INTERRUPTED", "error_type": "InterruptedCapture",
            "error_message": "Capture worker stopped before completion",
            "attempt_finished_at_utc": now.isoformat(),
        }, now, causation_id=recovery.event_id)
        writes = [EventWrite(recovery, (started.event_id,)), EventWrite(failed, (recovery.event_id,))]
        for forensic in (e for e in attempt if e.event_type == "ForensicSessionStarted"):
            session_id = forensic.payload.get("diagnostic_session_id")
            if not any(e.event_type in {"ForensicSessionCompleted", "ForensicSessionInterrupted"}
                       and e.payload.get("diagnostic_session_id") == session_id for e in attempt):
                interrupted = self._event(request_id, "ForensicSessionInterrupted", {
                    "attempt_id": attempt_id, "diagnostic_session_id": session_id,
                    "reason": "worker_stopped_before_session_completion",
                }, now, causation_id=failed.event_id)
                writes.append(EventWrite(interrupted, (failed.event_id, forensic.event_id)))
        for reservation in reservations:
            if reservation.payload.get("reservation_id") not in released:
                release = self._event(request_id, "AccessAttemptReleased", {
                    "attempt_id": attempt_id, "endpoint": reservation.payload["endpoint"],
                    "reservation_id": reservation.payload["reservation_id"],
                }, now, causation_id=failed.event_id)
                writes.append(EventWrite(release, (failed.event_id,)))
        completed = self._event(request_id, "CaptureRecoveryCompleted", payload, now, causation_id=failed.event_id)
        writes.append(EventWrite(completed, (failed.event_id,)))
        try:
            self.event_store.append_many(tuple(writes))
        except IdempotencyConflict:
            refreshed = [e.envelope for e in self.event_store.list_events()
                         if e.envelope.aggregate_id == request_id and e.envelope.payload.get("attempt_id") == attempt_id]
            if not any(e.event_type == "CaptureRecoveryCompleted" for e in refreshed):
                raise

    async def capture_when_due(self, request_id: str, attempt_id: str,
                               *, trigger_event_id: UUID | None = None) -> ObservationArtifact | None:
        url, window, schedule_id = self._scheduled_request(request_id)
        history = [e.envelope for e in self.event_store.list_events() if e.envelope.aggregate_id == request_id]
        completed = next((e for e in reversed(history) if e.event_type == "CaptureCompleted"), None)
        if completed:
            observation = self.event_store.get_observation(request_id, str(completed.payload["attempt_id"]))
            if observation is None:
                raise CaptureFailed("completed capture has no persisted observation")
            media_store = getattr(self.worker.capture_service, "media_store", None)
            if media_store is not None:
                media_store.verify(observation.media_path, observation.byte_size, observation.sha256)
            return observation
        if not window.contains(self.clock.now_utc()):
            return await self._capture_when_due(request_id, attempt_id, trigger_event_id=trigger_event_id)
        fence = CaptureFence(self.event_store, self.clock)
        current = active_fence.get()
        own_token = None
        if current is not None:
            if current.capture_id != request_id or current.provider_id != "browser" or not fence.owns(current):
                raise CaptureFailed("active capture fence does not match browser")
        else:
            recovery = trigger_event_id
            if recovery is None and fence.inspect(request_id)["state"] == "FAILED":
                authorization = next((e for e in reversed(history) if e.event_type == "AccessRecoveryAuthorized"), None)
                recovery = authorization.event_id if authorization else None
            try:
                own_token = fence.claim(request_id, "browser", window, cause=schedule_id, recovery_event_id=recovery)
            except FenceConflict as error:
                raise CaptureFailed(str(error)) from error
        admission = HostAdmission(self.event_store, self.clock, intervals=self.host_intervals)
        endpoint = safe_endpoint(url)
        reservation = None
        invoked = False
        try:
            while reservation is None:
                try:
                    reservation, delay = admission.reserve(request_id, attempt_id, endpoint, window.end_utc)
                except PermissionError as error:
                    raise CaptureFailed(str(error)) from error
                except TimeoutError:
                    result = await self._capture_when_due(request_id, attempt_id, trigger_event_id=trigger_event_id)
                    if own_token:
                        fence.finish(own_token, "FAILED")
                    return result
                if reservation is None:
                    await asyncio.sleep(min(delay, 1))
            invoked = True
            result = await self._capture_when_due(request_id, attempt_id, trigger_event_id=trigger_event_id)
            if own_token:
                if result is not None:
                    fence.stage(own_token, {"observation_id": str(result.observation_id),
                        "artifact_reference": result.media_path, "artifact_sha256": result.sha256,
                        "observed_at_utc": result.captured_at_utc.isoformat()})
                fence.finish(own_token, "COMPLETED" if result is not None else "FAILED")
            return result
        except BaseException as error:
            if own_token and fence.owns(own_token):
                known = (not invoked or (isinstance(error, AccessFailure) and
                         (error.status is not None or
                          isinstance(error, TransportFailure) and error.classification.category == "DNS")))
                fence.finish(own_token, "FAILED" if known else "UNCERTAIN")
            raise
        finally:
            if reservation:
                admission.release(request_id, attempt_id, endpoint, reservation)

    async def _capture_when_due(self, request_id: str, attempt_id: str,
                                *, trigger_event_id: UUID | None = None) -> ObservationArtifact | None:
        url, window, schedule_event_id = self._scheduled_request(request_id)
        all_events = self.event_store.list_events()
        endpoint = safe_endpoint(url)
        host_decision = next((e for e in reversed(all_events)
                              if e.envelope.event_type in {"AccessRecoveryRequired", "AccessRecoveryAuthorized"}
                              and e.envelope.payload.get("endpoint") == endpoint), None)
        if host_decision and host_decision.envelope.event_type == "AccessRecoveryRequired":
            raise CaptureFailed("host access recovery requires documented authorization")
        history = [event for event in all_events
                   if event.envelope.aggregate_id == request_id]
        last_denial = next((event for event in reversed(history)
                            if event.envelope.event_type in {"AccessRecoveryRequired", "AccessRecoveryAuthorized"}), None)
        if last_denial and last_denial.envelope.event_type == "AccessRecoveryRequired":
            raise CaptureFailed("access recovery requires documented authorization")
        completed = next((event for event in reversed(history)
                          if event.envelope.event_type == "CaptureCompleted"), None)
        if completed is not None:
            saved_attempt = completed.envelope.payload.get("attempt_id")
            observation = self.event_store.get_observation(request_id, str(saved_attempt))
            if observation is None:
                raise CaptureFailed("completed capture has no persisted observation")
            media_store = getattr(self.worker.capture_service, "media_store", None)
            if media_store is not None:
                media_store.verify(observation.media_path, observation.byte_size, observation.sha256)
            return observation
        dues = [event for event in history if event.envelope.event_type == "CaptureDue"]
        if dues:
            previous_attempt = dues[-1].envelope.payload.get("attempt_id")
            terminal = any(event.envelope.event_type in {"CaptureFailed", "CaptureWindowMissed"}
                           and event.envelope.payload.get("attempt_id") == previous_attempt for event in history)
            if not terminal:
                raise CaptureFailed("capture attempt is already active or requires recovery")
            if previous_attempt == attempt_id:
                raise CaptureFailed("a failed attempt cannot be reused; retry with a new attempt ID")
        due_causation_id = trigger_event_id or schedule_event_id
        due_predecessors = tuple(sorted({schedule_event_id, due_causation_id}, key=str))
        now = self.clock.now_utc()
        if now < window.start_utc:
            raise CaptureFailed("capture window has not opened")
        if now > window.end_utc:
            missed = self._event(request_id, "CaptureWindowMissed", {
                "attempt_id": attempt_id,
                "window_start_utc": window.start_utc.isoformat(),
                "window_end_utc": window.end_utc.isoformat(), "detected_at_utc": now.isoformat(),
                "reason": "worker observed request after frozen capture window",
            }, now, causation_id=due_causation_id, idempotency_key=f"capture-missed:{attempt_id}")
            self.event_store.append(missed, causal_predecessors=due_predecessors)
            return None
        due = self._event(request_id, "CaptureDue", {
            "attempt_id": attempt_id, "due_checked_at_utc": now.isoformat(),
            "window_start_utc": window.start_utc.isoformat(), "window_end_utc": window.end_utc.isoformat(),
        }, now, causation_id=due_causation_id,
            idempotency_key=f"capture-claim:{schedule_event_id}:{len(dues) + 1}")
        try:
            claim = self.event_store.append(due, causal_predecessors=due_predecessors)
            if claim.envelope.event_id != due.event_id:
                raise CaptureFailed("another worker already claimed this capture attempt")
        except IdempotencyConflict as error:
            raise CaptureFailed("another worker claimed this capture attempt") from error
        started_event: EventEnvelope | None = None

        async def record_started(started_at: datetime) -> None:
            nonlocal started_event
            candidate = self._event(request_id, "CaptureStarted", {
                "attempt_id": attempt_id, "attempt_started_at_utc": started_at.isoformat(),
                "playwright_version": package_version("playwright"),
                "viewport_width": self.worker.capture_service.viewport[0],
                "viewport_height": self.worker.capture_service.viewport[1],
                "authorization_reference": getattr(
                    getattr(self.worker.capture_service, "authorized_session", None), "authorization_reference", None),
            }, started_at, causation_id=due.event_id)
            self.event_store.append(candidate, causal_predecessors=(due.event_id,))
            started_event = candidate
        session = ForensicSession(request_id, attempt_id, request_id, url, self.clock) if self.diagnostics_enabled else None
        forensic_start = session.event("ForensicSessionStarted", {}, due.event_id) if session else None
        forensic_started = False
        if forensic_start:
            try:
                await asyncio.to_thread(self.event_store.append, forensic_start)
                forensic_started = True
            except Exception:
                warnings.warn("Forensic session could not be started", RuntimeWarning)
        token = active_session.set(session)
        interrupted = False
        try:
            try:
                observation = await self.worker.capture(request_id, attempt_id, url, window, record_started)
            except asyncio.CancelledError:
                interrupted = True
                if session:
                    session.failed = True
                    session.record_safely("capture_failure", Outcome.FAILURE, error_class="CancelledError")
                raise
            except AccessFailure as error:
                if session:
                    session.failed = True
                    session.record_safely("access_failure", Outcome.FAILURE, error_class=type(error).__name__,
                                          evidence={"status": error.status, "state": error.classification.state})
                raise
            except Exception as error:
                if session:
                    session.failed = True
                    session.record_safely("capture_failure", Outcome.FAILURE, error_class=type(error).__name__)
                raise
            finally:
                active_session.reset(token)
                if forensic_started:
                    try:
                        await asyncio.to_thread(self.event_store.append_many,
                                                session.writes(forensic_start.event_id, continuation=True, finish=True))
                    except Exception:
                        warnings.warn("Forensic evidence could not be persisted", RuntimeWarning)
                    if interrupted:
                        await asyncio.to_thread(publish_session, self.event_store, request_id, session.session_id, self.clock)
        except Exception as error:
            failed_at = self.clock.now_utc()
            if started_event is None and failed_at > window.end_utc:
                missed = self._event(request_id, "CaptureWindowMissed", {
                    "attempt_id": attempt_id, "window_start_utc": window.start_utc.isoformat(),
                    "window_end_utc": window.end_utc.isoformat(), "detected_at_utc": failed_at.isoformat(),
                    "reason": "bounded worker did not start attempt before window closed",
                }, failed_at, causation_id=due.event_id,
                    idempotency_key=f"capture-missed:{attempt_id}")
                self.event_store.append(missed, causal_predecessors=(due.event_id, due_causation_id, schedule_event_id))
                if session and forensic_started:
                    await asyncio.to_thread(publish_session, self.event_store, request_id, session.session_id, self.clock)
                return None
            failed = self._event(request_id, "CaptureFailed", {
                "attempt_id": attempt_id, "stage": "BROWSER_CAPTURE" if started_event else "BROWSER_START",
                "error_type": type(error).__name__,
                "error_message": (f"HTTP {error.status} at {error.endpoint}" if isinstance(error, AccessFailure)
                                  and error.status is not None else "Capture failed; consult structured diagnostics"),
                "attempt_started_at_utc": started_event.occurred_at_utc.isoformat() if started_event else None,
                "attempt_finished_at_utc": failed_at.isoformat(),
            }, failed_at, causation_id=started_event.event_id if started_event else due.event_id)
            self.event_store.append(failed, causal_predecessors=(started_event.event_id if started_event else due.event_id,))
            if isinstance(error, AccessFailure):
                classification = error.classification
                diagnostic = self._event(request_id, "AccessFailureClassified", {
                    "attempt_id": attempt_id, "endpoint": error.endpoint, "method": "GET",
                    "http_status": error.status, "category": classification.category,
                    "scope": error.scope, "disposition": error.disposition,
                    "access_state": classification.state, "transient": classification.transient,
                    "retry_after_seconds": error.retry_after,
                    "redirect_origins": list(error.redirects), "browser_version": error.browser_version,
                    "response_headers": error.headers, "runtime": platform.python_version(),
                    "retry_allowed": classification.transient, "authorization_reference": None,
                }, failed_at, causation_id=failed.event_id)
                self.event_store.append(diagnostic, causal_predecessors=(failed.event_id,))
                host_history = self.event_store.list_events()
                failures = 0
                for entry in reversed(host_history):
                    env = entry.envelope
                    if env.payload.get("endpoint") != error.endpoint:
                        continue
                    if env.event_type in {"AccessRecoveryAuthorized", "AccessGranted"}:
                        break
                    if env.event_type == "AccessFailureClassified":
                        failures += 1
                if not classification.transient or failures >= 3:
                    required = self._event(request_id, "AccessRecoveryRequired", {
                        "attempt_id": attempt_id, "category": classification.category, "endpoint": error.endpoint,
                        "reason": "persistent_denial" if not classification.transient else "circuit_open",
                    }, failed_at, causation_id=diagnostic.event_id)
                    self.event_store.append(required, causal_predecessors=(diagnostic.event_id,))
            if session and forensic_started:
                await asyncio.to_thread(publish_session, self.event_store, request_id, session.session_id, self.clock)
            raise

        if started_event is None:
            raise CaptureFailed("capture worker returned without recording its start")

        captured = self._event(request_id, "MediaCaptured", {
            "attempt_id": attempt_id, "captured_at_utc": observation.captured_at_utc.isoformat(),
            "final_url": observation.final_url, "image_format": observation.image_format,
            "image_width": observation.image_width, "image_height": observation.image_height,
            "media_path": observation.media_path,
        }, observation.captured_at_utc, causation_id=started_event.event_id)
        stored = self._event(request_id, "MediaStored", {
            "attempt_id": attempt_id, "media_path": observation.media_path,
            "byte_size": observation.byte_size, "write_completed_at_utc": observation.capture_finished_at_utc.isoformat(),
        }, observation.capture_finished_at_utc, causation_id=captured.event_id)
        verified = self._event(request_id, "MediaVerified", {
            "attempt_id": attempt_id, "sha256": observation.sha256,
            "verified_size": observation.byte_size, "verification_result": "PASS",
        }, observation.capture_finished_at_utc, causation_id=stored.event_id)
        completed = self._event(request_id, "CaptureCompleted", observation.to_payload(),
                                observation.capture_finished_at_utc, causation_id=verified.event_id)
        media = MediaMetadata(request_id, attempt_id, observation.media_path, observation.byte_size,
                              observation.sha256, observation.captured_at_utc)
        self.event_store.append_many((
            EventWrite(captured, (started_event.event_id,)),
            EventWrite(stored, (captured.event_id,)),
            EventWrite(verified, (stored.event_id,), media=media),
            EventWrite(completed, (verified.event_id,), observation=observation),
        ))
        granted = self._event(request_id, "AccessGranted", {
            "attempt_id": attempt_id, "endpoint": safe_endpoint(url),
            "access_state": "ACCESS_GRANTED",
        }, self.clock.now_utc(), causation_id=completed.event_id,
            idempotency_key=f"access-granted:{attempt_id}")
        self.event_store.append(granted, causal_predecessors=(completed.event_id,))
        if session and forensic_started:
            await asyncio.to_thread(publish_session, self.event_store, request_id, session.session_id, self.clock)
        return observation

    async def capture_with_retries(self, request_id: str,
                                   policy: CaptureRetryPolicy = CaptureRetryPolicy(),
                                   *, first_attempt_id: str | None = None) -> ObservationArtifact | None:
        attempt_id = first_attempt_id or str(uuid4())
        trigger_event_id: UUID | None = None
        started = time.monotonic()
        access_policy = RetryPolicy(max_attempts=policy.max_attempts,
                                    base_seconds=max(0.01, policy.delay_seconds),
                                    max_seconds=max(30, policy.delay_seconds),
                                    max_duration_seconds=120)
        for attempt_number in range(1, policy.max_attempts + 1):
            try:
                return await self.capture_when_due(request_id, attempt_id, trigger_event_id=trigger_event_id)
            except (CaptureFailed, AccessFailure) as error:
                if not isinstance(error, AccessFailure):
                    raise  # Unclassified failures have no authorization to retry.
                if isinstance(error, AccessFailure) and not error.classification.transient:
                    raise
                if isinstance(error, AccessFailure) and any(
                    e.envelope.event_type == "AccessRecoveryRequired"
                    and e.envelope.aggregate_id == request_id
                    and e.envelope.payload.get("endpoint") == error.endpoint
                    for e in self.event_store.list_events()[-1:]
                ):
                    raise
                delay = policy.delay_seconds
                if isinstance(error, AccessFailure):
                    delay = access_policy.delay(error.classification, attempt_number,
                                                time.monotonic() - started,
                                                int(error.retry_after) if error.retry_after else None)
                    if delay is None:
                        raise
                if attempt_number == policy.max_attempts:
                    raise
                failed = next((
                    event for event in reversed(self.event_store.list_events())
                    if event.envelope.aggregate_id == request_id
                    and event.envelope.event_type == "CaptureFailed"
                    and event.envelope.payload.get("attempt_id") == attempt_id
                ), None)
                if failed is None:
                    raise
                next_attempt_id = str(uuid4())
                retry_at = self.clock.now_utc() + timedelta(seconds=delay)
                if retry_at > self._scheduled_request(request_id)[1].end_utc:
                    raise
                retry = self._event(request_id, "CaptureRetryScheduled", {
                    "attempt_id": next_attempt_id, "previous_attempt_id": attempt_id,
                    "attempt_number": attempt_number + 1, "policy_max_attempts": policy.max_attempts,
                    "retry_at_utc": retry_at.isoformat(), "delay_seconds": delay,
                }, self.clock.now_utc(), causation_id=failed.envelope.event_id)
                self.event_store.append(retry, causal_predecessors=(failed.envelope.event_id,))
                if delay:
                    await asyncio.sleep(delay)
                attempt_id = next_attempt_id
                trigger_event_id = retry.event_id
                continue
        raise AssertionError("retry loop ended unexpectedly")
