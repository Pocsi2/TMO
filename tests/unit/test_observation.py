from __future__ import annotations

import hashlib
import unittest
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from tmo.domain.observation import ObservationArtifact
from tmo.infrastructure.egress_proxy import BrowserRequestGuard, EgressDenied, PinnedEgressProxy
from tmo.infrastructure.media_store import MediaStore


class EgressPolicyTests(unittest.TestCase):
    def test_rejects_private_and_mixed_dns_answers(self) -> None:
        for answers in (("127.0.0.1",), ("8.8.8.8", "10.0.0.1"), ("::ffff:192.168.1.2",)):
            with self.subTest(answers=answers), self.assertRaises(EgressDenied):
                PinnedEgressProxy.require_public(answers)

    def test_normalizes_public_ipv4_mapped_ipv6(self) -> None:
        self.assertEqual(PinnedEgressProxy.require_public(("::ffff:8.8.8.8",)), ("8.8.8.8",))

    def test_rejects_unsafe_schemes_credentials_and_ports(self) -> None:
        for url in ("file:///C:/secret", "http://u:p@example.com/", "https://example.com:8443/", "http://localhost/"):
            with self.subTest(url=url), self.assertRaises(EgressDenied):
                BrowserRequestGuard.validate_url(url)

    def test_accepts_public_http_and_https_origins(self) -> None:
        BrowserRequestGuard.validate_url("https://example.com/page")
        BrowserRequestGuard.validate_url("http://example.com:80/page")


class MediaStoreTests(unittest.TestCase):
    def test_atomic_store_and_readback_hash(self) -> None:
        content = b"not a fabricated observation; storage test bytes"
        root = Path(__file__).resolve().parents[2] / "work" / "phase05-media-store-test"
        request_id, attempt_id = f"request-{uuid4()}", f"attempt-{uuid4()}"
        path, size, digest = MediaStore(root).store(request_id, attempt_id, content)
        self.assertEqual(path.read_bytes(), content)
        self.assertEqual(size, len(content))
        self.assertEqual(digest, hashlib.sha256(content).hexdigest())
        with self.assertRaises(FileExistsError):
            MediaStore(root).store(request_id, attempt_id, b"replacement bytes")
        self.assertEqual(path.read_bytes(), content)

    def test_observation_artifact_requires_positive_dimensions_and_hash(self) -> None:
        with self.assertRaises(ValueError):
            ObservationArtifact(uuid4(), "request", "attempt", "https://example.com", "https://example.com",
                datetime.now(timezone.utc), datetime.now(timezone.utc), datetime.now(timezone.utc),
                "Chromium", 0, 800, 1280, 800, "PNG", 10,
                hashlib.sha256(b"x").hexdigest(), "media.png")


class BrowserRouteTests(unittest.IsolatedAsyncioTestCase):
    async def test_unsafe_subresource_and_redirect_destination_routes_are_aborted(self) -> None:
        class Request:
            def __init__(self, url):
                self.url = url

        class Route:
            def __init__(self, url):
                self.request = Request(url)
                self.action = None

            async def abort(self, reason):
                self.action = ("abort", reason)

            async def continue_(self):
                self.action = ("continue", None)

        guard = BrowserRequestGuard()
        for url in ("file:///C:/Windows/win.ini", "http://127.0.0.1/redirect-target"):
            route = Route(url)
            await guard.handle(route)
            self.assertEqual(route.action, ("abort", "blockedbyclient"), url)


if __name__ == "__main__":
    unittest.main()
