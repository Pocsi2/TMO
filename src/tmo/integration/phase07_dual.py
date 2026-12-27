"""Isolated dual-time integration coordinates for Phase 7."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID, uuid4
from tmo.domain.temporal import CaptureWindow, require_aware_utc

TARGET_URL = "https://httpbin.org/html"
OFFSETS = (150, 210)

@dataclass(frozen=True)
class DualCaptureRequest:
    request_id: UUID
    original_url: str
    accepted_at_utc: datetime
    target_utc: datetime
    window: CaptureWindow

def plan_dual(clock):
    anchor = require_aware_utc(clock.now_utc(), "anchor")
    return tuple(DualCaptureRequest(uuid4(), TARGET_URL, anchor, anchor + timedelta(seconds=n),
        CaptureWindow(anchor + timedelta(seconds=n-10), anchor + timedelta(seconds=n+30)))
        for n in OFFSETS)
