"""Isolated Phase 8 physical validation coordinates, outside product admission."""
from datetime import timedelta
from uuid import uuid4
from tmo.integration.phase07_dual import DualCaptureRequest, TARGET_URL
from tmo.domain.temporal import CaptureWindow, require_aware_utc

OFFSETS = (600, 900)

def plan_short_validation(clock):
    anchor = require_aware_utc(clock.now_utc(), "anchor")
    return tuple(DualCaptureRequest(uuid4(), TARGET_URL, anchor, anchor + timedelta(seconds=n),
        CaptureWindow(anchor + timedelta(seconds=n-10), anchor + timedelta(seconds=n+30))) for n in OFFSETS)
