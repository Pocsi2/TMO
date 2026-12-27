"""Clock interfaces and production clock implementations.

TestClock deliberately lives in the automated test package, never here.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Protocol


class PhysicalClock(Protocol):
    """Source of factual UTC timestamps."""

    def now_utc(self) -> datetime: ...


class MonotonicClock(Protocol):
    """Source of elapsed durations and timeout measurements."""

    def now_ns(self) -> int: ...


class SystemPhysicalClock:
    """OS wall clock normalized to an aware UTC instant."""

    def now_utc(self) -> datetime:
        return datetime.now(timezone.utc)


class SystemMonotonicClock:
    """OS monotonic counter, suitable only for elapsed-time calculations."""

    def now_ns(self) -> int:
        return time.monotonic_ns()

