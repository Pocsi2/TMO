"""Shared authorization boundary for observation adapters."""
from datetime import timedelta
from functools import wraps
from urllib.parse import urlsplit
from uuid import uuid4

from tmo.domain.provider_contracts import AuthorizationState, ProviderEvidence
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.capture_fence import CaptureFence, active_fence
from tmo.infrastructure.access_resilience import AccessFailure


def validate_endpoint(url):
    parts = urlsplit(url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.fragment or parts.query):
        raise ValueError("endpoint must be an HTTP URL without credentials, query or fragment")
    _ = parts.port
    return url


def fenced_observation(method):
    """All adapter entry points share the same durable physical-capture claim."""
    @wraps(method)
    async def wrapped(self, request, *args, **kwargs):
        recovery_event_id = kwargs.pop("recovery_event_id", None)
        self.require_type(request)
        self.require_window(request)
        store = self.store if hasattr(self, "store") else self.client.store
        fence = CaptureFence(store, self.clock)
        current = active_fence.get()
        if current is not None:
            if current.capture_id != request.capture_id or current.provider_id != self.provider_id or not fence.owns(current):
                raise ValueError("active capture fence does not match provider")
            return await method(self, request, *args, **kwargs)
        window = CaptureWindow(request.target_utc - timedelta(seconds=10), request.target_utc + timedelta(seconds=30))
        token = fence.claim(request.capture_id, self.provider_id, window, recovery_event_id=recovery_event_id)
        try:
            with fence.activate(token):
                result = await method(self, request, *args, **kwargs)
            manifest = self.stage_artifact(result, str(uuid4()))
            fence.stage(token, {"media_manifest": manifest, "observation_type": result.observation_type.value,
                "artifact_reference": result.artifact_reference, "artifact_sha256": result.artifact_sha256,
                "provenance_reference": result.provenance_reference, "observed_at_utc": result.observed_at_utc.isoformat()})
        except BaseException as error:
            fence.finish(token, "FAILED" if isinstance(error, AccessFailure) and error.status is not None else "UNCERTAIN")
            raise
        fence.finish(token, "COMPLETED")
        return result
    return wrapped


class AuthorizedProvider:
    provider_version = "1"

    def __init__(self, authorize, artifacts, *, clock=None):
        # authorize(url, observation_type) must check current source-specific permission.
        self.authorize = authorize
        self.artifacts = artifacts
        self.clock = clock or SystemPhysicalClock()

    def capability_check(self, request):
        return self.capabilities.supports(request.required_type)

    def authorization_endpoints(self, request):
        return (request.requested_url,)

    def authorization_check(self, request):
        return self.authorize(validate_endpoint(request.requested_url), request.required_type)

    def require_authorized(self, url, kind):
        check = self.authorize(validate_endpoint(url), kind)
        if check.state != AuthorizationState.VERIFIED or not check.evidence_reference:
            raise PermissionError("documented authorization required for this endpoint and evidence type")
        return check.evidence_reference

    def require_window(self, request):
        now = self.clock.now_utc()
        if not request.target_utc - timedelta(seconds=10) <= now <= request.target_utc + timedelta(seconds=30):
            raise TimeoutError("physical observation window is closed or has not opened")

    def inspect(self, request):
        return {"capable": self.capability_check(request), "authorization": self.authorization_check(request).state.value}

    def health_check(self):
        return True  # Local adapter readiness only; no external request.

    def stage_artifact(self, evidence, observation_id):
        content = self.retrieve_artifact(evidence.artifact_reference)
        return self.artifacts.stage_evidence(evidence.capture_id, observation_id, evidence.observation_type,
                                             content, evidence.provenance_reference)

    def retrieve_artifact(self, reference):
        return self.artifacts.get(reference)

    def get_provenance(self, evidence):
        if evidence.provider_id != self.provider_id or not evidence.provenance_reference:
            raise ValueError("provider provenance is unavailable")
        return self.artifacts.get_manifest(evidence.provenance_reference)

    def record(self, request, kind, observed, authorization, content, manifest, *, exclusive=False):
        digest = self.artifacts.put(content, exclusive=exclusive)
        manifest = {**manifest, "capture_id": request.capture_id, "provider_id": self.provider_id,
                    "provider_version": self.provider_version, "observation_type": kind.value,
                    "observed_at_utc": observed.isoformat(), "authorization_reference": authorization,
                    "artifact_sha256": digest}
        reference = self.artifacts.put_manifest(manifest)
        return ProviderEvidence(request.capture_id, self.provider_id, self.provider_version, kind, observed,
                                authorization, digest, digest, reference)

    def require_type(self, request):
        if not self.capability_check(request):
            raise ValueError("provider cannot supply the requested evidence type")
