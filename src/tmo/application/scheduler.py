"""Deterministic one-request temporal scheduling decisions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum

from tmo.domain.clocks import PhysicalClock
from tmo.domain.temporal import CaptureRequest, require_aware_utc


class ScheduleDecision(StrEnum):
    WAIT = "WAIT"
    DUE = "DUE"
    MISSED = "MISSED"


@dataclass(frozen=True, slots=True)
class SchedulerEvaluation:
    request_id: str
    checked_at_utc: datetime
    decision: ScheduleDecision


class TemporalScheduler:
    """Pure boundary policy with injected factual time source."""

    def __init__(self, clock: PhysicalClock) -> None:
        self._clock = clock

    def evaluate(self, request: CaptureRequest) -> SchedulerEvaluation:
        checked_at = require_aware_utc(self._clock.now_utc(), "clock.now_utc()")
        if checked_at < request.window.start_utc:
            decision = ScheduleDecision.WAIT
        elif checked_at <= request.window.end_utc:
            decision = ScheduleDecision.DUE
        else:
            decision = ScheduleDecision.MISSED
        return SchedulerEvaluation(str(request.request_id), checked_at, decision)

