"""Wall-clock conversion and rendering dependency policy tests."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo
import unittest

from tmo.domain.local_time import resolve_local_target
from tmo.infrastructure.render_dependencies import classify_resource


class LocalTimeTests(unittest.TestCase):
    def test_local_horizons_and_utc_equivalence(self):
        zone = timezone(timedelta(hours=-6))
        now = datetime(2026, 12, 28, 22, 41, tzinfo=timezone.utc)
        for delta in (timedelta(minutes=3), timedelta(minutes=10), timedelta(days=1)):
            local = (now+delta).astimezone(zone).replace(tzinfo=None)
            utc, provenance = resolve_local_target(local.isoformat(), now, zone)
            self.assertEqual(utc, now+delta)
            self.assertEqual(datetime.fromisoformat(provenance["local_datetime"]), utc)
            explicit, _ = resolve_local_target(utc.isoformat(), now)
            self.assertEqual(explicit, utc)

    def test_past_and_beyond_seven_days_rejected(self):
        now = datetime(2026, 12, 28, 22, 41, tzinfo=timezone.utc)
        for delta in (timedelta(seconds=-1), timedelta(days=7, seconds=1)):
            with self.assertRaises(ValueError):
                resolve_local_target((now+delta).isoformat(), now)

    def test_dst_rules_and_ambiguous_or_nonexistent_wall_time(self):
        zone = ZoneInfo("America/New_York")
        now = datetime(2026, 3, 7, 12, tzinfo=timezone.utc)
        before, _ = resolve_local_target("2026-03-08T01:30:00", now, zone)
        after, _ = resolve_local_target("2026-03-08T03:30:00", now, zone)
        self.assertEqual(after-before, timedelta(hours=1))
        with self.assertRaises(ValueError):
            resolve_local_target("2026-03-08T02:30:00", now, zone)
        with self.assertRaises(ValueError):
            resolve_local_target("2026-11-01T01:30:00", datetime(2026, 10, 30, tzinfo=timezone.utc), zone)

    def test_machine_local_rules(self):
        now = datetime.now(timezone.utc)
        expected = (now+timedelta(minutes=3)).replace(microsecond=0)
        wall = expected.astimezone().replace(tzinfo=None)
        utc, metadata = resolve_local_target(wall.isoformat(), now)
        self.assertEqual(utc, expected)
        self.assertTrue(metadata["timezone"])


class DependencyTests(unittest.TestCase):
    def test_viewport_evidence_controls_failure(self):
        def classify(kind, evidence, rendered=True, url="https://example.org/item", main=False):
            return classify_resource({"url":url, "resource_type":kind, "failed":True, "main":main},
                                     evidence, rendered)["importance"]
        self.assertEqual(classify("document", {}, main=True), "CRITICAL")
        self.assertEqual(classify("image", {"visible":True,"editorial":True}), "CRITICAL")
        self.assertEqual(classify("image", {"visible":True,"editorial":True,"fallback":True}), "DEGRADABLE")
        self.assertEqual(classify("image", {"visible":False,"editorial":True}), "DEGRADABLE")
        self.assertEqual(classify("image", {"visible":True,"advertising":True}), "NON_BLOCKING")
        self.assertEqual(classify("script", {}, url="https://example.org/analytics.js"), "NON_BLOCKING")
        self.assertEqual(classify("font", {}), "DEGRADABLE")
        self.assertEqual(classify("stylesheet", {"layout":True}), "CRITICAL")
        self.assertEqual(classify("stylesheet", {"font_stylesheet":True}), "DEGRADABLE")
        self.assertEqual(classify("stylesheet", {}, rendered=False), "CRITICAL")
        self.assertEqual(classify("script", {"essential":True}), "CRITICAL")
        self.assertEqual(classify("script", {}, rendered=True), "DEGRADABLE")

    def test_scoped_browser_authorizes_same_origin_query_only(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from tmo.application.v5_pipeline import CapturePipeline
        from tmo.application.v5_observation import ObservationService
        from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
        from tmo.domain.provider_contracts import ObservationType, AuthorizationState
        with TemporaryDirectory() as directory:
            root = Path(directory)
            pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
            browser = ObservationService(pipeline).browser("fixture", {"url":"https://example.org/"})
            kind = ObservationType.BROWSER_SCREENSHOT
            self.assertEqual(browser.authorize("https://example.org/image?width=100", kind).state, AuthorizationState.VERIFIED)
            for url in ("https://other.org/image?width=100", "https://user@example.org/image", "http://example.org/image"):
                self.assertEqual(browser.authorize(url, kind).state, AuthorizationState.UNKNOWN)
