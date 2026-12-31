import json
import struct
import unittest
import zlib
from datetime import datetime, timedelta, timezone

from tmo.application.evidence_validation import validate_evidence
from tmo.domain.evidence_types import profile, satisfies
from tmo.domain.provider_contracts import ObservationType as Kind, ProviderEvidence


def png():
    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\x00\xff\x00\x00")) + chunk(b"IEND", b""))


def evidence(kind):
    return ProviderEvidence("capture", "provider", "1", kind, datetime.now(timezone.utc),
                            "permit", "artifact", "a" * 64, "manifest")


class EvidenceTypeTests(unittest.TestCase):
    def test_compatibility_matrix_has_no_implicit_conversions(self):
        for required in Kind:
            for actual in Kind:
                with self.subTest(required=required, actual=actual):
                    self.assertEqual(satisfies(required, actual), required == actual and required != Kind.UNAVAILABLE)
        self.assertTrue(profile(Kind.SEARCH_DISCOVERY).discovery_only)
        self.assertFalse(profile(Kind.SEARCH_DISCOVERY).screenshot)
        self.assertTrue(profile(Kind.BROWSER_SCREENSHOT).automated_browser)
        self.assertFalse(profile(Kind.MANUAL_SCREENSHOT).automated_browser)
        self.assertFalse(satisfies("BROWSER_SCREENSHOT", Kind.BROWSER_SCREENSHOT))

    def test_screenshot_requires_image_and_matching_provenance(self):
        item = evidence(Kind.BROWSER_SCREENSHOT)
        nav = (item.observed_at_utc - timedelta(seconds=1)).isoformat()
        manifest = {"format": "PNG", "image_dimensions": [1, 1], "browser_version": "fixture",
                    "viewport": [1, 1], "navigation_started_at_utc": nav, "navigation_finished_at_utc": nav,
                    "final_url": "https://example.org/", "main_document_status": 200, "attempt_id": "attempt"}
        validate_evidence(Kind.BROWSER_SCREENSHOT, item, manifest, png())
        for content, metadata in ((b"<html>error</html>", manifest), (png(), {**manifest, "main_document_status": 403}),
                                  (png(), {**manifest, "image_dimensions": [2, 2]})):
            with self.assertRaises(ValueError):
                validate_evidence(Kind.BROWSER_SCREENSHOT, item, metadata, content)
        with self.assertRaises(ValueError):
            validate_evidence(Kind.BROWSER_SCREENSHOT, evidence(Kind.MANUAL_SCREENSHOT), manifest, png())

    def test_manual_requires_operator_and_discovery_cannot_be_factual(self):
        manual = {"format": "PNG", "image_dimensions": [1, 1], "origin": "manual_submission",
                  "operator_id": "operator", "declaration": "captured"}
        validate_evidence(Kind.MANUAL_SCREENSHOT, evidence(Kind.MANUAL_SCREENSHOT), manual, png())
        with self.assertRaises(ValueError):
            validate_evidence(Kind.MANUAL_SCREENSHOT, evidence(Kind.MANUAL_SCREENSHOT), {}, png())
        results = [{"url": "https://example.org/"}]
        discovery = {"discovery_only": True, "query": "clock", "search_provider": "fixture",
                     "search_endpoint": "https://example.org/search", "results": results}
        content = json.dumps(results).encode()
        validate_evidence(Kind.SEARCH_DISCOVERY, evidence(Kind.SEARCH_DISCOVERY), discovery, content)
        with self.assertRaises(ValueError):
            validate_evidence(Kind.HTTP_DOCUMENT, evidence(Kind.SEARCH_DISCOVERY), discovery, content)

    def test_http_and_api_require_distinct_provenance(self):
        http = {"method": "GET", "status": 200, "final_url": "https://example.org/"}
        validate_evidence(Kind.HTTP_DOCUMENT, evidence(Kind.HTTP_DOCUMENT), http, b"document")
        with self.assertRaises(ValueError):
            validate_evidence(Kind.HTTP_DOCUMENT, evidence(Kind.HTTP_DOCUMENT), {**http, "status": 403}, b"error")
        api = {"api_identity": "fixture", "api_version": "1", "api_endpoint": "https://example.org/api",
               "representation": "validated_and_sanitized"}
        validate_evidence(Kind.STRUCTURED_API_OBSERVATION, evidence(Kind.STRUCTURED_API_OBSERVATION), api, b'{"value":1}')
        with self.assertRaises(ValueError):
            validate_evidence(Kind.STRUCTURED_API_OBSERVATION, evidence(Kind.STRUCTURED_API_OBSERVATION), http, b"{}")
