"""Source-specific technical capability and authorization declarations."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from urllib.parse import urlsplit

from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType
from tmo.domain.temporal import require_aware_utc


def source_origin(url: str) -> str:
    parts = urlsplit(url)
    if (parts.scheme not in {"http", "https"} or not parts.hostname or parts.username is not None
            or parts.password is not None or parts.query or parts.fragment):
        raise ValueError("source URL must be an HTTP URL without credentials, query or fragment")
    host = parts.hostname.lower().rstrip(".")
    if not host:
        raise ValueError("source host is required")
    host = f"[{host}]" if ":" in host else host
    port = parts.port
    suffix = f":{port}" if port and port != (443 if parts.scheme == "https" else 80) else ""
    return f"{parts.scheme}://{host}{suffix}"


class TechnicalCapability(StrEnum):
    SOURCE_ADDRESSABLE = "SOURCE_ADDRESSABLE"
    PHYSICAL_ONLY = "PHYSICAL_ONLY"
    UNSUPPORTED_FUTURE = "UNSUPPORTED_FUTURE"


@dataclass(frozen=True, slots=True)
class SourceCapability:
    source_id: str
    origin: str
    adapter_id: str
    adapter_version: str
    observation_type: ObservationType
    technical: TechnicalCapability
    priority: int
    min_interval_seconds: float
    retention_seconds: int
    restrictions: tuple[str, ...] = ()
    endpoint_origins: tuple[str, ...] = ()

    def __post_init__(self):
        if not all((self.source_id, self.adapter_id, self.adapter_version)):
            raise ValueError("source and adapter identities are required")
        if not isinstance(self.observation_type, ObservationType) or self.observation_type == ObservationType.UNAVAILABLE:
            raise ValueError("a concrete observation type is required")
        if not isinstance(self.technical, TechnicalCapability) or self.priority < 0:
            raise ValueError("invalid technical capability or priority")
        if not 0 <= self.min_interval_seconds < float("inf") or self.retention_seconds < 0:
            raise ValueError("invalid rate or retention constraint")
        origin = source_origin(self.origin)
        if urlsplit(self.origin).path not in {"", "/"}:
            raise ValueError("source origin cannot include a path")
        object.__setattr__(self, "origin", origin)
        object.__setattr__(self, "restrictions", tuple(self.restrictions))
        aliases = []
        for endpoint in self.endpoint_origins:
            alias = source_origin(endpoint)
            if urlsplit(endpoint).path not in {"", "/"}:
                raise ValueError("endpoint origins cannot include paths")
            aliases.append(alias)
        object.__setattr__(self, "endpoint_origins", tuple(sorted(set(aliases))))


@dataclass(frozen=True, slots=True)
class SourceAuthorization:
    source_id: str
    adapter_id: str
    observation_type: ObservationType
    scope_url: str
    origin_wide: bool
    state: AuthorizationState
    evidence_reference: str | None
    retention_seconds: int = 0
    review_at_utc: datetime | None = None
    expires_at_utc: datetime | None = None

    def __post_init__(self):
        if not self.source_id or not self.adapter_id or not isinstance(self.observation_type, ObservationType):
            raise ValueError("authorization identity is required")
        source_origin(self.scope_url)
        if self.observation_type == ObservationType.BROWSER_SCREENSHOT and not self.origin_wide:
            raise ValueError("browser authorization must cover the entire origin")
        if self.origin_wide and urlsplit(self.scope_url).path not in {"", "/"}:
            raise ValueError("origin-wide scope must name the origin")
        AuthorizationCheck(self.state, self.evidence_reference)
        if self.retention_seconds < 0:
            raise ValueError("authorization retention cannot be negative")
        for name in ("review_at_utc", "expires_at_utc"):
            value = getattr(self, name)
            if value is not None:
                object.__setattr__(self, name, require_aware_utc(value, name))

    def check(self, url, now):
        if (source_origin(url) != source_origin(self.scope_url)
                or (not self.origin_wide and url != self.scope_url)):
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        now = require_aware_utc(now, "authorization_check_time")
        if any(deadline is not None and now >= deadline for deadline in (self.review_at_utc, self.expires_at_utc)):
            return AuthorizationCheck(AuthorizationState.REQUIRED)
        if self.state == AuthorizationState.VERIFIED and self.retention_seconds <= 0:
            return AuthorizationCheck(AuthorizationState.REQUIRED)
        return AuthorizationCheck(self.state, self.evidence_reference)
