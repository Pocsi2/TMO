"""Phase 7 planning only. This module never contacts an external site."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import json
from pathlib import Path
from uuid import UUID, uuid4

from tmo.domain.temporal import CaptureWindow, require_aware_utc

TARGET_URL = "https://www.timeanddate.com/worldclock/"
OFFSETS = (150, 210)


@dataclass(frozen=True)
class ReferenceRequest:
    request_id: UUID
    original_url: str
    accepted_at_utc: datetime
    target_utc: datetime
    window: CaptureWindow

    def __post_init__(self):
        anchor = require_aware_utc(self.accepted_at_utc, "anchor")
        target = require_aware_utc(self.target_utc, "target")
        if not isinstance(self.request_id, UUID) or self.original_url != TARGET_URL:
            raise ValueError("invalid Phase 7 integration identity")
        if target - anchor not in tuple(timedelta(seconds=n) for n in OFFSETS):
            raise ValueError("unsupported Phase 7 integration offset")
        if self.window != CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30)):
            raise ValueError("invalid frozen integration window")
        object.__setattr__(self, "accepted_at_utc", anchor)
        object.__setattr__(self, "target_utc", target)


def plan_requests(clock):
    """Read the physical clock once for both integration-only coordinates."""
    anchor = require_aware_utc(clock.now_utc(), "anchor")
    requests = []
    for seconds in OFFSETS:
        target = anchor + timedelta(seconds=seconds)
        requests.append(ReferenceRequest(uuid4(), TARGET_URL, anchor, target,
                                        CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30))))
    return tuple(requests)


def preflight(config_path):
    """Validate the configured plan and report blockers without performing I/O on the network."""
    config = json.loads(Path(config_path).read_text(encoding="utf-8"))
    if (config.get("integration_id") != "TIMEANDDATE_RECONCILIATION_E2E"
            or config.get("target_url") != TARGET_URL or config.get("capture_offsets_seconds") != list(OFFSETS)
            or config.get("reference") != "visible UTC clock"):
        raise ValueError("unexpected Phase 7 integration configuration")
    # Planning is the only supported operation until an authorized live runner is reviewed.
    if config.get("live_execution_enabled") is not False:
        raise ValueError("live execution is unavailable in the planning interface")
    return {"status": "BLOCKED", "reason": "Documented permission for automated capture and retention is required",
            "authorization_reference_present": bool(config.get("authorization_reference")),
            "live_execution": "NOT_RUN"}
