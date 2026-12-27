"""Production-horizon scheduling of a seven-day request series."""
from datetime import timedelta
from uuid import UUID, uuid5
from tmo.domain.temporal import CaptureRequest, require_aware_utc
from tmo.application.projection_service import ProjectionService

def schedule_daily_series(store, clock, series_id: UUID, url: str, anchor_utc):
    """Persist seven independent projections using a caller-persisted series anchor."""
    anchor = require_aware_utc(anchor_utc, "anchor_utc")
    requests = tuple(CaptureRequest.create(url, anchor, anchor + timedelta(days=day),
                     request_id=uuid5(series_id, f"day:{day}")) for day in range(1, 8))
    service = ProjectionService(store, clock=clock)
    for request in requests:
        service.commit_request(request, evidence_references=(f"daily-series:{series_id}",))
    return requests
