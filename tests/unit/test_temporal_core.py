from __future__ import annotations

import unittest
from dataclasses import FrozenInstanceError
from datetime import datetime, timedelta, timezone

from tmo.application.scheduler import ScheduleDecision, TemporalScheduler
from tmo.domain.clocks import MonotonicClock, SystemMonotonicClock, SystemPhysicalClock
from tmo.domain.temporal import CaptureRequest, CaptureWindow, validate_product_target


UTC = timezone.utc
ANCHOR = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
TARGET = ANCHOR + timedelta(days=2)


class TestClock:
    """Deterministic test-only physical clock; never imported by production."""

    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now_utc(self) -> datetime:
        return self.instant

    def set(self, instant: datetime) -> None:
        self.instant = instant


class FakeMonotonicClock:
    """Deterministic elapsed-time counter for tests only."""

    def __init__(self, value_ns: int = 0) -> None:
        self.value_ns = value_ns

    def now_ns(self) -> int:
        return self.value_ns

    def advance(self, elapsed: timedelta) -> None:
        self.value_ns += int(elapsed.total_seconds() * 1_000_000_000)


class TemporalCoreTests(unittest.TestCase):
    def test_system_physical_clock_returns_aware_utc(self) -> None:
        instant = SystemPhysicalClock().now_utc()
        self.assertIsNotNone(instant.utcoffset())
        self.assertEqual(instant.utcoffset(), timedelta(0))

    def test_system_monotonic_clock_does_not_decrease(self) -> None:
        clock = SystemMonotonicClock()
        earlier = clock.now_ns()
        later = clock.now_ns()
        self.assertGreaterEqual(later, earlier)

    def test_target_normalizes_offset_and_checks_horizon_in_utc(self) -> None:
        anchor = datetime(2026, 1, 1, 12, tzinfo=UTC)
        plus_one = datetime(2026, 1, 2, 7, tzinfo=timezone(timedelta(hours=-5)))
        self.assertEqual(validate_product_target(anchor, plus_one), datetime(2026, 1, 2, 12, tzinfo=UTC))

    def test_target_horizon_includes_exact_one_and_seven_day_edges(self) -> None:
        self.assertEqual(validate_product_target(ANCHOR, ANCHOR + timedelta(days=1)), ANCHOR + timedelta(days=1))
        self.assertEqual(validate_product_target(ANCHOR, ANCHOR + timedelta(days=7)), ANCHOR + timedelta(days=7))

    def test_target_rejects_outside_product_horizon_and_naive_values(self) -> None:
        for delta in (timedelta(days=1) - timedelta(microseconds=1), timedelta(days=7) + timedelta(microseconds=1)):
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                validate_product_target(ANCHOR, ANCHOR + delta)
        with self.assertRaises(ValueError):
            validate_product_target(ANCHOR, datetime(2026, 1, 2, 12))

    def test_request_is_immutable_and_window_is_frozen(self) -> None:
        request = CaptureRequest.create("https://example.test/", ANCHOR, TARGET)
        self.assertEqual(request.window.start_utc, TARGET - timedelta(seconds=10))
        self.assertEqual(request.window.end_utc, TARGET + timedelta(seconds=30))
        with self.assertRaises(FrozenInstanceError):
            request.target_utc = TARGET + timedelta(days=1)  # type: ignore[misc]

    def test_direct_request_construction_cannot_change_window_policy(self) -> None:
        with self.assertRaises(ValueError):
            CaptureRequest(
                request_id=CaptureRequest.create("https://example.test/", ANCHOR, TARGET).request_id,
                original_url="https://example.test/",
                accepted_at_utc=ANCHOR,
                target_utc=TARGET,
                window=CaptureWindow(TARGET, TARGET + timedelta(seconds=30)),
            )

    def test_direct_request_construction_enforces_horizon_edges_and_rejects_outside(self) -> None:
        request_id = CaptureRequest.create("https://example.test/", ANCHOR, TARGET).request_id
        for delta in (timedelta(days=1), timedelta(days=7)):
            target = ANCHOR + delta
            request = CaptureRequest(
                request_id=request_id,
                original_url="https://example.test/",
                accepted_at_utc=ANCHOR,
                target_utc=target,
                window=CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30)),
            )
            self.assertEqual(request.target_utc, target)

        for delta in (
            timedelta(minutes=1),
            timedelta(days=1) - timedelta(microseconds=1),
            timedelta(days=7) + timedelta(microseconds=1),
        ):
            target = ANCHOR + delta
            with self.subTest(delta=delta), self.assertRaises(ValueError):
                CaptureRequest(
                    request_id=request_id,
                    original_url="https://example.test/",
                    accepted_at_utc=ANCHOR,
                    target_utc=target,
                    window=CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30)),
                )

    def test_monotonic_clock_measures_only_elapsed_duration(self) -> None:
        clock: MonotonicClock = FakeMonotonicClock()
        started = clock.now_ns()
        clock.advance(timedelta(milliseconds=250))  # type: ignore[attr-defined]
        self.assertEqual(clock.now_ns() - started, 250_000_000)

    def test_window_boundary_is_inclusive(self) -> None:
        request = CaptureRequest.create("https://example.test/", ANCHOR, TARGET)
        self.assertTrue(request.window.contains(request.window.start_utc))
        self.assertTrue(request.window.contains(request.window.end_utc))
        self.assertFalse(request.window.contains(request.window.start_utc - timedelta(microseconds=1)))
        self.assertFalse(request.window.contains(request.window.end_utc + timedelta(microseconds=1)))

    def test_scheduler_waits_before_window(self) -> None:
        request = CaptureRequest.create("https://example.test/", ANCHOR, TARGET)
        clock = TestClock(request.window.start_utc - timedelta(microseconds=1))
        self.assertEqual(TemporalScheduler(clock).evaluate(request).decision, ScheduleDecision.WAIT)

    def test_scheduler_is_due_at_both_window_edges(self) -> None:
        request = CaptureRequest.create("https://example.test/", ANCHOR, TARGET)
        clock = TestClock(request.window.start_utc)
        scheduler = TemporalScheduler(clock)
        self.assertEqual(scheduler.evaluate(request).decision, ScheduleDecision.DUE)
        clock.set(request.window.end_utc)
        self.assertEqual(scheduler.evaluate(request).decision, ScheduleDecision.DUE)

    def test_scheduler_misses_after_window_without_backdating(self) -> None:
        request = CaptureRequest.create("https://example.test/", ANCHOR, TARGET)
        clock = TestClock(request.window.end_utc + timedelta(microseconds=1))
        evaluation = TemporalScheduler(clock).evaluate(request)
        self.assertEqual(evaluation.decision, ScheduleDecision.MISSED)
        self.assertEqual(evaluation.checked_at_utc, clock.instant)


if __name__ == "__main__":
    unittest.main()

