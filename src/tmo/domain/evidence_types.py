"""Explicit evidence compatibility and type properties."""
from dataclasses import dataclass
from types import MappingProxyType

from tmo.domain.provider_contracts import ObservationType as Kind


@dataclass(frozen=True)
class EvidenceProfile:
    screenshot: bool = False
    structured_data: bool = False
    discovery_only: bool = False
    automated_browser: bool = False


PROFILES = MappingProxyType({
    Kind.HTTP_DOCUMENT: EvidenceProfile(),
    Kind.BROWSER_SCREENSHOT: EvidenceProfile(screenshot=True, automated_browser=True),
    Kind.STRUCTURED_API_OBSERVATION: EvidenceProfile(structured_data=True),
    Kind.MANUAL_SCREENSHOT: EvidenceProfile(screenshot=True),
    Kind.SEARCH_DISCOVERY: EvidenceProfile(structured_data=True, discovery_only=True),
    Kind.UNAVAILABLE: EvidenceProfile(),
})


def satisfies(required: Kind, actual: Kind) -> bool:
    """No implicit conversions, including between manual and automated screenshots."""
    return isinstance(required, Kind) and isinstance(actual, Kind) and required != Kind.UNAVAILABLE and required == actual


def profile(kind: Kind) -> EvidenceProfile:
    if not isinstance(kind, Kind):
        raise ValueError("unknown evidence type")
    return PROFILES[kind]
