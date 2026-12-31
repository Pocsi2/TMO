"""Phase 3 graph resolution and branch history acceptance."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from uuid import uuid4

from tmo.domain.temporal_media import (TemporalMediaComposition, TemporalReference, MediaNode, MediaReference,
    MediaDependency, MediaAlternative, DependencyState as D, CompositionState as S)
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore, CompositionConflict

T0 = datetime(2026, 4, 10, tzinfo=timezone.utc)


class Clock:
    def now_utc(self):
        return T0 + timedelta(days=5)


def known():
    return MediaNode(uuid4(), D.KNOWN, MediaReference(uuid4(), "local/image.png", "a" * 64, "local:1"))


def initial():
    return TemporalMediaComposition(uuid4(), uuid4(), 1, None, uuid4(), "https://example.org/",
        T0, T0 + timedelta(days=3), T0, T0 + timedelta(days=3), None, S.PROJECTED,
        (MediaNode(uuid4(), D.PENDING), known(), known()), ())


class GraphTests(unittest.TestCase):
    def test_resolution_respects_prerequisites_and_declared_order(self):
        base = initial()
        pending = next(n for n in base.nodes if n.state == D.PENDING)
        available = [n for n in base.nodes if n.state == D.KNOWN]
        consumer = known()
        group = MediaAlternative(uuid4(), (pending.node_id, available[0].node_id, available[1].node_id), consumer.node_id)
        graph = replace(base, nodes=base.nodes + (consumer,),
                        dependencies=(MediaDependency(pending.node_id, available[0].node_id),), alternatives=(group,))
        result = graph.resolve()
        self.assertEqual(dict(result.states)[available[0].node_id], D.PENDING)
        self.assertEqual(dict(result.selections)[group.alternative_id], available[1].node_id)
        self.assertEqual(dict(result.states)[consumer.node_id], D.KNOWN)
        self.assertEqual(TemporalMediaComposition.deserialize(graph.serialize()).resolve(), result)
        self.assertEqual(graph.resolve(), result)
        with self.assertRaises(ValueError):
            replace(graph, dependencies=(MediaDependency(consumer.node_id, available[1].node_id),))
        with self.assertRaises(ValueError):
            replace(graph, alternatives=(MediaAlternative(uuid4(), (pending.node_id, uuid4()), consumer.node_id),))
        with self.assertRaises(ValueError):
            MediaAlternative(uuid4(), (pending.node_id, pending.node_id), consumer.node_id)

    def test_branch_heads_and_historical_queries(self):
        with TemporaryDirectory() as directory:
            store = SQLiteCompositionStore(SQLiteEventStore(Path(directory) / "db.sqlite", Clock()), Clock())
            root = initial()
            store.save(root)
            main = replace(root, version_id=uuid4(), version=2, parent_version_id=root.version_id,
                           created_at_utc=T0 + timedelta(days=1))
            store.save(main)
            fork = replace(root, version_id=uuid4(), version=3, parent_version_id=root.version_id,
                           branch="alternative", created_at_utc=T0 + timedelta(days=2))
            store.save(fork)
            continuation = replace(main, version_id=uuid4(), version=4, parent_version_id=main.version_id,
                                   created_at_utc=T0 + timedelta(days=3))
            store.save(continuation)
            with self.assertRaises(CompositionConflict):
                store.save(replace(root, version_id=uuid4(), version=5, parent_version_id=root.version_id))
            reopened = SQLiteCompositionStore(SQLiteEventStore(Path(directory) / "db.sqlite", Clock()), Clock())
            reference = TemporalReference(root.target_utc, Clock().now_utc())
            self.assertEqual(reopened.at(root.composition_id, reference), continuation)
            self.assertEqual(reopened.at(root.composition_id, reference, branch="alternative"), fork)
            self.assertEqual(len(reopened.versions(root.composition_id)), 4)
            self.assertIsNone(reopened.at(root.composition_id, reference, branch="missing"))

    def test_old_document_digest_remains_stable(self):
        root = initial()
        self.assertNotIn("branch", root.document())
        self.assertNotIn("alternatives", root.document())
        self.assertEqual(root.digest, TemporalMediaComposition.deserialize(root.serialize()).digest)

    def test_recorded_cutoff_and_branch_navigation(self):
        from PySide6.QtWidgets import QApplication
        from tmo.gui.workspace import Workspace
        app = QApplication.instance() or QApplication([])
        class MovingClock:
            value = T0 + timedelta(days=1)
            def now_utc(self):
                return self.value
        clock = MovingClock()
        with TemporaryDirectory() as directory:
            events = SQLiteEventStore(Path(directory) / "db.sqlite", clock)
            store = SQLiteCompositionStore(events, clock)
            root = initial()
            store.save(root)
            cutoff = clock.now_utc()
            clock.value += timedelta(hours=1)
            fork = replace(root, version_id=uuid4(), version=2, parent_version_id=root.version_id,
                           branch="alternate", created_at_utc=clock.now_utc())
            store.save(fork)
            self.assertIsNone(store.at(root.composition_id, TemporalReference(root.target_utc, cutoff), branch="alternate"))
            self.assertEqual(store.at(root.composition_id, TemporalReference(root.target_utc, cutoff)), root)
            window = Workspace(events)
            window.nav.setCurrentRow(len(window.pages) - 1)
            self.assertEqual(window.version_selector.count(), 2)
            window.version_selector.setCurrentIndex(1)
            self.assertEqual(window.version_selector.currentData().branch, "alternate")
            self.assertFalse(window.composition_image.pixmap().isNull())
            window.close()
