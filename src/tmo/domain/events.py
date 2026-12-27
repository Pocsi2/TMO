"""Versioned immutable event envelopes and media metadata."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from types import MappingProxyType
from typing import Mapping
from uuid import UUID

from tmo.domain.projection import ProjectionArtifact
from tmo.domain.observation import ObservationArtifact
from tmo.domain.reconciliation import ReconciliationRecord
from tmo.domain.observation_result import ObservationResult


def _utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class EventEnvelope:
    event_id: UUID
    event_type: str
    aggregate_id: str
    schema_version: int
    occurred_at_utc: datetime
    payload: Mapping[str, object]
    correlation_id: str
    causation_id: UUID | None = None
    idempotency_key: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.event_id, UUID):
            raise ValueError("event_id must be a UUID")
        if not self.event_type or not self.aggregate_id or not self.correlation_id:
            raise ValueError("event_type, aggregate_id, and correlation_id are required")
        if self.schema_version < 1:
            raise ValueError("schema_version must be positive")
        object.__setattr__(self, "occurred_at_utc", _utc(self.occurred_at_utc, "occurred_at_utc"))
        frozen_payload = MappingProxyType(dict(self.payload))
        json.dumps(dict(frozen_payload), sort_keys=True, separators=(",", ":"), allow_nan=False)
        object.__setattr__(self, "payload", frozen_payload)
        if self.idempotency_key == "":
            raise ValueError("idempotency_key must be omitted or nonempty")


@dataclass(frozen=True, slots=True)
class PersistedEvent:
    append_sequence: int
    envelope: EventEnvelope
    recorded_at_utc: datetime
    causal_predecessors: tuple[UUID, ...]


@dataclass(frozen=True, slots=True)
class EventWrite:
    envelope: EventEnvelope
    causal_predecessors: tuple[UUID, ...] = ()
    media: "MediaMetadata | None" = None
    projection: ProjectionArtifact | None = None
    observation: ObservationArtifact | None = None
    reconciliation: ReconciliationRecord | None = None
    provider_result: ObservationResult | None = None


@dataclass(frozen=True, slots=True)
class MediaMetadata:
    request_id: str
    attempt_id: str
    path: str
    byte_size: int
    sha256: str
    captured_at_utc: datetime

    def __post_init__(self) -> None:
        if not self.request_id or not self.attempt_id or not self.path:
            raise ValueError("request_id, attempt_id, and path are required")
        if self.byte_size < 0:
            raise ValueError("byte_size must not be negative")
        if re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise ValueError("sha256 must be 64 lowercase hexadecimal characters")
        object.__setattr__(self, "captured_at_utc", _utc(self.captured_at_utc, "captured_at_utc"))

