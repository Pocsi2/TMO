from dataclasses import replace
from datetime import datetime, timezone
from uuid import uuid4
import unittest

from tmo.domain.observation_result import ObservationResult, ResultStatus
from tmo.domain.provider_contracts import ObservationType as Kind


class ObservationResultTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime.now(timezone.utc)
        self.result = ObservationResult(uuid4(), "capture", uuid4(), self.now, Kind.HTTP_DOCUMENT,
            ResultStatus.OBSERVED, "https://example.org/", "http", "1", "https://example.org/",
            self.now, 200, "text/html", "blob", "a" * 64, 5, "manifest", "permit")

    def test_roundtrip_and_discovery_status(self):
        self.assertEqual(ObservationResult.from_payload(self.result.to_payload()), self.result)
        with self.assertRaises(ValueError):
            replace(self.result, observation_type=Kind.SEARCH_DISCOVERY)
        discovered = replace(self.result, observation_type=Kind.SEARCH_DISCOVERY, result_status=ResultStatus.DISCOVERED)
        self.assertEqual(ObservationResult.from_payload(discovered.to_payload()), discovered)

    def test_unavailable_has_no_factual_evidence(self):
        unavailable = ObservationResult(uuid4(), "capture", uuid4(), self.now, Kind.UNAVAILABLE,
            ResultStatus.UNAVAILABLE, "https://example.org/", response_status=403, failure_reason="ACCESS_DENIED")
        for changes in ({"observed_at_utc": self.now}, {"artifact_reference": "blob"},
                        {"final_url": "https://example.org/"}, {"failure_reason": None}):
            with self.assertRaises(ValueError):
                replace(unavailable, **changes)

    def test_observed_requires_complete_metadata(self):
        for changes in ({"artifact_sha256": "bad"}, {"artifact_size": 0}, {"authorization_reference": None},
                        {"observed_at_utc": datetime(2026, 1, 1)}, {"response_status": 999}):
            with self.assertRaises(ValueError):
                replace(self.result, **changes)
