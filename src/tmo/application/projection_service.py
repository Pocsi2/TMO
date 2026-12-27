"""Immediate request/projection transaction orchestration."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite, PersistedEvent
from tmo.domain.projection import ProjectionArtifact, ProjectionEngine
from tmo.domain.temporal import CaptureRequest, require_aware_utc
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict, SQLiteEventStore


@dataclass(frozen=True, slots=True)
class ProjectionCommitResult:
    request_id: UUID
    projection: ProjectionArtifact
    events: tuple[PersistedEvent, ...]
    reused_existing_commit: bool


class ProjectionService:
    """Creates and persists a projection with its request lifecycle events."""

    def __init__(
        self,
        event_store: SQLiteEventStore,
        *,
        clock: PhysicalClock | None = None,
        engine: ProjectionEngine | None = None,
    ) -> None:
        self._store = event_store
        self._clock = clock or SystemPhysicalClock()
        self._engine = engine or ProjectionEngine()

    def commit_request(
        self,
        request: CaptureRequest,
        *,
        evidence_references: tuple[str, ...] = (),
    ) -> ProjectionCommitResult:
        request_id = str(request.request_id)
        existing = self._existing_commit(request, evidence_references)
        if existing is not None:
            return existing

        scheduled_at = require_aware_utc(self._clock.now_utc(), "scheduled_at_utc")
        projected_at = require_aware_utc(self._clock.now_utc(), "projection_created_at_utc")
        request_event_id = uuid4()
        schedule_event_id = uuid4()
        projection_event_id = uuid4()
        correlation_id = request_id
        projection = self._engine.project(
            request,
            projection_created_at_utc=projected_at,
            evidence_references=evidence_references,
            causal_dependencies=(request_event_id, schedule_event_id),
        )

        requested = EventEnvelope(
            request_event_id, "CaptureRequested", request_id, 1,
            request.accepted_at_utc,
            {
                "original_url": request.original_url,
                "accepted_at_utc": request.accepted_at_utc.isoformat(),
                "target_utc": request.target_utc.isoformat(),
            }, correlation_id, idempotency_key=f"{request_id}:requested",
        )
        scheduled = EventEnvelope(
            schedule_event_id, "CaptureScheduled", request_id, 1,
            scheduled_at,
            {
                "target_utc": request.target_utc.isoformat(),
                "window_start_utc": request.window.start_utc.isoformat(),
                "window_end_utc": request.window.end_utc.isoformat(),
            }, correlation_id, causation_id=request_event_id,
            idempotency_key=f"{request_id}:scheduled",
        )
        generated = EventEnvelope(
            projection_event_id, "ProjectionGenerated", request_id, 1,
            projected_at, projection.to_payload(), correlation_id,
            causation_id=schedule_event_id, idempotency_key=f"{request_id}:projection",
        )
        try:
            saved = self._store.append_many((
                EventWrite(requested),
                EventWrite(scheduled),
                EventWrite(
                    generated,
                    causal_predecessors=(request_event_id,),
                    projection=projection,
                ),
            ))
        except IdempotencyConflict:
            # A concurrent retry may have committed the complete transaction while
            # this caller was waiting for SQLite's write lock. Return that artifact.
            existing = self._existing_commit(request, evidence_references)
            if existing is not None:
                return existing
            raise
        return ProjectionCommitResult(request.request_id, projection, saved, False)

    def _existing_commit(
        self, request: CaptureRequest, evidence_references: tuple[str, ...]
    ) -> ProjectionCommitResult | None:
        request_id = str(request.request_id)
        artifact = self._store.get_projection_for_request(request_id)
        if artifact is None:
            return None
        same_request = (
            artifact.original_url == request.original_url
            and artifact.target_utc == request.target_utc
            and artifact.window_start_utc == request.window.start_utc
            and artifact.window_end_utc == request.window.end_utc
            and artifact.temporal_anchor_utc == request.accepted_at_utc
            and artifact.evidence_references == tuple(sorted(set(evidence_references)))
            and artifact.algorithm_version == self._engine.algorithm_version
            and artifact.renderer_version == self._engine.renderer_version
        )
        if not same_request:
            raise IdempotencyConflict("request ID already has a different committed projection")
        initial_event_types = {"CaptureRequested", "CaptureScheduled", "ProjectionGenerated"}
        events = tuple(
            event for event in self._store.list_events()
            if event.envelope.aggregate_id == request_id
            and event.envelope.event_type in initial_event_types
        )
        if len(events) != 3:
            raise RuntimeError("committed projection is missing its atomic request lifecycle events")
        return ProjectionCommitResult(request.request_id, artifact, events, True)

