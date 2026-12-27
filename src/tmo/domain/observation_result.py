"""Normalized provider result metadata. Artifact bytes remain outside SQLite."""
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import re
from uuid import UUID

from tmo.domain.provider_contracts import ObservationType
from tmo.domain.temporal import require_aware_utc


class ResultStatus(StrEnum):
    OBSERVED = "OBSERVED"
    DISCOVERED = "DISCOVERED"
    UNAVAILABLE = "UNAVAILABLE"


@dataclass(frozen=True, slots=True)
class ObservationResult:
    observation_id: UUID
    capture_id: str
    projection_id: UUID
    target_utc: datetime
    observation_type: ObservationType
    result_status: ResultStatus
    requested_url: str
    provider_id: str | None = None
    provider_version: str | None = None
    final_url: str | None = None
    observed_at_utc: datetime | None = None
    response_status: int | None = None
    content_type: str | None = None
    artifact_reference: str | None = None
    artifact_sha256: str | None = None
    artifact_size: int | None = None
    provenance_reference: str | None = None
    authorization_reference: str | None = None
    diagnostic_reference: str | None = None
    failure_reason: str | None = None

    def __post_init__(self):
        if not isinstance(self.observation_id, UUID) or not isinstance(self.projection_id, UUID):
            raise ValueError("observation and projection IDs must be UUIDs")
        if not self.capture_id or not self.requested_url:
            raise ValueError("capture identity and requested URL are required")
        if not isinstance(self.observation_type, ObservationType) or not isinstance(self.result_status, ResultStatus):
            raise ValueError("invalid result type or status")
        object.__setattr__(self, "target_utc", require_aware_utc(self.target_utc, "target_utc"))
        if self.observed_at_utc is not None:
            object.__setattr__(self, "observed_at_utc", require_aware_utc(self.observed_at_utc, "observed_at_utc"))
        if self.response_status is not None and (type(self.response_status) is not int or not 100 <= self.response_status <= 599):
            raise ValueError("invalid HTTP response status")
        if self.result_status == ResultStatus.UNAVAILABLE:
            if (self.observation_type != ObservationType.UNAVAILABLE or not self.failure_reason
                    or any(x is not None for x in (self.observed_at_utc, self.artifact_reference,
                        self.artifact_sha256, self.artifact_size, self.provenance_reference,
                        self.final_url, self.content_type))):
                raise ValueError("unavailable results cannot claim observed evidence")
        else:
            expected = ResultStatus.DISCOVERED if self.observation_type == ObservationType.SEARCH_DISCOVERY else ResultStatus.OBSERVED
            if (self.observation_type == ObservationType.UNAVAILABLE or self.result_status != expected
                    or not all((self.provider_id, self.provider_version, self.observed_at_utc,
                                self.artifact_reference, self.provenance_reference, self.authorization_reference))
                    or not self.artifact_sha256 or not re.fullmatch(r"[0-9a-f]{64}", self.artifact_sha256)
                    or type(self.artifact_size) is not int or self.artifact_size <= 0 or self.failure_reason):
                raise ValueError("observed results require typed, authorized and hashed evidence")

    def to_payload(self):
        from dataclasses import fields
        result = {field.name: getattr(self, field.name) for field in fields(self)}
        for key in ("observation_id", "projection_id"):
            result[key] = str(result[key])
        for key in ("target_utc", "observed_at_utc"):
            result[key] = result[key].isoformat() if result[key] is not None else None
        result["observation_type"] = self.observation_type.value
        result["result_status"] = self.result_status.value
        return result

    @classmethod
    def from_payload(cls, payload):
        data = dict(payload)
        for key in ("observation_id", "projection_id"):
            data[key] = UUID(data[key])
        for key in ("target_utc", "observed_at_utc"):
            if data[key] is not None:
                data[key] = datetime.fromisoformat(data[key])
        data["observation_type"] = ObservationType(data["observation_type"])
        data["result_status"] = ResultStatus(data["result_status"])
        return cls(**data)
