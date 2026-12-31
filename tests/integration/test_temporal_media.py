"""Phase 1 temporal media domain and transactional persistence acceptance."""
from contextlib import closing
from dataclasses import replace, FrozenInstanceError
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import tempfile
import unittest
from uuid import uuid4

from tmo.domain.temporal_media import (TemporalMediaComposition, MediaNode, MediaDependency,
    MediaReference, TemporalReference, DependencyState as D, CompositionState as S)
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore, CompositionConflict

T0 = datetime(2026, 4, 10, 12, tzinfo=timezone.utc)


class Clock:
    def now_utc(self):
        return T0 + timedelta(days=4)


def composition():
    return TemporalMediaComposition(uuid4(), uuid4(), 1, None, uuid4(), "https://example.org/",
        T0, T0 + timedelta(days=3), T0, T0 + timedelta(days=3), None, S.PROJECTED,
        (MediaNode(uuid4(), D.PENDING),), ())


class TemporalMediaTests(unittest.TestCase):
    def test_round_trip_and_immutable_intent(self):
        original = composition()
        self.assertEqual(TemporalMediaComposition.deserialize(original.serialize()), original)
        self.assertEqual(len(original.digest), 64)
        with self.assertRaises(FrozenInstanceError):
            original.target_utc = T0
        with self.assertRaises(ValueError):
            replace(original, target_utc=T0)
        with self.assertRaises(ValueError):
            replace(original, created_at_utc=T0.replace(tzinfo=None))

    def test_dag_validation_and_stable_order(self):
        original = composition()
        a, b = original.nodes[0], MediaNode(uuid4(), D.PENDING)
        edge = MediaDependency(a.node_id, b.node_id)
        graph = replace(original, nodes=(b, a), dependencies=(edge,))
        self.assertEqual(graph.topological_order(), (a.node_id, b.node_id))
        self.assertEqual(TemporalMediaComposition.deserialize(graph.serialize()).digest, graph.digest)
        for edges in ((edge, edge), (edge, MediaDependency(b.node_id, a.node_id)),
                      (MediaDependency(uuid4(), b.node_id),)):
            with self.assertRaises(ValueError):
                replace(graph, dependencies=edges)
        with self.assertRaises(ValueError):
            replace(graph, nodes=(a, a))

    def test_observed_requires_real_reference_metadata(self):
        with self.assertRaises(ValueError):
            MediaNode(uuid4(), D.OBSERVED)
        reference = MediaReference(uuid4(), "media/item.png", "a" * 64, "capture:1")
        with self.assertRaises(ValueError):
            MediaNode(uuid4(), D.OBSERVED, reference)
        observed = replace(reference, observed_at_utc=T0 + timedelta(days=3))
        self.assertEqual(MediaNode(uuid4(), D.OBSERVED, observed).reference, observed)
        with self.assertRaises(ValueError):
            MediaNode(uuid4(), D.PENDING, observed)
        with self.assertRaises(ValueError):
            replace(reference, sha256="invalid")

    def test_persistence_lineage_restart_and_idempotency(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            events = SQLiteEventStore(path, Clock())
            store = SQLiteCompositionStore(events, Clock())
            first = composition()
            store.save(first)
            store.save(first)
            second = replace(first, version_id=uuid4(), version=2, parent_version_id=first.version_id,
                             created_at_utc=T0 + timedelta(days=3))
            store.save(second)
            reopened = SQLiteCompositionStore(SQLiteEventStore(path, Clock()), Clock())
            self.assertEqual(reopened.versions(first.composition_id), (first, second))
            history = events.list_events()
            self.assertEqual(len(history), 2)
            self.assertEqual(history[1].causal_predecessors, (history[0].envelope.event_id,))
            self.assertEqual(history[1].envelope.payload["sha256"], second.digest)

    def test_reject_conflicts_without_partial_events(self):
        with tempfile.TemporaryDirectory() as folder:
            events = SQLiteEventStore(Path(folder) / "test.sqlite3", Clock())
            store = SQLiteCompositionStore(events, Clock())
            first = composition()
            store.save(first)
            for bad in (replace(first, source_url="https://other.org/"),
                        replace(first, version_id=uuid4(), version=2, parent_version_id=uuid4()),
                        replace(first, version_id=uuid4(), version=2, parent_version_id=first.version_id,
                                target_utc=T0 + timedelta(days=4)),
                        replace(first, version_id=uuid4(), version=3, parent_version_id=first.version_id)):
                with self.assertRaises(CompositionConflict):
                    store.save(bad)
            self.assertEqual(len(events.list_events()), 1)
            self.assertEqual(store.versions(first.composition_id), (first,))

    def test_detect_corrupted_document(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "test.sqlite3"
            store = SQLiteCompositionStore(SQLiteEventStore(path, Clock()), Clock())
            first = composition()
            store.save(first)
            with closing(sqlite3.connect(path)) as db:
                db.execute("UPDATE temporal_media_versions SET sha256 = ?", ("0" * 64,))
                db.commit()
            with self.assertRaises(CompositionConflict):
                store.versions(first.composition_id)

    def test_bitemporal_query_respects_recording_and_valid_time(self):
        with tempfile.TemporaryDirectory() as folder:
            clock = Clock()
            events = SQLiteEventStore(Path(folder) / "test.sqlite3", clock)
            store = SQLiteCompositionStore(events, clock)
            first = composition()
            store.save(first)
            second = replace(first, version_id=uuid4(), version=2, parent_version_id=first.version_id,
                             created_at_utc=T0 + timedelta(days=4))
            store.save(second)
            target = first.target_utc
            self.assertIsNone(store.at(first.composition_id, TemporalReference(target, T0)))
            self.assertIsNone(store.at(first.composition_id, TemporalReference(target - timedelta(seconds=1), clock.now_utc())))
            self.assertEqual(store.at(first.composition_id, TemporalReference(target, clock.now_utc())), second)
            self.assertEqual(len(events.list_events()), 2)

    def test_future_observation_cannot_enter_an_earlier_version(self):
        first = composition()
        reference = MediaReference(uuid4(), "media/a.png", "a" * 64, "capture:1", first.target_utc)
        with self.assertRaises(ValueError):
            replace(first, nodes=(MediaNode(uuid4(), D.OBSERVED, reference),))

    def test_reconciliation_requires_evidence_and_latest_parent(self):
        from tmo.domain.temporal_media import CompositionReconciliation, ObservationReference
        first = composition()
        with self.assertRaises(ValueError):
            replace(first, version_id=uuid4(), version=2, parent_version_id=first.version_id, state=S.RECONCILED)
        second_id = uuid4()
        observation = ObservationReference(uuid4(), first.target_utc, "a" * 64)
        binding = CompositionReconciliation(first.version_id, second_id, observation)
        reference = MediaReference(uuid4(), "media/a.png", "a" * 64, "capture:" + str(observation.observation_id), first.target_utc)
        second = replace(first, version_id=second_id, version=2, parent_version_id=first.version_id,
                         created_at_utc=first.target_utc, state=S.RECONCILED,
                         nodes=(MediaNode(uuid4(), D.OBSERVED, reference),), reconciliation=binding)
        self.assertEqual(TemporalMediaComposition.deserialize(second.serialize()), second)
        with self.assertRaises(ValueError):
            replace(second, nodes=first.nodes)
        with tempfile.TemporaryDirectory() as folder:
            store = SQLiteCompositionStore(SQLiteEventStore(Path(folder) / "test.sqlite3", Clock()), Clock())
            store.save(first)
            with self.assertRaises(CompositionConflict):
                store.save(second)
            from tmo.domain.events import EventEnvelope, MediaMetadata
            from tmo.domain.observation import ObservationArtifact
            events = store.store
            observed = ObservationArtifact(observation.observation_id, str(first.request_id), "attempt-1",
                first.source_url, first.source_url, first.target_utc, first.target_utc, first.target_utc,
                "test browser", 1280, 800, 1280, 800, "PNG", 40, "a" * 64, "media/a.png")
            verified = EventEnvelope(uuid4(), "MediaVerified", str(first.request_id), 1, first.target_utc,
                {"attempt_id": "attempt-1", "sha256": "a" * 64, "verified_size": 40, "verification_result": "PASS"},
                str(first.request_id))
            events.append(verified, media=MediaMetadata(str(first.request_id), "attempt-1", "media/a.png",
                                                       40, "a" * 64, first.target_utc))
            completed = EventEnvelope(uuid4(), "CaptureCompleted", str(first.request_id), 1, first.target_utc,
                                      observed.to_payload(), str(first.request_id))
            events.append(completed, causal_predecessors=(verified.event_id,), observation=observed)
            wrong = replace(reference, locator="missing/wrong.png")
            with self.assertRaises(CompositionConflict):
                store.save(replace(second, nodes=(MediaNode(uuid4(), D.OBSERVED, wrong),)))
            with self.assertRaises(ValueError):
                replace(second, nodes=(MediaNode(uuid4(), D.KNOWN, reference),))
            store.save(second)
            self.assertIn(completed.event_id, events.list_events()[-1].causal_predecessors)
            stale = replace(first, version_id=uuid4(), version=3, parent_version_id=first.version_id)
            with self.assertRaises(CompositionConflict):
                store.save(stale)
            self.assertEqual(len(store.versions(first.composition_id)), 2)
