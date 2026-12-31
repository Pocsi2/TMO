"""Explicit operator submission of a PNG; never scans files or the clipboard."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import re
from uuid import uuid4

from tmo.domain.provider_contracts import ObservationType as Kind, ProviderCapabilities
from tmo.domain.temporal import require_aware_utc
from tmo.domain.png_validation import validate_png
from tmo.domain.events import EventEnvelope
from .base import fenced_observation, AuthorizedProvider


@dataclass(frozen=True)
class ManualSubmission:
    operator_id: str
    authorization_reference: str
    original_url: str
    observed_at_utc: datetime
    png: bytes
    declaration: str
    browser_identification: str | None = None


class ManualVisualObservationProvider(AuthorizedProvider):
    provider_id = "manual-visual"
    capabilities = ProviderCapabilities(frozenset({Kind.MANUAL_SCREENSHOT}),
        ("Requires explicit operator submission; no automated navigation",), True,
        ("Operator and source screenshot authorization",), ("operator_id", "declaration", "sha256"))

    def __init__(self, authorize, artifacts, store, operator_authorize, *, clock=None):
        super().__init__(authorize, artifacts, clock=clock)
        self.store, self.operator_authorize = store, operator_authorize

    @fenced_observation
    async def observe(self, request, submission):
        self.require_type(request)
        reference = self.require_authorized(request.requested_url, Kind.MANUAL_SCREENSHOT)
        if (not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", submission.operator_id)
                or submission.authorization_reference != reference or submission.original_url != request.requested_url
                or not submission.declaration.strip() or len(submission.declaration) > 1024
                or not self.operator_authorize(submission.operator_id, reference)):
            raise PermissionError("operator identity, matching permission and provenance are required")
        if not isinstance(submission.observed_at_utc, datetime):
            raise ValueError("manual observation timestamp is required")
        observed = require_aware_utc(submission.observed_at_utc, "observed_at_utc")
        if (observed > self.clock.now_utc() or not request.target_utc - timedelta(seconds=10)
                <= observed <= request.target_utc + timedelta(seconds=30)):
            raise ValueError("manual observation timestamp is outside the physical capture window")
        width, height = validate_png(submission.png)
        result = self.record(request, Kind.MANUAL_SCREENSHOT, observed, reference, submission.png,
            {"requested_url": request.requested_url, "operator_id": submission.operator_id,
             "declaration": submission.declaration, "browser_identification": submission.browser_identification,
             "image_dimensions": [width, height], "format": "PNG", "origin": "manual_submission"}, exclusive=True)
        self.store.append(EventEnvelope(uuid4(), "ManualEvidenceImported", request.capture_id, 1,
            self.clock.now_utc(), {"operator_id": submission.operator_id, "authorization_reference": reference,
            "observed_at_utc": observed.isoformat(), "sha256": result.artifact_sha256,
            "provenance_reference": result.provenance_reference}, request.capture_id,
            idempotency_key=f"manual-import:{result.artifact_sha256}"))
        return result
