"""Create a durable initial composition without performing physical observation."""
from uuid import uuid5

from tmo.domain.temporal import CaptureRequest
from tmo.domain.temporal_media import (TemporalMediaComposition, MediaNode, DependencyState, CompositionState)
from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore


class CompositionService:
    def __init__(self, store: SQLiteCompositionStore):
        self.store = store

    def create(self, request: CaptureRequest) -> TemporalMediaComposition:
        cid = uuid5(request.request_id, "tmc")
        existing = self.store.versions(cid)
        if existing:
            first = existing[0]
            if (first.request_id, first.source_url, first.accepted_at_utc, first.target_utc) != (
                    request.request_id, request.original_url, request.accepted_at_utc, request.target_utc):
                raise ValueError("composition identity conflicts with request")
            return first
        initial = TemporalMediaComposition(
            cid, uuid5(cid, "version:1"), 1, None, request.request_id, request.original_url,
            request.accepted_at_utc, request.target_utc, request.accepted_at_utc,
            request.target_utc, None, CompositionState.PROJECTED,
            (MediaNode(uuid5(cid, "future-observation"), DependencyState.PENDING),), ())
        self.store.save(initial)
        return initial

    def recover_projection(self, projection) -> TemporalMediaComposition:
        """Restore a missing composition from immutable persisted request coordinates."""
        request = CaptureRequest.create(projection.original_url, projection.temporal_anchor_utc,
                                        projection.target_utc, request_id=projection.request_id)
        return self.create(request)

    def recover_pending_projections(self) -> tuple[str, ...]:
        """Repair interrupted composition creation, without dispatching observations."""
        import sqlite3
        failures = []
        for entry in self.store.store.list_events():
            event = entry.envelope
            if event.event_type != "ProjectionGenerated":
                continue
            projection = self.store.store.get_projection_for_request(event.aggregate_id)
            if not projection or "tmc:required" not in projection.evidence_references:
                continue
            try:
                self.recover_projection(projection)
            except (ValueError, OSError, sqlite3.Error):
                failures.append(event.aggregate_id)
        return tuple(failures)
