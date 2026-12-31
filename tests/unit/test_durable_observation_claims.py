"""Cross-process observation fencing tests. All workspaces are temporary."""
from datetime import datetime, timedelta, timezone
import multiprocessing
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from uuid import uuid4

from tmo.application.v5_observation import ObservationService
from tmo.application.v5_pipeline import CapturePipeline
from tmo.domain.events import EventEnvelope
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class FixedClock:
    def __init__(self, instant):
        self.instant = instant

    def now_utc(self):
        return self.instant


def _race_operation(root, cid, instant, operation, start, channel):
    """Spawn-safe entry point. The factory never opens a browser or network."""
    try:
        pipeline = CapturePipeline(SQLiteEventStore(Path(root) / "tmo.sqlite3"),
                                   root, FixedClock(instant))
        calls = []
        def no_browser(*args):
            calls.append(1)
            raise RuntimeError("isolated test: physical execution disabled")
        service = ObservationService(pipeline, no_browser)
        channel.send(("ready", None))
        if not start.wait(30):
            raise TimeoutError("start signal")
        try:
            if operation == "cancel":
                pipeline.cancel_observation(cid, operator_confirmed=True)
            else:
                service.dispatch(cid)
            outcome = "ok"
        except ValueError as error:
            if operation != "cancel":
                raise
            outcome = "cancel_rejected: " + str(error)
        channel.send(("result", (outcome, len(calls))))
    except BaseException as error:
        channel.send(("error", type(error).__name__ + ": " + str(error)))
    finally:
        channel.close()


class DurableClaimTests(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.clock = FixedClock(datetime(2030, 1, 1, tzinfo=timezone.utc))
        self.store = SQLiteEventStore(self.root / "tmo.sqlite3")
        self.pipeline = CapturePipeline(self.store, self.root, self.clock)
        self.target = self.clock.instant + timedelta(seconds=150)
        self.cid = self.pipeline.submit("https://example.org/", self.target,
                                        authorize_observation=True, request_reconstruction=False)
        self.clock.instant = self.target
        self.pipeline.poll_schedule()
        self.service = ObservationService(self.pipeline, lambda *_: self.fail("browser launched"))

    def _kinds(self):
        return [e.event_type for e in self.pipeline.events(self.cid)]

    def _race(self, operations):
        ctx = multiprocessing.get_context("spawn")
        start = ctx.Event()
        processes, channels = [], []
        try:
            for operation in operations:
                receiver, sender = ctx.Pipe(duplex=False)
                p = ctx.Process(target=_race_operation, args=(
                    str(self.root), self.cid, self.clock.instant, operation, start, sender))
                p.start()
                sender.close()
                processes.append(p)
                channels.append(receiver)
            for channel in channels:
                self.assertTrue(channel.poll(30), "child startup timed out")
                self.assertEqual(channel.recv(), ("ready", None))
            start.set()
            results = []
            for channel in channels:
                self.assertTrue(channel.poll(45), "child operation timed out")
                kind, result = channel.recv()
                self.assertEqual(kind, "result", result)
                results.append(result)
            for p in processes:
                p.join(10)
                self.assertEqual(p.exitcode, 0)
            return results
        finally:
            start.set()
            for p in processes:
                if p.is_alive():
                    p.terminate()
                p.join(10)
            for channel in channels:
                channel.close()

    def test_competing_processes_get_one_physical_claim(self):
        results = self._race(["dispatch", "dispatch"])
        kinds = self._kinds()
        self.assertEqual(sum(calls for _, calls in results), 1)
        self.assertEqual(kinds.count("V5CaptureClaimed"), 1)
        all_events = [e.envelope for e in self.store.list_events(aggregate_id=self.cid)]
        self.assertEqual(sum(e.event_type == "FactualCaptureFenceClaimed" for e in all_events), 1)
        self.assertNotIn("V5ObservationCompleted", kinds)
        self.assertEqual(self.pipeline.events(self.cid)[0].payload["target_utc"], self.target.isoformat())

    def test_cancel_and_claim_are_mutually_exclusive_across_processes(self):
        results = self._race(["cancel", "dispatch"])
        kinds = self._kinds()
        cancelled = "V5ObservationCancelled" in kinds
        claimed = "V5CaptureClaimed" in kinds
        self.assertNotEqual(cancelled, claimed)
        self.assertEqual(sum(calls for _, calls in results), int(claimed))
        if cancelled:
            self.assertEqual(results[0][0], "ok")
        else:
            self.assertTrue(results[0][0].startswith("cancel_rejected:"))
        self.assertEqual(self.pipeline.events(self.cid)[0].payload["target_utc"], self.target.isoformat())

    def test_cancel_before_dispatch_prevents_claim(self):
        self.pipeline.cancel_observation(self.cid, operator_confirmed=True)
        self.service.dispatch(self.cid, recover=True)
        self.assertNotIn("V5CaptureClaimed", self._kinds())
        self.assertEqual(self.service.fence.inspect(self.cid)["state"], "UNCLAIMED")

    def test_legacy_fence_only_is_uncertain_without_recapture(self):
        # Simulate a record from the old split-commit implementation, not a new claim.
        due = self.service.latest(self.cid, "V5CaptureDue")
        request = self.service.request(self.cid)
        p = request.payload
        fence = EventEnvelope(uuid4(), "FactualCaptureFenceClaimed", self.cid, 1,
            self.clock.instant, {"owner_id": str(uuid4()), "provider_id": "browser",
                "generation": 1, "window_start_utc": p["window_start_utc"],
                "window_end_utc": p["window_end_utc"]},
            self.cid, causation_id=due.event_id, idempotency_key="factual-fence:1")
        self.store.append(fence)
        self.service.dispatch(self.cid, recover=True)
        self.service.dispatch(self.cid, recover=True)
        self.assertIn("V5ObservationUncertain", self._kinds())
        self.assertNotIn("V5ObservationCompleted", self._kinds())
        self.assertEqual(self.service.fence.inspect(self.cid)["state"], "UNCERTAIN")
        self.assertEqual(sum(e.envelope.event_type == "FactualCaptureFenceClaimed"
                             for e in self.store.list_events(aggregate_id=self.cid)), 1)

    def test_pair_rolls_back_if_v5_claim_write_fails(self):
        original = self.store._append_one
        def fail_v5_claim(connection, write, recorded_at):
            if write.envelope.event_type == "V5CaptureClaimed":
                raise OSError("injected transaction failure")
            return original(connection, write, recorded_at)
        with patch.object(self.store, "_append_one", side_effect=fail_v5_claim):
            with self.assertRaises(OSError):
                self.service.dispatch(self.cid)
        self.assertNotIn("V5CaptureClaimed", self._kinds())
        self.assertEqual(self.service.fence.inspect(self.cid)["state"], "UNCLAIMED")
        self.assertFalse(any(e.envelope.event_type == "FactualCaptureFenceClaimed"
                             for e in self.store.list_events(aggregate_id=self.cid)))


if __name__ == "__main__":
    unittest.main()
