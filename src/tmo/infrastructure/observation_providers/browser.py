"""Browser adapter using the existing durable factual capture workflow."""
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow, PlaywrightCapture
from tmo.domain.provider_contracts import ObservationType as Kind, ProviderCapabilities
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, PinnedEgressProxy
from .base import fenced_observation, AuthorizedProvider


class ScopedBrowserGuard(BrowserRequestGuard):
    def __init__(self, authorize):
        self.authorize = authorize

    async def handle(self, route):
        try:
            self.validate_url(route.request.url)
            check = self.authorize(route.request.url, Kind.BROWSER_SCREENSHOT)
            if check.state.value != "AUTHORIZATION_VERIFIED" or not check.evidence_reference:
                raise PermissionError("resource lacks permission")
        except (PermissionError, ValueError):
            await route.abort("blockedbyclient")
            return
        await route.continue_()


class AuthorizedBrowserProxy(PinnedEgressProxy):
    """Enforce origin-wide authorization even on redirects invisible to route callbacks."""
    def __init__(self, authorize):
        super().__init__()
        self.authorize = authorize

    async def _resolve_public(self, host, port):
        scheme = "https" if port == 443 else "http"
        authority = f"[{host}]" if ":" in host else host
        check = self.authorize(f"{scheme}://{authority}/", Kind.BROWSER_SCREENSHOT)
        if check.state.value != "AUTHORIZATION_VERIFIED" or not check.evidence_reference:
            raise PermissionError("browser origin lacks documented permission")
        return await super()._resolve_public(host, port)


class ScopedPlaywrightCapture(PlaywrightCapture):
    def __init__(self, media_store, authorize, **kwargs):
        super().__init__(media_store, block_service_workers=True, **kwargs)
        self.authorize = authorize
        self.guard = ScopedBrowserGuard(authorize)

    def _request_guard(self):
        return self.guard

    def _proxy(self):
        return AuthorizedBrowserProxy(self.authorize)


class BrowserObservationProvider(AuthorizedProvider):
    provider_id = "browser"
    capabilities = ProviderCapabilities(frozenset({Kind.BROWSER_SCREENSHOT}),
        ("Requires a rendered page and a scoped browser session",), False,
        ("Permission for navigation, resources and screenshot retention",), ("browser_version", "viewport", "sha256"))

    def __init__(self, store, media_store, authorize, artifacts, *, clock=None):
        super().__init__(authorize, artifacts, clock=clock)
        self.navigation = {}
        def navigation_observer(request_id, attempt_id, metadata):
            self.navigation.setdefault((request_id, attempt_id), {}).update(metadata)
        capture = ScopedPlaywrightCapture(media_store, authorize, clock=self.clock, navigation_observer=navigation_observer)
        self.workflow = FactualCaptureWorkflow(CaptureWorker(capture), store, self.clock)
        self.store = store

    @fenced_observation
    async def observe(self, request):
        self.require_type(request)
        reference = self.require_authorized(request.requested_url, Kind.BROWSER_SCREENSHOT)
        parts = urlsplit(request.requested_url)
        self.require_authorized(f"{parts.scheme}://{parts.netloc}/", Kind.BROWSER_SCREENSHOT)
        self.require_window(request)
        projection = self.store.get_projection_for_request(request.capture_id)
        if projection is None or projection.original_url != request.requested_url or projection.target_utc != request.target_utc:
            raise ValueError("browser request does not match the persisted projection")
        attempt_id = str(uuid4())
        try:
            result = await self.workflow.capture_when_due(request.capture_id, attempt_id)
        finally:
            navigation = self.navigation.pop((request.capture_id, attempt_id), {})
        if result is None or result.attempt_id != attempt_id:
            raise ValueError("no new browser observation was performed")
        content = Path(result.media_path).read_bytes()
        import hashlib
        if hashlib.sha256(content).hexdigest() != result.sha256:
            raise IOError("browser screenshot failed integrity verification")
        final = urlsplit(result.final_url)
        sanitized_final = urlunsplit((final.scheme, final.netloc.rsplit("@", 1)[-1], final.path, "", ""))
        return self.record(request, Kind.BROWSER_SCREENSHOT, result.captured_at_utc, reference, content,
            {"requested_url": result.original_url, "final_url": sanitized_final, **navigation,
             "browser_version": result.browser_version, "viewport": [result.viewport_width, result.viewport_height],
             "image_dimensions": [result.image_width, result.image_height], "format": result.image_format,
             "attempt_id": attempt_id, "browser_observation_id": str(result.observation_id)})
