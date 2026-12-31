import unittest

from tmo.domain.clocks import SystemPhysicalClock
from tmo.infrastructure.access_forensics import ForensicSession, Outcome


class ForensicSessionTests(unittest.TestCase):
    def test_fingerprint_is_stable_and_403_cause_remains_unknown(self):
        from tmo.infrastructure.access_forensics.assessment import assess_failure
        sessions = [ForensicSession(str(i), str(i), str(i), "https://example.com/?secret=x", SystemPhysicalClock())
                    for i in range(2)]
        for session in sessions:
            session.record("main_http_response", Outcome.SUCCESS, evidence={"status": 403})
        a, b = [assess_failure(s.origin, s.records) for s in sessions]
        self.assertEqual(a.fingerprint, b.fingerprint)
        self.assertEqual(a.confidence, "UNKNOWN")
        self.assertEqual(a.recovery, "ACCESS_RECOVERY_REQUIRED")
        self.assertNotIn("secret", str(a.signature))

    def test_refused_socket_is_scoped_to_proxy_evidence(self):
        from tmo.infrastructure.access_forensics.assessment import assess_failure
        session = ForensicSession("c", "a", "r", "https://example.com", SystemPhysicalClock())
        session.record("proxy_tcp_connect", Outcome.FAILURE, error_class="ConnectionRefusedError")
        result = assess_failure(session.origin, session.records)
        self.assertEqual(result.confidence, "CONFIRMED")
        self.assertIn("proxy socket", result.root_cause)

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
