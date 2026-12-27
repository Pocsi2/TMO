"""Shared authorization boundary for observation adapters."""
from datetime import timedelta
from urllib.parse import urlsplit

from tmo.domain.provider_contracts import AuthorizationState, ProviderEvidence
from tmo.domain.clocks import SystemPhysicalClock


def validate_endpoint(url):
    parts = urlsplit(url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.fragment or parts.query):
        raise ValueError("endpoint must be an HTTP URL without credentials, query or fragment")
    _ = parts.port
    return url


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
