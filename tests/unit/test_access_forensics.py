import unittest

from tmo.domain.clocks import SystemPhysicalClock
from tmo.infrastructure.access_forensics import ForensicSession, Outcome


class ForensicSessionTests(unittest.TestCase):
    def test_bounded_records_redact_origins_and_preserve_identity(self):
        session = ForensicSession("capture", "attempt", "correlation", "https://user:secret@example.com/?token=secret",
                                  SystemPhysicalClock(), limit=1)
        session.record("navigation", Outcome.SUCCESS, evidence={"origin": "https://user:secret@example.com/path?token=secret",
                                                               "authorization": "secret"})
        session.record("resource", Outcome.FAILURE)
        writes = session.writes(None)
        self.assertEqual(session.dropped, 1)
        self.assertEqual(session.records[0].evidence, {"origin": "https://example.com"})
        self.assertNotIn("secret", str([dict(w.envelope.payload) for w in writes]))
        self.assertTrue(all(w.envelope.correlation_id == "correlation" for w in writes))

    def test_span_records_failure_without_exception_message(self):
        session = ForensicSession("capture", "attempt", "correlation", "https://example.com", SystemPhysicalClock())
        with self.assertRaisesRegex(ValueError, "secret"):
            with session.span("storage"):
                raise ValueError("secret")
        record = session.records[0]
        self.assertEqual(record.outcome, Outcome.FAILURE)
        self.assertGreaterEqual(record.duration_ms, 0)
        self.assertEqual(record.error_class, "ValueError")
        self.assertNotIn("secret", str(record))
