"""Observation provider contracts. Declarations confer no source authorization."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import re
from typing import Protocol

from tmo.domain.temporal import require_aware_utc


class ObservationType(StrEnum):
    HTTP_DOCUMENT = "HTTP_DOCUMENT"
    BROWSER_SCREENSHOT = "BROWSER_SCREENSHOT"
    STRUCTURED_API_OBSERVATION = "STRUCTURED_API_OBSERVATION"
    MANUAL_SCREENSHOT = "MANUAL_SCREENSHOT"
    SEARCH_DISCOVERY = "SEARCH_DISCOVERY"
    UNAVAILABLE = "UNAVAILABLE"


class AuthorizationState(StrEnum):
    VERIFIED = "AUTHORIZATION_VERIFIED"
    REQUIRED = "AUTHORIZATION_REQUIRED"
    UNKNOWN = "AUTHORIZATION_UNKNOWN"
    REVOKED = "AUTHORIZATION_REVOKED"


@dataclass(frozen=True, slots=True)
class ProviderCapabilities:
    observation_types: frozenset[ObservationType]
    limitations: tuple[str, ...]
    requires_authentication: bool
    authorization_requirements: tuple[str, ...]
    provenance_fields: tuple[str, ...]

    def __post_init__(self):
        object.__setattr__(self, "observation_types", frozenset(self.observation_types))
        for name in ("limitations", "authorization_requirements", "provenance_fields"):
            values = tuple(getattr(self, name))
            if not values or any(not isinstance(value, str) or not value.strip() for value in values):
                raise ValueError(f"{name} must contain nonempty declarations")
            object.__setattr__(self, name, values)
        if not self.observation_types or ObservationType.UNAVAILABLE in self.observation_types:
            raise ValueError("providers must declare concrete observation types")
        if any(not isinstance(item, ObservationType) for item in self.observation_types):
            raise ValueError("unsupported observation type")

    @property
    def can_produce_screenshot(self) -> bool:
        return bool(self.observation_types & {ObservationType.BROWSER_SCREENSHOT, ObservationType.MANUAL_SCREENSHOT})

    @property
    def can_retrieve_structured_data(self) -> bool:
        return ObservationType.STRUCTURED_API_OBSERVATION in self.observation_types

    def supports(self, required: ObservationType) -> bool:
        """Evidence types match exactly. Discovery and structured data cannot replace screenshots."""
        from tmo.domain.evidence_types import satisfies
        return any(satisfies(required, actual) for actual in self.observation_types)


@dataclass(frozen=True, slots=True)
class ProviderRequest:
    capture_id: str
    requested_url: str
    target_utc: datetime
    required_type: ObservationType

    def __post_init__(self):
        if not self.capture_id or not self.requested_url:
            raise ValueError("capture identity and URL are required")
        if not isinstance(self.required_type, ObservationType) or self.required_type == ObservationType.UNAVAILABLE:
            raise ValueError("a concrete observation type is required")
        object.__setattr__(self, "target_utc", require_aware_utc(self.target_utc, "target_utc"))


@dataclass(frozen=True, slots=True)
class AuthorizationCheck:
    state: AuthorizationState
    evidence_reference: str | None = None

    def __post_init__(self):
        if not isinstance(self.state, AuthorizationState):
            raise ValueError("invalid authorization state")
        if self.state == AuthorizationState.VERIFIED and not self.evidence_reference:
            raise ValueError("verified authorization requires an evidence reference")


@dataclass(frozen=True, slots=True)
class ProviderEvidence:
    """Reference to actual provider evidence. Storage verification is a later boundary."""
    capture_id: str
    provider_id: str
    provider_version: str
    observation_type: ObservationType
    observed_at_utc: datetime
    authorization_reference: str
    artifact_reference: str | None = None
    artifact_sha256: str | None = None
    provenance_reference: str | None = None

    def __post_init__(self):
        if not all((self.capture_id, self.provider_id, self.provider_version, self.authorization_reference)):
            raise ValueError("evidence identity and authorization reference are required")
        if not isinstance(self.observation_type, ObservationType) or self.observation_type == ObservationType.UNAVAILABLE:
            raise ValueError("evidence requires a concrete observation type")
        if (self.artifact_reference is None) != (self.artifact_sha256 is None):
            raise ValueError("artifact reference and digest must be supplied together")
        if self.artifact_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", self.artifact_sha256):
            raise ValueError("artifact digest must be lowercase SHA-256")
        if self.observation_type in {ObservationType.BROWSER_SCREENSHOT, ObservationType.MANUAL_SCREENSHOT} and not self.artifact_reference:
            raise ValueError("screenshot evidence requires a stored artifact reference")
        object.__setattr__(self, "observed_at_utc", require_aware_utc(self.observed_at_utc, "observed_at_utc"))


class ObservationProvider(Protocol):
    provider_id: str
    provider_version: str
    capabilities: ProviderCapabilities

    def capability_check(self, request: ProviderRequest) -> bool: ...
    def authorization_endpoints(self, request: ProviderRequest) -> tuple[str, ...]: ...
    def authorization_check(self, request: ProviderRequest) -> AuthorizationCheck: ...
    def inspect(self, request: ProviderRequest) -> dict[str, object]: ...
    async def observe(self, request: ProviderRequest) -> ProviderEvidence: ...
    def stage_artifact(self, evidence: ProviderEvidence, observation_id: str) -> dict[str, object]: ...
    def retrieve_artifact(self, reference: str) -> bytes: ...
    def get_provenance(self, evidence: ProviderEvidence) -> dict[str, object]: ...
    def health_check(self) -> bool: ...
