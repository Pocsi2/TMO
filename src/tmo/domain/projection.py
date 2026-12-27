"""Pure deterministic structured projection; never reads future page content."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID, uuid4

from tmo.domain.temporal import (
    PRODUCT_MAX_HORIZON,
    CaptureRequest,
    require_aware_utc,
)


def _iso(value: datetime) -> str:
    return require_aware_utc(value, "projection timestamp").isoformat(timespec="microseconds")


@dataclass(frozen=True, slots=True)
class ProjectionArtifact:
    projection_id: UUID
    request_id: UUID
    original_url: str
    target_utc: datetime
    window_start_utc: datetime
    window_end_utc: datetime
    projection_created_at_utc: datetime
    temporal_anchor_utc: datetime
    status: str
    algorithm_version: str
    renderer_version: str
    evidence_references: tuple[str, ...]
    causal_dependencies: tuple[UUID, ...]
    logical_digest: str

    def __post_init__(self) -> None:
        if not isinstance(self.projection_id, UUID) or not isinstance(self.request_id, UUID):
            raise ValueError("projection_id and request_id must be UUID values")
        if any(not isinstance(item, UUID) for item in self.causal_dependencies):
            raise ValueError("causal_dependencies must contain UUID values")
        if not self.original_url or self.original_url != self.original_url.strip():
            raise ValueError("original_url must be nonempty and have no surrounding whitespace")
        for field in (
            "target_utc", "window_start_utc", "window_end_utc",
            "projection_created_at_utc", "temporal_anchor_utc",
        ):
            object.__setattr__(self, field, require_aware_utc(getattr(self, field), field))
        if not self.window_start_utc <= self.target_utc <= self.window_end_utc:
            raise ValueError("target must be inside the frozen projection window")
        horizon = self.target_utc - self.temporal_anchor_utc
        # Artifacts also represent the explicitly specified live integration
        # targets. Product request admission retains its one-day minimum.
        if not horizon.total_seconds() > 0 or horizon > PRODUCT_MAX_HORIZON:
            raise ValueError("projection target must be after its anchor and within seven days")
        if self.status != "PROJECTED":
            raise ValueError("projection status must be PROJECTED")
        if not self.algorithm_version or not self.renderer_version:
            raise ValueError("algorithm and renderer versions are required")
        if any(not isinstance(ref, str) or not ref.strip() for ref in self.evidence_references):
            raise ValueError("evidence references must be nonempty strings")
        if len(set(self.evidence_references)) != len(self.evidence_references):
            raise ValueError("evidence references must be unique")
        if len(set(self.causal_dependencies)) != len(self.causal_dependencies):
            raise ValueError("causal dependencies must be unique")
        if len(self.logical_digest) != 64 or any(c not in "0123456789abcdef" for c in self.logical_digest):
            raise ValueError("logical_digest must be a lowercase SHA-256 hex digest")
        canonical = json.dumps(
            self.logical_document(), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        )
        expected = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        if expected != self.logical_digest:
            raise ValueError("logical_digest does not match projection content")

    def logical_document(self) -> dict[str, object]:
        """Stable logical content; excludes generated identity and creation time."""
        return {
            "request_id": str(self.request_id),
            "original_url": self.original_url,
            "target_utc": _iso(self.target_utc),
            "window_start_utc": _iso(self.window_start_utc),
            "window_end_utc": _iso(self.window_end_utc),
            "temporal_anchor_utc": _iso(self.temporal_anchor_utc),
            "status": self.status,
            "algorithm_version": self.algorithm_version,
            "renderer_version": self.renderer_version,
            "evidence_references": list(self.evidence_references),
            "causal_dependencies": [str(item) for item in self.causal_dependencies],
        }

    def to_payload(self) -> dict[str, object]:
        return {
            "projection_id": str(self.projection_id),
            **self.logical_document(),
            "projection_created_at_utc": _iso(self.projection_created_at_utc),
            "logical_digest": self.logical_digest,
            "unobserved": True,
        }


class ProjectionEngine:
    """Pure projector with explicit inputs and no clock, browser, DB, or I/O."""

    def __init__(
        self,
        algorithm_version: str = "projection-v1",
        renderer_version: str = "structured-data-v1",
    ) -> None:
        if not algorithm_version or not renderer_version:
            raise ValueError("algorithm and renderer versions must be nonempty")
        self.algorithm_version = algorithm_version
        self.renderer_version = renderer_version

    def project(
        self,
        request: CaptureRequest,
        *,
        projection_created_at_utc: datetime,
        evidence_references: tuple[str, ...] = (),
        causal_dependencies: tuple[UUID, ...] = (),
        projection_id: UUID | None = None,
    ) -> ProjectionArtifact:
        created = require_aware_utc(projection_created_at_utc, "projection_created_at_utc")
        refs = tuple(sorted(set(evidence_references)))
        dependencies = tuple(sorted(set(causal_dependencies), key=str))
        document = {
            "request_id": str(request.request_id),
            "original_url": request.original_url,
            "target_utc": _iso(request.target_utc),
            "window_start_utc": _iso(request.window.start_utc),
            "window_end_utc": _iso(request.window.end_utc),
            "temporal_anchor_utc": _iso(request.accepted_at_utc),
            "status": "PROJECTED",
            "algorithm_version": self.algorithm_version,
            "renderer_version": self.renderer_version,
            "evidence_references": list(refs),
            "causal_dependencies": [str(item) for item in dependencies],
        }
        canonical = json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return ProjectionArtifact(
            projection_id=projection_id or uuid4(),
            request_id=request.request_id,
            original_url=request.original_url,
            target_utc=request.target_utc,
            window_start_utc=request.window.start_utc,
            window_end_utc=request.window.end_utc,
            projection_created_at_utc=created,
            temporal_anchor_utc=request.accepted_at_utc,
            status="PROJECTED",
            algorithm_version=self.algorithm_version,
            renderer_version=self.renderer_version,
            evidence_references=refs,
            causal_dependencies=dependencies,
            logical_digest=digest,
        )

