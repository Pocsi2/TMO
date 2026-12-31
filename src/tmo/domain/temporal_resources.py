"""Observed resource inventory. Missing evidence remains unknown."""
from dataclasses import dataclass, asdict
from datetime import datetime
from enum import StrEnum
import re
import json
from uuid import uuid5, NAMESPACE_URL

from tmo.domain.temporal import require_aware_utc


class Importance(StrEnum):
    CRITICAL = "CRITICAL"
    DEGRADABLE = "DEGRADABLE"
    NON_BLOCKING = "NON_BLOCKING"


@dataclass(frozen=True, slots=True)
class TemporalResource:
    resource_id: str
    url: str
    resource_type: str
    observed_at_utc: str
    importance: Importance
    visible: bool
    failed: bool
    fallback: bool
    reason: str
    status: int | None = None
    sha256: str | None = None
    artifact_path: str | None = None
    dimensions: tuple[int, int] | None = None
    region: tuple[float, float, float, float] | None = None
    dependencies: tuple[str, ...] = ()
    observation_id: str | None = None
    identity_basis: str = "URL_ONLY_AMBIGUOUS"

    def __post_init__(self):
        require_aware_utc(datetime.fromisoformat(self.observed_at_utc), "observed_at_utc")
        if self.sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("Invalid resource digest")
        if self.artifact_path and not self.sha256:
            raise ValueError("Stored resources require a verified digest")
        if self.dimensions and min(self.dimensions) <= 0:
            raise ValueError("Invalid resource dimensions")

    @property
    def resolution(self):
        return "MISSING" if self.failed else "VERIFIED_LOCAL" if self.artifact_path else "OBSERVED_METADATA"

    def document(self):
        return json.loads(json.dumps({**asdict(self), "resolution": self.resolution}))


def inventory_from_diagnostics(capture_id, observed_at_utc, diagnostics, observation_id=None):
    """Adapt browser evidence without inventing asset bytes, regions or edges."""
    result = {}
    for item in diagnostics:
        opaque = item.get("resource_key")
        if opaque is not None and not re.fullmatch(r"[0-9a-f]{64}", opaque):
            raise ValueError("Invalid opaque resource key")
        key = item["resource_type"] + ":" + (opaque or item["url"])
        identity = str(uuid5(NAMESPACE_URL, str(capture_id) + ":" + key))
        resource = TemporalResource(identity, item["url"], item["resource_type"], observed_at_utc,
            Importance(item["importance"]), bool(item.get("visible")), bool(item.get("failed")),
            bool(item.get("fallback")), item.get("reason", ""), item.get("status"),
            observation_id=observation_id, identity_basis="OPAQUE_URL_KEY" if opaque else "URL_ONLY_AMBIGUOUS")
        # A failed duplicate must not erase evidence of a critical dependency.
        previous = result.get(identity)
        if previous and previous != resource:
            raise ValueError("Conflicting resource diagnostics for sanitized identity")
        result[identity] = resource
    return tuple(result.values())
