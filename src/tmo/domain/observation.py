"""Immutable factual metadata for a successfully captured browser page."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID


@dataclass(frozen=True, slots=True)
class ObservationArtifact:
    observation_id: UUID
    request_id: str
    attempt_id: str
    original_url: str
    final_url: str
    attempt_started_at_utc: datetime
    captured_at_utc: datetime
    capture_finished_at_utc: datetime
    browser_version: str
    viewport_width: int
    viewport_height: int
    image_width: int
    image_height: int
    image_format: str
    byte_size: int
    sha256: str
    media_path: str

    def __post_init__(self) -> None:
        if not self.request_id or not self.attempt_id or not self.original_url or not self.final_url:
            raise ValueError("observation request, attempt, and URLs are required")
        if not self.browser_version or not self.media_path:
            raise ValueError("browser version and media path are required")
        for field in ("viewport_width", "viewport_height", "image_width", "image_height", "byte_size"):
            if getattr(self, field) <= 0:
                raise ValueError(f"{field} must be positive")
        if self.byte_size > 32 * 1024 * 1024:
            raise ValueError("observation screenshot must not exceed 32 MiB")
        if self.image_format.upper() != "PNG":
            raise ValueError("factual observations must use PNG screenshots")
        if re.fullmatch(r"[0-9a-f]{64}", self.sha256) is None:
            raise ValueError("sha256 must be 64 lowercase hexadecimal characters")
        for field in ("attempt_started_at_utc", "captured_at_utc", "capture_finished_at_utc"):
            value = getattr(self, field)
            if value.tzinfo is None or value.utcoffset() is None:
                raise ValueError(f"{field} must be timezone-aware")
            object.__setattr__(self, field, value.astimezone(timezone.utc))
        if not self.attempt_started_at_utc <= self.captured_at_utc <= self.capture_finished_at_utc:
            raise ValueError("capture timestamps must be ordered")

    def to_payload(self) -> dict[str, object]:
        return {
            "observation_id": str(self.observation_id), "request_id": self.request_id,
            "attempt_id": self.attempt_id, "original_url": self.original_url,
            "final_url": self.final_url, "attempt_started_at_utc": self.attempt_started_at_utc.isoformat(),
            "captured_at_utc": self.captured_at_utc.isoformat(),
            "capture_finished_at_utc": self.capture_finished_at_utc.isoformat(),
            "browser_version": self.browser_version,
            "viewport_width": self.viewport_width, "viewport_height": self.viewport_height,
            "image_width": self.image_width, "image_height": self.image_height,
            "image_format": self.image_format.upper(), "byte_size": self.byte_size,
            "sha256": self.sha256, "media_path": self.media_path, "status": "OBSERVED",
        }
