"""Playwright factual capture orchestration."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta
from importlib.metadata import version as package_version
import struct
from typing import Awaitable, Callable
from uuid import UUID, uuid4

from tmo.domain.observation import ObservationArtifact
from tmo.domain.events import EventEnvelope, EventWrite, MediaMetadata
from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow, require_aware_utc
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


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
                 visible_page_observer: Callable[[str, str, datetime], None] | None = None) -> None:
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
                browser = await playwright.chromium.launch(
                    headless=True, proxy={"server": proxy.address},
                    args=["--disable-quic", "--disable-webrtc", "--force-webrtc-ip-handling-policy=disable_non_proxied_udp"],
                )
                result = None
                try:
                    context = await browser.new_context(viewport={"width": self.viewport[0], "height": self.viewport[1]})
                    try:
                        await context.route("**/*", self._request_guard().handle)
                        page = await context.new_page()
                        response = await page.goto(url, wait_until="domcontentloaded", timeout=self.timeout_ms)
                        if response is None:
                            raise CaptureFailed("navigation did not return an HTTP response")
                        if not response.ok:
                            raise CaptureFailed(f"navigation returned HTTP {response.status} at {response.url}")
                        await page.wait_for_load_state("load", timeout=self.timeout_ms)
                        if self.visible_page_observer is not None:
                            try:
                                visible_text = await page.locator("body").inner_text(timeout=min(self.timeout_ms, 3_000))
                            except Exception:
                                visible_text = ""
                            self.visible_page_observer(page.url, visible_text[:32_768], self.clock.now_utc())
                        screenshot = await page.screenshot(type="png", full_page=False, timeout=self.timeout_ms)
                        if len(screenshot) > self.max_screenshot_bytes:
                            raise CaptureFailed("screenshot exceeds the configured byte limit")
                        image_width, image_height = self._png_dimensions(screenshot)
                        captured = self.clock.now_utc()
                        path, size, digest = self.media_store.store(request_id, attempt_id, screenshot)
                        result = (page.url, captured, browser.version, image_width, image_height, path, size, digest)
                    finally:
                        await context.close()
                finally:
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
            if isinstance(error, CaptureFailed):
                raise
            raise CaptureFailed(f"capture attempt {attempt_id} failed: {error}") from error
        finally:
            self._pending -= 1


class FactualCaptureWorkflow:
    """Window-gated capture with append-only attempt and artifact events."""

    def __init__(self, worker: CaptureWorker, event_store: SQLiteEventStore,
                 clock: PhysicalClock | None = None) -> None:
        self.worker = worker
        self.event_store = event_store
        self.clock = clock or SystemPhysicalClock()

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

    async def capture_when_due(self, request_id: str, attempt_id: str,
                               *, trigger_event_id: UUID | None = None) -> ObservationArtifact | None:
        url, window, schedule_event_id = self._scheduled_request(request_id)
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
        }, now, causation_id=due_causation_id, idempotency_key=f"capture-due:{attempt_id}")
        self.event_store.append(due, causal_predecessors=due_predecessors)
        started_event: EventEnvelope | None = None

        async def record_started(started_at: datetime) -> None:
            nonlocal started_event
            candidate = self._event(request_id, "CaptureStarted", {
                "attempt_id": attempt_id, "attempt_started_at_utc": started_at.isoformat(),
                "playwright_version": package_version("playwright"),
                "viewport_width": self.worker.capture_service.viewport[0],
                "viewport_height": self.worker.capture_service.viewport[1],
            }, started_at, causation_id=due.event_id)
            self.event_store.append(candidate, causal_predecessors=(due.event_id,))
            started_event = candidate
        try:
            observation = await self.worker.capture(request_id, attempt_id, url, window, record_started)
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
                return None
            failed = self._event(request_id, "CaptureFailed", {
                "attempt_id": attempt_id, "stage": "BROWSER_CAPTURE" if started_event else "BROWSER_START",
                "error_type": type(error).__name__, "error_message": str(error),
                "attempt_started_at_utc": started_event.occurred_at_utc.isoformat() if started_event else None,
                "attempt_finished_at_utc": failed_at.isoformat(),
            }, failed_at, causation_id=started_event.event_id if started_event else due.event_id)
            self.event_store.append(failed, causal_predecessors=(started_event.event_id if started_event else due.event_id,))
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
        return observation

    async def capture_with_retries(self, request_id: str,
                                   policy: CaptureRetryPolicy = CaptureRetryPolicy(),
                                   *, first_attempt_id: str | None = None) -> ObservationArtifact | None:
        attempt_id = first_attempt_id or str(uuid4())
        trigger_event_id: UUID | None = None
        for attempt_number in range(1, policy.max_attempts + 1):
            try:
                return await self.capture_when_due(request_id, attempt_id, trigger_event_id=trigger_event_id)
            except CaptureFailed:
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
                retry_at = self.clock.now_utc() + timedelta(seconds=policy.delay_seconds)
                if retry_at > self._scheduled_request(request_id)[1].end_utc:
                    raise
                retry = self._event(request_id, "CaptureRetryScheduled", {
                    "attempt_id": next_attempt_id, "previous_attempt_id": attempt_id,
                    "attempt_number": attempt_number + 1, "policy_max_attempts": policy.max_attempts,
                    "retry_at_utc": retry_at.isoformat(), "delay_seconds": policy.delay_seconds,
                }, self.clock.now_utc(), causation_id=failed.envelope.event_id)
                self.event_store.append(retry, causal_predecessors=(failed.envelope.event_id,))
                if policy.delay_seconds:
                    await asyncio.sleep(policy.delay_seconds)
                attempt_id = next_attempt_id
                trigger_event_id = retry.event_id
                continue
        raise AssertionError("retry loop ended unexpectedly")
