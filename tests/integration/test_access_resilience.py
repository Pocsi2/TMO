import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from tmo.application.capture import CaptureWorker, CaptureRetryPolicy, FactualCaptureWorkflow, CaptureFailed
from tmo.infrastructure.access_resilience import AccessFailure
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.domain.temporal import CaptureWindow
from integration.test_playwright_capture import _seed_scheduled_request


class AccessWorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_authorized_api_recovery_persists_without_response_secrets(self):
        from tmo.infrastructure.access_resilience.authorized import AuthorizedAPI
        class Denied:
            viewport = (1280, 800)
            async def capture(self, request_id, attempt_id, url, window, on_started):
                await on_started(datetime.now(timezone.utc))
                raise AccessFailure(403, url)
        now = datetime.now(timezone.utc)
        request_id = str(uuid4())
        path = Path(__file__).resolve().parents[2] / "work" / f"api-recovery-{uuid4()}.sqlite"
        store = SQLiteEventStore(path)
        _seed_scheduled_request(store, request_id, "https://example.com/page",
                                CaptureWindow(now-timedelta(seconds=10), now+timedelta(seconds=30)))
        workflow = FactualCaptureWorkflow(CaptureWorker(Denied()), store)
        with self.assertRaises(AccessFailure):
            await workflow.capture_when_due(request_id, str(uuid4()))
        provider = AuthorizedAPI("https://example.com", "https://api.example.com/data", "owner-1",
                                 lambda endpoint: {"private": "secret-response"})
        self.assertEqual(workflow.run_authorized_api_recovery(request_id, provider)["private"], "secret-response")
        events = [e.envelope for e in SQLiteEventStore(path).list_events() if e.envelope.aggregate_id == request_id]
        self.assertIn("AccessRecoveryCompleted", [e.event_type for e in events])
        self.assertNotIn("secret-response", str([dict(e.payload) for e in events]))
        self.assertNotIn("CaptureCompleted", [e.event_type for e in events])

    async def test_host_reservation_serializes_workers_and_survives_reopen(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from tmo.domain.clocks import SystemPhysicalClock
        from tmo.infrastructure.access_resilience.admission import HostAdmission

        path = Path(__file__).resolve().parents[2] / "work" / f"admission-{uuid4()}.sqlite"
        clock = SystemPhysicalClock()
        store = SQLiteEventStore(path)
        barrier = Barrier(2)
        end = clock.now_utc() + timedelta(seconds=30)
        def reserve(index):
            barrier.wait()
            return HostAdmission(store, clock, default_interval=0).reserve(
                str(index), str(index), "https://example.com", end)
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(reserve, range(2)))
        self.assertEqual(sum(token is not None for token, _ in results), 1)
        winner = next(i for i, (token, _) in enumerate(results) if token)
        admission = HostAdmission(SQLiteEventStore(path), clock, default_interval=0)
        admission.release(str(winner), str(winner), "https://example.com", results[winner][0])
        self.assertIsNotNone(admission.reserve("next", "next", "https://example.com", end)[0])

    async def test_denial_persists_and_requires_authorization(self):
        class DeniedCapture:
            viewport = (1280, 800)
            calls = 0
            async def capture(self, request_id, attempt_id, url, window, on_started):
                self.calls += 1
                await on_started(datetime.now(timezone.utc))
                raise AccessFailure(403, url)

        now = datetime.now(timezone.utc)
        request_id = str(uuid4())
        path = Path(__file__).resolve().parents[2] / "work" / f"access-test-{uuid4()}.sqlite"
        store = SQLiteEventStore(path)
        _seed_scheduled_request(store, request_id, "https://example.com/?secret=abc",
                                CaptureWindow(now-timedelta(seconds=10), now+timedelta(seconds=30)))
        capture = DeniedCapture()
        workflow = FactualCaptureWorkflow(CaptureWorker(capture), store)
        with self.assertRaises(AccessFailure):
            await workflow.capture_with_retries(request_id, CaptureRetryPolicy(max_attempts=3))
        self.assertEqual(capture.calls, 1)
        reopened = FactualCaptureWorkflow(CaptureWorker(capture), SQLiteEventStore(path))
        with self.assertRaisesRegex(CaptureFailed, "authorization"):
            await reopened.capture_when_due(request_id, str(uuid4()))
        reopened.authorize_access_recovery(request_id, "operator-123")
        with self.assertRaises(AccessFailure):
            await reopened.capture_when_due(request_id, str(uuid4()))
        self.assertEqual(capture.calls, 2)
        events = [e.envelope for e in store.list_events() if e.envelope.aggregate_id == request_id]
        diagnostics = [e for e in events if e.event_type == "AccessFailureClassified"]
        assessments = [e for e in events if e.event_type == "RootCauseAssessmentRecorded"]
        self.assertEqual(len(assessments), 2)
        self.assertTrue(all(e.payload["confidence"] == "UNKNOWN" for e in assessments))
        self.assertEqual(len(diagnostics), 2)
        self.assertNotIn("secret", str([dict(e.payload) for e in diagnostics]))
        self.assertNotIn("CaptureRetryScheduled", [e.event_type for e in events])


class ApiAuthorizationScopeTests(unittest.IsolatedAsyncioTestCase):
    async def test_api_recovery_never_clears_browser_denial(self):
        from tmo.infrastructure.access_resilience.authorized import AuthorizedAPI
        for fail in (False, True):
            with self.subTest(api_fails=fail):
                class Denied:
                    viewport = (1280, 800)
                    calls = 0
                    async def capture(self, request_id, attempt_id, url, window, on_started):
                        self.calls += 1
                        await on_started(datetime.now(timezone.utc))
                        raise AccessFailure(403, url)
                def fetch(endpoint):
                    if fail:
                        raise OSError("controlled API failure")
                    return {"ok": True}
                now = datetime.now(timezone.utc)
                rid = str(uuid4())
                path = Path(__file__).resolve().parents[2] / "work" / f"api-scope-{uuid4()}.sqlite"
                store = SQLiteEventStore(path)
                _seed_scheduled_request(store, rid, "https://example.com/page",
                                        CaptureWindow(now-timedelta(seconds=10), now+timedelta(seconds=30)))
                denied = Denied()
                workflow = FactualCaptureWorkflow(CaptureWorker(denied), store)
                with self.assertRaises(AccessFailure):
                    await workflow.capture_when_due(rid, str(uuid4()))
                provider = AuthorizedAPI("https://example.com", "https://api.example.com/data", "api-only", fetch)
                if fail:
                    with self.assertRaises(OSError):
                        workflow.run_authorized_api_recovery(rid, provider)
                else:
                    self.assertEqual(workflow.run_authorized_api_recovery(rid, provider), {"ok": True})
                reopened = FactualCaptureWorkflow(CaptureWorker(denied), SQLiteEventStore(path))
                with self.assertRaisesRegex(CaptureFailed, "authorization"):
                    await reopened.capture_when_due(rid, str(uuid4()))
                self.assertEqual(denied.calls, 1)
                reopened.authorize_access_recovery(rid, "browser-operator")
                with self.assertRaises(AccessFailure):
                    await reopened.capture_when_due(rid, str(uuid4()))
                self.assertEqual(denied.calls, 2)
