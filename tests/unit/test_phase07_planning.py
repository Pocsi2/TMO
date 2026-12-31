import json
from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tmo.application.projection_service import ProjectionService
from tmo.domain.temporal import CaptureRequest, CaptureWindow
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.integration.phase07 import TARGET_URL, plan_requests, preflight


class CountingClock:
    def __init__(self):
        self.instant = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.calls = 0

    def now_utc(self):
        self.calls += 1
        return self.instant


class Phase07PlanningTests(unittest.TestCase):
    def test_single_anchor_and_product_policy(self):
        clock = CountingClock()
        requests = plan_requests(clock)
        self.assertEqual(clock.calls, 1)
        self.assertEqual([int((r.target_utc - clock.instant).total_seconds()) for r in requests], [150, 210])
        self.assertEqual(len({r.request_id for r in requests}), 2)
        for r in requests:
            self.assertEqual(r.accepted_at_utc, clock.instant)
            with self.assertRaises(ValueError):
                CaptureRequest.create(TARGET_URL, clock.instant, r.target_utc)
            with self.assertRaises(FrozenInstanceError):
                r.target_utc = clock.instant

    def test_rejects_invalid_coordinates(self):
        request = plan_requests(CountingClock())[0]
        for changes in ({'original_url': 'https://example.org/'},
                        {'target_utc': request.target_utc + timedelta(seconds=1)},
                        {'accepted_at_utc': datetime(2026, 1, 1)},
                        {'window': CaptureWindow(request.target_utc, request.target_utc)}):
            with self.assertRaises(ValueError):
                replace(request, **changes)

    def test_projection_only_persists_without_observations(self):
        clock = CountingClock()
        requests = plan_requests(clock)
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'events.sqlite3'
            store = SQLiteEventStore(path, clock=clock)
            service = ProjectionService(store, clock=clock)
            for request in requests:
                result = service.commit_request(request, evidence_references=('phase07:projection-only',))
                self.assertEqual(result.projection.target_utc, request.target_utc)
                self.assertTrue(service.commit_request(request, evidence_references=('phase07:projection-only',)).reused_existing_commit)
            reopened = SQLiteEventStore(path, clock=clock)
            self.assertEqual(len(reopened.list_events()), 6)
            for request in requests:
                artifact = reopened.get_projection_for_request(str(request.request_id))
                self.assertEqual(artifact.target_utc, request.target_utc)
                self.assertEqual(len(artifact.logical_digest), 64)

    def test_preflight_blocks_live_and_rejects_changed_configuration(self):
        config = {'integration_id': 'TIMEANDDATE_RECONCILIATION_E2E', 'target_url': TARGET_URL,
                  'reference': 'visible UTC clock', 'capture_offsets_seconds': [150, 210],
                  'authorization_reference': None, 'live_execution_enabled': False}
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'config.json'
            path.write_text(json.dumps(config), encoding='utf-8')
            self.assertEqual(preflight(path)['status'], 'BLOCKED')
            for changes in ({'live_execution_enabled': True}, {'target_url': 'https://example.org/'},
                            {'capture_offsets_seconds': [150, 211]}):
                path.write_text(json.dumps({**config, **changes}), encoding='utf-8')
                with self.assertRaises(ValueError):
                    preflight(path)
