"""Immutable explanation of how a projection relates to observed evidence."""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID


OUTCOMES = {
    "RECONCILED", "RECONCILED_WITH_DIFFERENCES", "PENDING_OBSERVATION",
    "OBSERVATION_UNAVAILABLE", "INTEGRITY_FAILURE", "RECONCILIATION_FAILED",
}


def _utc(value: datetime | None, field: str) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class ProviderReconciliationEvidence:
    observation_id: UUID
    observation_type: str
    required_type: str
    provider_id: str | None
    provider_version: str | None
    artifact_sha256: str | None
    provenance_reference: str | None
    authorization_reference: str | None

    def to_payload(self):
        return {"observation_id": str(self.observation_id), "observation_type": self.observation_type,
                "required_type": self.required_type, "provider_id": self.provider_id,
                "provider_version": self.provider_version, "artifact_sha256": self.artifact_sha256,
                "provenance_reference": self.provenance_reference,
                "authorization_reference": self.authorization_reference}

    @classmethod
    def from_payload(cls, value):
        return cls(**{**value, "observation_id": UUID(value["observation_id"])})


@dataclass(frozen=True, slots=True)
class ReconciliationRecord:
    reconciliation_id: UUID
    request_id: str
    projection_id: UUID | None
    observation_id: UUID | None
    projection_algorithm_version: str | None
    observation_timestamp_utc: datetime | None
    target_timestamp_utc: datetime | None
    actual_capture_timestamp_utc: datetime | None
    temporal_deviation_seconds: float | None
    observation_integrity_status: str
    projection_provenance: tuple[str, ...]
    outcome: str
    findings: tuple[str, ...]
    failure_reason: str | None = None
    rules_version: str = "reconciliation-v1"
    provider_evidence: ProviderReconciliationEvidence | None = None

    def __post_init__(self) -> None:
        if not self.request_id or not self.rules_version:
            raise ValueError("request ID and reconciliation rules version are required")
        if self.outcome not in OUTCOMES:
            raise ValueError("unsupported reconciliation outcome")
        if self.observation_integrity_status not in {"PASS", "FAIL", "NOT_APPLICABLE"}:
            raise ValueError("unsupported observation integrity status")
        for field in ("observation_timestamp_utc", "target_timestamp_utc", "actual_capture_timestamp_utc"):
            object.__setattr__(self, field, _utc(getattr(self, field), field))
        if self.temporal_deviation_seconds is not None and not math.isfinite(self.temporal_deviation_seconds):
            raise ValueError("temporal deviation must be finite")
        if self.observation_id is None and self.provider_evidence is None and self.actual_capture_timestamp_utc is not None:
            raise ValueError("actual capture time requires an observation reference")
        if self.outcome == "RECONCILIATION_FAILED" and not self.failure_reason:
            raise ValueError("failed reconciliation requires a failure reason")
        if self.outcome not in {"RECONCILIATION_FAILED", "OBSERVATION_UNAVAILABLE"} and self.failure_reason is not None:
            raise ValueError("failure reason is only valid for failed or unavailable outcomes")
        if self.outcome == "OBSERVATION_UNAVAILABLE" and not self.failure_reason:
            raise ValueError("unavailable observation requires a reason")

    def to_payload(self) -> dict[str, object]:
        result = {
            "reconciliation_id": str(self.reconciliation_id), "request_id": self.request_id,
            "projection_id": str(self.projection_id) if self.projection_id else None,
            "observation_id": str(self.observation_id) if self.observation_id else None,
            "projection_algorithm_version": self.projection_algorithm_version,
            "observation_timestamp_utc": self.observation_timestamp_utc.isoformat() if self.observation_timestamp_utc else None,
            "target_timestamp_utc": self.target_timestamp_utc.isoformat() if self.target_timestamp_utc else None,
            "actual_capture_timestamp_utc": self.actual_capture_timestamp_utc.isoformat() if self.actual_capture_timestamp_utc else None,
            "temporal_deviation_seconds": self.temporal_deviation_seconds,
            "observation_integrity_status": self.observation_integrity_status,
            "projection_provenance": list(self.projection_provenance), "outcome": self.outcome,
            "findings": list(self.findings), "failure_reason": self.failure_reason,
            "rules_version": self.rules_version,
        }
        if self.provider_evidence is not None:
            result["provider_evidence"] = self.provider_evidence.to_payload()
        return result
