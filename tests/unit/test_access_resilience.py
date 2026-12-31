import unittest
from tmo.infrastructure.access_resilience.authorized import AuthorizedAPI, AuthorizedSession
from tmo.infrastructure.access_resilience import classify, RetryPolicy, CircuitBreaker, AccessFailure, safe_endpoint


class AccessPolicyTests(unittest.TestCase):
    def test_retry_after_date_and_header_redaction(self):
        from datetime import datetime, timezone
        from tmo.infrastructure.access_resilience import retry_after_seconds, filtered_headers
        now = datetime(2026, 12, 27, 8, 0, tzinfo=timezone.utc)
        self.assertEqual(retry_after_seconds("Sun, 27 Dec 2026 08:00:30 GMT", now), "30")
        self.assertEqual(filtered_headers({"Set-Cookie": "secret", "Authorization": "secret",
                                           "X-Request-ID": "req-123"}), {"x-request-id": "req-123"})

    def test_authorized_recovery_is_origin_scoped(self):
        state = {"cookies": [{"domain": "example.com", "name": "test", "value": "secret"}], "origins": []}
        session = AuthorizedSession("https://example.com", "operator-1", lambda: state)
        self.assertEqual(session.state_for("https://example.com/page"), state)
        with self.assertRaises(PermissionError):
            session.state_for("https://other.example/page")
        state["cookies"][0]["domain"] = ".example.com"
        with self.assertRaises(PermissionError):
            session.state_for("https://example.com/page")
        api = AuthorizedAPI("https://example.com", "https://api.example.com/data", "operator-1", lambda url: url)
        self.assertEqual(api.execute("https://example.com/page"), "https://api.example.com/data")
        with self.assertRaises(PermissionError):
            api.execute("https://other.example/page")
    def test_statuses_and_no_automatic_denial_retry(self):
        for status in (401, 403, 404, 409):
            result = classify(status)
            self.assertFalse(result.transient)
            self.assertIsNone(RetryPolicy().delay(result, 1, 0))
        for status in (408, 429, 500, 503):
            self.assertTrue(classify(status).transient)
        self.assertEqual(classify(200).state, "ACCESS_GRANTED")
        self.assertEqual(classify(302).state, "ACCESS_PENDING")

    def test_retry_bounds_and_retry_after(self):
        policy = RetryPolicy(max_attempts=3)
        self.assertEqual(policy.delay(classify(429), 1, 0, 8, jitter=lambda a,b: 0), 8)
        self.assertIsNone(policy.delay(classify(429), 3, 0))
        self.assertIsNone(policy.delay(classify(429), 1, 0, 90))
        self.assertIsNone(policy.delay(classify(503), 1, 60))

    def test_denial_breaker_requires_authorization(self):
        breaker = CircuitBreaker()
        breaker.record(classify(403))
        self.assertTrue(breaker.open)
        with self.assertRaises(ValueError):
            breaker.authorize_recovery("")
        breaker.authorize_recovery("operator-123")
        self.assertFalse(breaker.open)

    def test_diagnostics_remove_credentials_and_query(self):
        failure = AccessFailure(403, "https://user:secret@example.com/path?token=secret",
                                redirects=("https://example.org/?token=secret",))
        self.assertEqual(failure.endpoint, "https://example.com")
        self.assertNotIn("secret", str(failure))
        self.assertEqual(failure.redirects, ("https://example.org",))

    def test_network_classification(self):
        for category in ("DNS", "CONNECTION_RESET", "CONNECTION_TIMEOUT", "NAVIGATION_TIMEOUT"):
            self.assertTrue(classify(failure=category).transient)
        for category in ("TLS", "CERTIFICATE", "BROWSER_INITIALIZATION", "BROWSER_TERMINATED"):
            self.assertFalse(classify(failure=category).transient)
