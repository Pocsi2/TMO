"""UTC request coordinates and immutable capture-window rules."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4


WINDOW_BEFORE = timedelta(seconds=10)
WINDOW_AFTER = timedelta(seconds=30)
PRODUCT_MIN_HORIZON = timedelta(days=1)
PRODUCT_MAX_HORIZON = timedelta(days=7)


def require_aware_utc(value: datetime, field: str) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field} must be timezone-aware")
    return value.astimezone(timezone.utc)


def validate_product_target(anchor_utc: datetime, target: datetime) -> datetime:
    """Normalize target and enforce the normal product +1 to +7 day horizon."""
    anchor = require_aware_utc(anchor_utc, "anchor_utc")
    normalized_target = require_aware_utc(target, "target")
    horizon = normalized_target - anchor
    if horizon < PRODUCT_MIN_HORIZON or horizon > PRODUCT_MAX_HORIZON:
        raise ValueError("target must be between one and seven days after acceptance")
    return normalized_target


@dataclass(frozen=True, slots=True)
class CaptureWindow:
    start_utc: datetime
    end_utc: datetime

    def __post_init__(self) -> None:
        start = require_aware_utc(self.start_utc, "start_utc")
        end = require_aware_utc(self.end_utc, "end_utc")
        if end < start:
            raise ValueError("capture window end must not precede start")
        object.__setattr__(self, "start_utc", start)
        object.__setattr__(self, "end_utc", end)

    def contains(self, instant: datetime) -> bool:
        instant_utc = require_aware_utc(instant, "instant")
        return self.start_utc <= instant_utc <= self.end_utc

    def is_closed(self, instant: datetime) -> bool:
        return require_aware_utc(instant, "instant") > self.end_utc


@dataclass(frozen=True, slots=True)
class CaptureRequest:
    request_id: UUID
    original_url: str
    accepted_at_utc: datetime
    target_utc: datetime
    window: CaptureWindow

    def __post_init__(self) -> None:
        if not isinstance(self.request_id, UUID):
            raise ValueError("request_id must be a UUID")
        if not self.original_url or self.original_url != self.original_url.strip():
            raise ValueError("original_url must be nonempty and have no surrounding whitespace")
        anchor = require_aware_utc(self.accepted_at_utc, "accepted_at_utc")
        target = require_aware_utc(self.target_utc, "target_utc")
        expected = CaptureWindow(target - WINDOW_BEFORE, target + WINDOW_AFTER)
        if self.window != expected:
            raise ValueError("capture window must match the frozen target and policy")
        object.__setattr__(self, "accepted_at_utc", anchor)
        object.__setattr__(self, "target_utc", target)

    @classmethod
    def create(
        cls,
        original_url: str,
        accepted_at: datetime,
        target: datetime,
        *,
        request_id: UUID | None = None,
    ) -> "CaptureRequest":
        if not original_url or original_url != original_url.strip():
            raise ValueError("original_url must be nonempty and have no surrounding whitespace")
        anchor = require_aware_utc(accepted_at, "accepted_at")
        target_utc = validate_product_target(anchor, target)
        return cls(
            request_id=request_id or uuid4(),
            original_url=original_url,
            accepted_at_utc=anchor,
            target_utc=target_utc,
            window=CaptureWindow(
                start_utc=target_utc - WINDOW_BEFORE,
                end_utc=target_utc + WINDOW_AFTER,
            ),
        )

