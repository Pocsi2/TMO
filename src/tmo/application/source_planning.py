"""Deterministic, local source planning. Planning never executes an observation."""
from dataclasses import dataclass
from dataclasses import asdict, replace
from datetime import datetime
import json
import os
from pathlib import Path
import tempfile

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType
from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability, source_origin
from tmo.domain.temporal import require_aware_utc


class SourceCapabilityRegistry:
    def __init__(self, capabilities=(), authorizations=(), *, clock=None):
        self.clock = clock or SystemPhysicalClock()
        self._capabilities = {}
        self._authorizations = {}
        self._sources = {}
        for capability in capabilities:
            self.register_capability(capability)
        for authorization in authorizations:
            self.set_authorization(authorization)

    def register_capability(self, capability: SourceCapability):
        key = (capability.source_id, capability.adapter_id, capability.observation_type)
        if key in self._capabilities:
            raise ValueError("duplicate source capability")
        origins = (capability.origin, *capability.endpoint_origins)
        if any(self._sources.get(origin, capability.source_id) != capability.source_id for origin in origins):
            raise ValueError("one origin cannot identify multiple sources")
        primary = next((c.origin for c in self._capabilities.values() if c.source_id == capability.source_id), None)
        if primary is not None and primary != capability.origin:
            raise ValueError("source identity must have one primary origin")
        for origin in origins:
            self._sources[origin] = capability.source_id
        self._capabilities[key] = capability

    def set_authorization(self, authorization: SourceAuthorization):
        key = (authorization.source_id, authorization.adapter_id, authorization.observation_type,
               authorization.scope_url, authorization.origin_wide)
        self._authorizations[key] = authorization

    def save(self, path, *, replace_existing=False):
        """Persist non-secret policy declarations to an operator-controlled file."""
        def encode(value):
            if isinstance(value, datetime):
                return value.isoformat()
            raise TypeError("unsupported policy value")
        document = {"schema_version": 1,
                    "capabilities": [asdict(c) for c in self._capabilities.values()],
                    "authorizations": [asdict(a) for a in self._authorizations.values()]}
        content = json.dumps(document, default=encode, sort_keys=True, allow_nan=False).encode("utf-8")
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            if replace_existing:
                os.replace(temp, path)
            else:
                os.link(temp, path)
        finally:
            if os.path.exists(temp):
                os.unlink(temp)

    @classmethod
    def load(cls, path, *, clock=None):
        path = Path(path)
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("source policy exceeds supported size")
        document = json.loads(path.read_text(encoding="utf-8"))
        if document.get("schema_version") != 1:
            raise ValueError("unsupported source policy schema")
        caps = []
        for item in document["capabilities"]:
            item["observation_type"] = ObservationType(item["observation_type"])
            item["technical"] = TechnicalCapability(item["technical"])
            caps.append(SourceCapability(**item))
        grants = []
        for item in document["authorizations"]:
            item["observation_type"] = ObservationType(item["observation_type"])
            item["state"] = AuthorizationState(item["state"])
            for key in ("review_at_utc", "expires_at_utc"):
                if item.get(key) is not None:
                    item[key] = datetime.fromisoformat(item[key])
            grants.append(SourceAuthorization(**item))
        registry = cls(caps, grants, clock=clock)
        if len(registry._authorizations) != len(grants):
            raise ValueError("duplicate authorization declarations")
        return registry

    def capabilities_for(self, url):
        origin = source_origin(url)
        return tuple(sorted((c for c in self._capabilities.values() if c.origin == origin),
                            key=lambda c: (c.priority, c.adapter_id, c.observation_type.value)))

    def minimum_interval_for(self, source_id):
        return max((c.min_interval_seconds for c in self._capabilities.values() if c.source_id == source_id),
                   default=0)

    def check(self, adapter_id, url, kind):
        try:
            origin = source_origin(url)
        except ValueError:
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        source = self._sources.get(origin)
        capability = self._capabilities.get((source, adapter_id, kind))
        if capability is None or origin not in (capability.origin, *capability.endpoint_origins):
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        matches = [a for a in self._authorizations.values()
                   if (a.source_id, a.adapter_id, a.observation_type) == (source, adapter_id, kind)
                   and source_origin(a.scope_url) == origin
                   and (a.origin_wide or a.scope_url == url)]
        if any(a.state == AuthorizationState.REVOKED for a in matches):
            return AuthorizationCheck(AuthorizationState.REVOKED)
        # A specific denial overrides a broad permission. Ambiguous overlapping grants fail closed.
        specific = [a for a in matches if not a.origin_wide]
        matches = specific or matches
        if len(matches) != 1:
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        grant = matches[0]
        if kind == ObservationType.BROWSER_SCREENSHOT and not grant.origin_wide:
            return AuthorizationCheck(AuthorizationState.REQUIRED)
        return grant.check(url, self.clock.now_utc())

    def retention_for(self, adapter_id, url, kind):
        if self.check(adapter_id, url, kind).state != AuthorizationState.VERIFIED:
            return 0
        origin = source_origin(url)
        matches = [a for a in self._authorizations.values()
                   if (a.source_id, a.adapter_id, a.observation_type) == (self._sources.get(origin), adapter_id, kind)
                   and source_origin(a.scope_url) == origin and (a.origin_wide or a.scope_url == url)]
        specific = [a for a in matches if not a.origin_wide]
        return (specific or matches)[0].retention_seconds

    def authorizer(self, adapter_id):
        return lambda url, kind: self.check(adapter_id, url, kind)


class SourceAdapterRegistry:
    def __init__(self, providers=()):
        self._providers = {}
        for provider in providers:
            self.register(provider)

    def register(self, provider):
        if not provider.provider_id or not provider.provider_version or provider.provider_id in self._providers:
            raise ValueError("missing or duplicate adapter identity")
        self._providers[provider.provider_id] = provider

    def get(self, adapter_id):
        return self._providers.get(adapter_id)

    def identities(self):
        return tuple(sorted(self._providers))


@dataclass(frozen=True)
class PlanningResources:
    browser_workers: int = 1
    manual_operator_available: bool = False
    allowed_adapters: frozenset[str] | None = None

    def __post_init__(self):
        if self.browser_workers < 0:
            raise ValueError("browser worker count cannot be negative")


@dataclass(frozen=True)
class ProviderFailure:
    provider_id: str
    category: str
    execution_uncertain: bool = True
    http_status: int | None = None


@dataclass(frozen=True)
class SourcePlan:
    capture_id: str
    selected_provider: str | None
    rejected_providers: tuple[tuple[str, str], ...]
    authorization_reference: str | None
    decision_timestamp_utc: datetime
    selection_policy_version: str
    source_id: str | None
    min_interval_seconds: float | None
    retention_seconds: int | None
    status: str
    authorization_references: tuple[str, ...] = ()


class SourcePlanner:
    POLICY_VERSION = "source-selection-v1"

    def __init__(self, sources, adapters, *, clock=None):
        self.sources, self.adapters = sources, adapters
        self.clock = clock or SystemPhysicalClock()

    def evaluate_failure(self, request, resources, failed_provider, failure):
        """Assess alternatives without granting permission to execute after a failure."""
        scope = getattr(failure, "scope", "REQUESTED_RESOURCE")
        candidates = []
        for adapter_id in self.adapters.identities():
            if adapter_id == failed_provider:
                continue
            if scope == "SUBRESOURCE":
                candidates.append({"provider_id": adapter_id, "status": "NOT_APPLICABLE",
                                   "reason": "SUBRESOURCE_FAILURE", "authorization_references": []})
                continue
            isolated = replace(resources, allowed_adapters=frozenset({adapter_id})
                if resources.allowed_adapters is None or adapter_id in resources.allowed_adapters else frozenset())
            plan = self.plan(request, isolated)
            reason = dict(plan.rejected_providers).get(adapter_id, "NO_SOURCE_CAPABILITY")
            candidates.append({"provider_id": adapter_id,
                "status": "REVIEW_REQUIRED" if plan.selected_provider == adapter_id else "INELIGIBLE",
                "reason": "SCOPED_AUTHORIZATION_VERIFIED" if plan.selected_provider == adapter_id else reason,
                "authorization_references": list(plan.authorization_references)
                    if plan.selected_provider == adapter_id else []})
        return {"policy_version": "access-failure-strategy-v1", "failed_provider": failed_provider,
                "scope": scope, "disposition": getattr(failure, "disposition", "TRANSPORT_FAILURE"),
                "category": failure.classification.category, "http_status": failure.status,
                "endpoint": failure.endpoint, "redirect_origins": list(failure.redirects),
                "headers": failure.headers, "retry_after_seconds": failure.retry_after,
                "automatic_switch": False,
                "decision": "PRIMARY_UNAFFECTED" if scope == "SUBRESOURCE" else "RECOVERY_REVIEW_REQUIRED",
                "alternatives": candidates}

    def plan(self, request, resources=PlanningResources(), failures=()):
        now = require_aware_utc(self.clock.now_utc(), "decision_timestamp")
        rejected, candidates = {}, []
        try:
            capabilities = self.sources.capabilities_for(request.requested_url)
        except ValueError:
            capabilities = ()
        # No automatic provider change after denial or uncertain physical execution.
        halted = any(f.http_status in {401, 403} or f.category in {
            "FORBIDDEN_UNKNOWN_CAUSE", "AUTHENTICATION", "ACCESS_DENIED", "HTTP_403", "HTTP_401"}
            or f.execution_uncertain for f in failures)
        failed = {f.provider_id for f in failures}
        configured = set()
        for cap in capabilities:
            configured.add(cap.adapter_id)
            provider = self.adapters.get(cap.adapter_id)
            reason = None
            if halted:
                reason = "RECOVERY_REVIEW_REQUIRED"
            elif cap.observation_type != request.required_type:
                reason = "EVIDENCE_TYPE_MISMATCH"
            elif cap.technical == TechnicalCapability.UNSUPPORTED_FUTURE:
                reason = "TECHNICALLY_UNSUPPORTED"
            elif cap.technical == TechnicalCapability.PHYSICAL_ONLY and not resources.manual_operator_available:
                reason = "PHYSICAL_OPERATOR_UNAVAILABLE"
            elif cap.retention_seconds <= 0:
                reason = "RETENTION_NOT_PERMITTED"
            elif resources.allowed_adapters is not None and cap.adapter_id not in resources.allowed_adapters:
                reason = "RESOURCE_POLICY"
            elif cap.observation_type == ObservationType.BROWSER_SCREENSHOT and resources.browser_workers == 0:
                reason = "BROWSER_RESOURCE_UNAVAILABLE"
            elif cap.observation_type == ObservationType.MANUAL_SCREENSHOT and not resources.manual_operator_available:
                reason = "PHYSICAL_OPERATOR_UNAVAILABLE"
            elif cap.adapter_id in failed:
                reason = "PREVIOUS_FAILURE"
            elif provider is None or provider.provider_version != cap.adapter_version:
                reason = "ADAPTER_UNAVAILABLE_OR_VERSION_MISMATCH"
            elif not provider.capabilities.supports(request.required_type):
                reason = "ADAPTER_TYPE_MISMATCH"
            else:
                authorization = self.sources.check(cap.adapter_id, request.requested_url, request.required_type)
                if authorization.state != AuthorizationState.VERIFIED:
                    reason = authorization.state.value
                else:
                    endpoints = ()
                    try:
                        endpoints = tuple(provider.authorization_endpoints(request))
                        checks = tuple(self.sources.check(cap.adapter_id, url, request.required_type) for url in endpoints)
                    except (AttributeError, ValueError):
                        checks = ()
                    if (request.requested_url not in endpoints or not checks
                            or any(c.state != AuthorizationState.VERIFIED for c in checks)):
                        reason = "ENDPOINT_AUTHORIZATION_REQUIRED"
                    try:
                        healthy = provider.health_check() if reason is None else False
                    except Exception:
                        healthy = False
                    if reason is not None:
                        pass
                    elif not healthy:
                        reason = "PROVIDER_UNHEALTHY"
                    else:
                        candidates.append((cap, authorization.evidence_reference, checks, endpoints))
            if reason:
                rejected.setdefault(cap.adapter_id, reason)
        candidates.sort(key=lambda pair: (pair[0].priority, pair[0].adapter_id))
        chosen = candidates[0] if candidates else None
        for cap, *_ in candidates[1:]:
            rejected[cap.adapter_id] = "LOWER_PRIORITY"
        for adapter_id in self.adapters.identities():
            if adapter_id not in configured:
                rejected[adapter_id] = "NO_SOURCE_CAPABILITY"
        cap, reference, checks, endpoints = chosen if chosen else (None, None, (), ())
        if cap:
            rejected.pop(cap.adapter_id, None)
        retention = min([cap.retention_seconds] + [self.sources.retention_for(cap.adapter_id, url, request.required_type)
                        for url in endpoints]) if cap else None
        return SourcePlan(request.capture_id, cap.adapter_id if cap else None, tuple(sorted(rejected.items())),
                          reference, now, self.POLICY_VERSION, cap.source_id if cap else None,
                          self.sources.minimum_interval_for(cap.source_id) if cap else None, retention,
                          "SELECTED" if cap else "OBSERVATION_UNAVAILABLE",
                          tuple(dict.fromkeys(c.evidence_reference for c in checks)))
