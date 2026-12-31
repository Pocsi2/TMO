import unittest
from datetime import datetime, timezone, timedelta
from tmo.integration.phase07_dual import plan_dual, TARGET_URL
from tmo.domain.temporal import CaptureRequest

class FixedClock:
    def __init__(self):
        self.calls = 0
        self.instant = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        self.calls += 1
        return self.instant

class DualPlanTests(unittest.TestCase):
    def test_one_anchor_and_independent_targets(self):
        clock = FixedClock()
        a, b = plan_dual(clock)
        self.assertEqual(clock.calls, 1)
        self.assertEqual(a.accepted_at_utc, b.accepted_at_utc)
        self.assertEqual(a.target_utc - a.accepted_at_utc, timedelta(seconds=150))
        self.assertEqual(b.target_utc - b.accepted_at_utc, timedelta(seconds=210))
        self.assertNotEqual(a.request_id, b.request_id)
        self.assertEqual(a.original_url, TARGET_URL)

    def test_product_horizon_stays_enforced(self):
        a, _ = plan_dual(FixedClock())
        with self.assertRaises(ValueError):
            CaptureRequest.create(a.original_url, a.accepted_at_utc, a.target_utc)
