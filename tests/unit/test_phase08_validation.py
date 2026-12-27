import unittest
from datetime import datetime, timezone, timedelta
from tmo.integration.phase08_validation import plan_short_validation
from tmo.domain.temporal import CaptureRequest

class Clock:
    def __init__(self):
        self.calls = 0
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        self.calls += 1
        return self.now

class ShortValidationTests(unittest.TestCase):
    def test_offsets_and_product_boundaries(self):
        clock = Clock()
        a,b = plan_short_validation(clock)
        self.assertEqual(clock.calls, 1)
        self.assertEqual(a.accepted_at_utc, b.accepted_at_utc)
        self.assertEqual(a.target_utc-clock.now, timedelta(minutes=10))
        self.assertEqual(b.target_utc-clock.now, timedelta(minutes=15))
        self.assertNotEqual(a.request_id, b.request_id)
        with self.assertRaises(ValueError):
            CaptureRequest.create(a.original_url, clock.now, a.target_utc)
        CaptureRequest.create(a.original_url, clock.now, clock.now+timedelta(days=7))
        with self.assertRaises(ValueError):
            CaptureRequest.create(a.original_url, clock.now, clock.now+timedelta(days=7, seconds=1))
