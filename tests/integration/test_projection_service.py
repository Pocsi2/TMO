from __future__ import annotations

import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from tmo.application.projection_service import ProjectionService
from tmo.domain.clocks import PhysicalClock
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict, SQLiteEventStore


UTC = timezone.utc
T0 = datetime(2026, 5, 2, 12, tzinfo=UTC)
ROOT = Path(__file__).resolve().parents[2]


class FixedPhysicalClock:
    def __init__(self, instant: datetime) -> None:
        self.instant = instant
        self.calls = 0

    def now_utc(self) -> datetime:
        self.calls += 1
        return self.instant


class BarrierPhysicalClock:
    """Test clock that makes two projection requests race after initial lookup."""

    def __init__(self, instant: datetime) -> None:
        self.instant = instant
        self.barrier = threading.Barrier(2)
        self._lock = threading.Lock()
        self.calls = 0

    def now_utc(self) -> datetime:
        with self._lock:
            self.calls += 1
            should_wait = self.calls <= 2
        if should_wait:
            self.barrier.wait(timeout=5)
        return self.instant


class ProjectionServiceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.directory = ROOT / "work" / "phase03-tests" / f"projection-{uuid4()}"
        self.directory.mkdir(parents=True)
        self.clock: PhysicalClock = FixedPhysicalClock(T0 + timedelta(seconds=1))
        self.database_path = self.directory / "tmo.sqlite3"
        self.store = SQLiteEventStore(self.database_path, self.clock)
        self.service = ProjectionService(self.store, clock=self.clock)

    def tearDown(self) -> None:
        for child in self.directory.iterdir():
            child.unlink()
        self.directory.rmdir()

    def make_request(self, *, request_id=None, target_days: int = 2) -> CaptureRequest:
        return CaptureRequest.create(
            "https://example.test/", T0, T0 + timedelta(days=target_days),
            request_id=request_id or uuid4(),
        )

    def test_commit_generates_and_persists_unobserved_projection_atomically(self) -> None:
        request = self.make_request()
        result = self.service.commit_request(request, evidence_references=("user-evidence:1",))
        self.assertFalse(result.reused_existing_commit)
        self.assertEqual([item.envelope.event_type for item in result.events], [
            "CaptureRequested", "CaptureScheduled", "ProjectionGenerated"
        ])
        self.assertEqual(len(self.store.list_events()), 3)
        self.assertEqual(self.store.get_projection_for_request(str(request.request_id)), result.projection)
        self.assertEqual(result.projection.status, "PROJECTED")
        self.assertEqual(result.projection.evidence_references, ("user-evidence:1",))
        self.assertTrue(result.projection.to_payload()["unobserved"])
        self.assertEqual(result.events[2].causal_predecessors, tuple(sorted((
            result.events[0].envelope.event_id, result.events[1].envelope.event_id
        ), key=str)))
        reopened = SQLiteEventStore(self.database_path, self.clock)
        self.assertEqual(reopened.get_projection_for_request(str(request.request_id)), result.projection)

    def test_uncertain_retry_returns_same_committed_projection_without_duplicates(self) -> None:
        request = self.make_request()
        first = self.service.commit_request(request)
        calls_after_first = self.clock.calls
        second = self.service.commit_request(request)
        self.assertTrue(second.reused_existing_commit)
        self.assertEqual(second.projection, first.projection)
        self.assertEqual(second.events, first.events)
        self.assertEqual(self.clock.calls, calls_after_first)
        self.assertEqual(len(self.store.list_events()), 3)

    def test_reusing_request_id_with_changed_inputs_or_evidence_is_rejected(self) -> None:
        request = self.make_request()
        self.service.commit_request(request, evidence_references=("evidence:a",))
        with self.assertRaises(IdempotencyConflict):
            self.service.commit_request(request, evidence_references=("evidence:b",))
        changed = self.make_request(request_id=request.request_id, target_days=3)
        with self.assertRaises(IdempotencyConflict):
            self.service.commit_request(changed, evidence_references=("evidence:a",))
        self.assertEqual(len(self.store.list_events()), 3)

    def test_concurrent_retry_returns_one_atomic_projection(self) -> None:
        request = self.make_request()
        racing_service = ProjectionService(self.store, clock=BarrierPhysicalClock(T0 + timedelta(seconds=1)))
        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [executor.submit(racing_service.commit_request, request) for _ in range(2)]
            results = [future.result(timeout=10) for future in futures]
        self.assertEqual(results[0].projection, results[1].projection)
        self.assertEqual(len(self.store.list_events()), 3)
        self.assertEqual(sum(result.reused_existing_commit for result in results), 1)


if __name__ == "__main__":
    unittest.main()

