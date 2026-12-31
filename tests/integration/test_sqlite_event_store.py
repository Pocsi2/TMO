from __future__ import annotations

import sqlite3
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from tmo.domain.events import EventEnvelope, EventWrite, MediaMetadata
from tmo.domain.observation import ObservationArtifact
from tmo.domain.projection import ProjectionEngine
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.sqlite_event_store import (
    DuplicateEvent,
    IdempotencyConflict,
    MissingCausalPredecessor,
    SQLiteEventStore,
    UnsupportedSchemaVersion,
)


UTC = timezone.utc
T0 = datetime(2026, 3, 1, 12, tzinfo=UTC)
GOOD_HASH = "a" * 64
ROOT = Path(__file__).resolve().parents[2]


class FixedPhysicalClock:
    """Test-only controllable physical clock."""

    def __init__(self, instant: datetime) -> None:
        self.instant = instant

    def now_utc(self) -> datetime:
        return self.instant


class SQLiteEventStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = ROOT / "work" / "phase03-tests" / f"sqlite-case-{uuid4()}"
        self.temp_dir.mkdir(parents=True)
        self.database_path = self.temp_dir / "tmo.sqlite3"
        self.clock = FixedPhysicalClock(T0)
        self.store = SQLiteEventStore(self.database_path, self.clock)

    def tearDown(self) -> None:
        for child in self.temp_dir.iterdir():
            child.unlink()
        self.temp_dir.rmdir()

    def make_event(
        self,
        event_type: str = "CaptureRequested",
        *,
        event_id=None,
        aggregate_id: str = "request-1",
        occurred_at: datetime = T0,
        payload: dict[str, object] | None = None,
        causation_id=None,
        idempotency_key: str | None = None,
    ) -> EventEnvelope:
        return EventEnvelope(
            event_id=event_id or uuid4(),
            event_type=event_type,
            aggregate_id=aggregate_id,
            schema_version=1,
            occurred_at_utc=occurred_at,
            payload=payload or {},
            correlation_id="correlation-1",
            causation_id=causation_id,
            idempotency_key=idempotency_key,
        )

    def test_migrations_are_versioned_additive_and_wal_enabled(self) -> None:
        connection = sqlite3.connect(self.database_path)
        try:
            versions = [row[0] for row in connection.execute("SELECT version FROM schema_migrations ORDER BY version")]
            journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        finally:
            connection.close()
        self.assertEqual(versions, [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual(journal_mode.lower(), "wal")

    def test_store_upgrades_a_version_one_database(self) -> None:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("DELETE FROM schema_migrations WHERE version > 1")
            connection.execute("DROP TABLE temporal_media_versions")
            connection.execute("DROP TABLE reconciliation_provider_evidence")
            connection.execute("DROP TABLE provider_observation_results")
            connection.execute("DROP INDEX reconciliation_records_request")
            connection.execute("DROP TABLE reconciliation_records")
            connection.execute("DROP INDEX observation_attempt")
            connection.execute("DROP TABLE observation_artifacts")
            connection.execute("DROP TABLE projection_artifacts")
            connection.execute("DROP TABLE media_metadata")
            connection.execute("DROP TABLE request_status")
            connection.commit()
        finally:
            connection.close()
        upgraded = SQLiteEventStore(self.database_path, self.clock)
        connection = sqlite3.connect(self.database_path)
        try:
            versions = [row[0] for row in connection.execute("SELECT version FROM schema_migrations ORDER BY version")]
        finally:
            connection.close()
        self.assertEqual(versions, [1, 2, 3, 4, 5, 6, 7, 8, 9])
        self.assertEqual(upgraded.CURRENT_SCHEMA_VERSION, 9)

    def test_store_refuses_unknown_future_schema(self) -> None:
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute(
                "INSERT INTO schema_migrations(version, applied_at_utc) VALUES (99, ?)",
                (T0.isoformat(),),
            )
            connection.commit()
        finally:
            connection.close()
        with self.assertRaises(UnsupportedSchemaVersion):
            SQLiteEventStore(self.database_path, self.clock)

    def test_version_six_upgrade_preserves_historical_events(self):
        event = self.make_event("HistoricalEvent", aggregate_id="legacy")
        self.store.append(event)
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("DROP TABLE temporal_media_versions")
            connection.execute("DROP TABLE reconciliation_provider_evidence")
            connection.execute("DROP TABLE provider_observation_results")
            connection.execute("DELETE FROM schema_migrations WHERE version >= 7")
            connection.commit()
        finally:
            connection.close()
        reopened = SQLiteEventStore(self.database_path, self.clock)
        self.assertEqual(reopened.get(event.event_id).envelope, event)
        self.assertIsNone(reopened.get_provider_result("legacy"))

    def test_version_seven_upgrade_preserves_events(self):
        event = self.make_event("HistoricalEvent", aggregate_id="legacy-seven")
        self.store.append(event)
        connection = sqlite3.connect(self.database_path)
        try:
            connection.execute("DROP TABLE temporal_media_versions")
            connection.execute("DROP TABLE reconciliation_provider_evidence")
            connection.execute("DELETE FROM schema_migrations WHERE version >= 8")
            connection.commit()
        finally:
            connection.close()
        reopened = SQLiteEventStore(self.database_path, self.clock)
        self.assertEqual(reopened.get(event.event_id).envelope, event)

    def test_append_survives_close_and_reopen_with_recording_time_and_sequence(self) -> None:
        event = self.make_event(payload={"target": "2026-03-03T12:00:00+00:00"})
        persisted = self.store.append(event)
        self.clock.instant = T0 + timedelta(seconds=5)
        reopened = SQLiteEventStore(self.database_path, self.clock)
        restored = reopened.get(event.event_id)
        self.assertIsNotNone(restored)
        assert restored is not None
        self.assertEqual(restored.append_sequence, persisted.append_sequence)
        self.assertEqual(restored.recorded_at_utc, T0)
        self.assertEqual(restored.envelope.payload["target"], "2026-03-03T12:00:00+00:00")

    def test_recorded_cutoff_excludes_late_recorded_old_occurrence(self) -> None:
        first = self.store.append(self.make_event())
        self.clock.instant = T0 + timedelta(minutes=3)
        late = self.store.append(
            self.make_event("CaptureRecoveryCompleted", occurred_at=T0 - timedelta(days=2))
        )
        snapshot = self.store.list_events(recorded_at_cutoff=T0 + timedelta(seconds=1))
        self.assertEqual([item.envelope.event_id for item in snapshot], [first.envelope.event_id])
        self.assertLess(late.envelope.occurred_at_utc, first.envelope.occurred_at_utc)
        self.assertGreater(late.recorded_at_utc, first.recorded_at_utc)

    def test_idempotent_retry_returns_existing_event_without_duplicate(self) -> None:
        original = self.make_event(payload={"x": 1}, idempotency_key="request.accept")
        first = self.store.append(original)
        self.clock.instant += timedelta(seconds=2)
        retry = self.make_event(payload={"x": 1}, idempotency_key="request.accept")
        retried = self.store.append(retry)
        self.assertEqual(retried.envelope.event_id, first.envelope.event_id)
        self.assertEqual(retried.append_sequence, first.append_sequence)
        self.assertEqual(len(self.store.list_events()), 1)

    def test_idempotency_key_reuse_with_changed_payload_is_rejected(self) -> None:
        self.store.append(self.make_event(payload={"x": 1}, idempotency_key="same-key"))
        changed = self.make_event(payload={"x": 2}, idempotency_key="same-key")
        with self.assertRaises(IdempotencyConflict):
            self.store.append(changed)
        self.assertEqual(len(self.store.list_events()), 1)

    def test_duplicate_event_id_without_idempotency_is_rejected(self) -> None:
        event_id = uuid4()
        self.store.append(self.make_event(event_id=event_id))
        with self.assertRaises(DuplicateEvent):
            self.store.append(self.make_event(event_id=event_id, event_type="CaptureScheduled"))

    def test_causal_edges_are_explicit_and_missing_parent_rolls_back(self) -> None:
        parent = self.store.append(self.make_event())
        child = self.make_event("CaptureScheduled", causation_id=parent.envelope.event_id)
        saved_child = self.store.append(child)
        self.assertEqual(saved_child.causal_predecessors, (parent.envelope.event_id,))
        missing = self.make_event("CaptureStarted", causation_id=uuid4())
        with self.assertRaises(MissingCausalPredecessor):
            self.store.append(missing)
        self.assertIsNone(self.store.get(missing.event_id))
        self.assertEqual(len(self.store.list_events()), 2)

    def test_atomic_request_schedule_projection_batch_and_causal_edges(self) -> None:
        request = CaptureRequest.create(
            "https://example.test/", T0, T0 + timedelta(days=2), request_id=uuid4()
        )
        aggregate_id = str(request.request_id)
        requested = self.make_event(
            "CaptureRequested", aggregate_id=aggregate_id, payload={"url": request.original_url},
            idempotency_key="request:accepted",
        )
        scheduled = self.make_event(
            "CaptureScheduled", aggregate_id=aggregate_id, causation_id=requested.event_id,
            idempotency_key="request:scheduled",
        )
        projection = ProjectionEngine().project(
            request,
            projection_created_at_utc=T0,
            causal_dependencies=(requested.event_id, scheduled.event_id),
        )
        projected = self.make_event(
            "ProjectionGenerated", aggregate_id=aggregate_id, causation_id=scheduled.event_id,
            payload=projection.to_payload(),
            idempotency_key="request:projected",
        )
        saved = self.store.append_many((
            EventWrite(requested),
            EventWrite(scheduled),
            EventWrite(projected, causal_predecessors=(requested.event_id,), projection=projection),
        ))
        self.assertEqual([item.envelope.event_type for item in saved], [
            "CaptureRequested", "CaptureScheduled", "ProjectionGenerated"
        ])
        self.assertEqual([item.append_sequence for item in saved], [1, 2, 3])
        self.assertEqual(saved[2].causal_predecessors, tuple(sorted(
            (requested.event_id, scheduled.event_id), key=str
        )))
        self.assertEqual(self.store.get_projection_for_request(aggregate_id), projection)
        self.assertEqual(len(self.store.list_events()), 3)

    def test_failed_atomic_batch_leaves_no_partial_events(self) -> None:
        requested = self.make_event("CaptureRequested")
        scheduled = self.make_event("CaptureScheduled", causation_id=requested.event_id)
        invalid = self.make_event("CaptureStarted", causation_id=uuid4())
        with self.assertRaises(MissingCausalPredecessor):
            self.store.append_many((EventWrite(requested), EventWrite(scheduled), EventWrite(invalid)))
        self.assertEqual(self.store.list_events(), ())
        self.assertIsNone(self.store.get(requested.event_id))
        self.assertIsNone(self.store.get(scheduled.event_id))

    def test_projection_artifact_rolls_back_with_failed_event_batch(self) -> None:
        request = CaptureRequest.create(
            "https://example.test/", T0, T0 + timedelta(days=2), request_id=uuid4()
        )
        aggregate_id = str(request.request_id)
        requested = self.make_event("CaptureRequested", aggregate_id=aggregate_id)
        scheduled = self.make_event(
            "CaptureScheduled", aggregate_id=aggregate_id, causation_id=requested.event_id
        )
        projection = ProjectionEngine().project(
            request, projection_created_at_utc=T0,
            causal_dependencies=(requested.event_id, scheduled.event_id),
        )
        generated = self.make_event(
            "ProjectionGenerated", aggregate_id=aggregate_id,
            payload=projection.to_payload(), causation_id=scheduled.event_id,
        )
        invalid = self.make_event("CaptureStarted", causation_id=uuid4())
        with self.assertRaises(MissingCausalPredecessor):
            self.store.append_many((
                EventWrite(requested),
                EventWrite(scheduled),
                EventWrite(generated, (requested.event_id,), projection=projection),
                EventWrite(invalid),
            ))
        self.assertEqual(self.store.list_events(), ())
        self.assertIsNone(self.store.get_projection_for_request(aggregate_id))

    def test_projection_generated_event_cannot_persist_without_artifact(self) -> None:
        generated = self.make_event("ProjectionGenerated", payload={"unobserved": True})
        with self.assertRaises(ValueError):
            self.store.append(generated)
        self.assertEqual(self.store.list_events(), ())

    def test_event_and_media_metadata_commit_atomically(self) -> None:
        media = MediaMetadata("request-1", "a-1", "media/a-1.png", 123, GOOD_HASH, T0)
        event = self.make_event("MediaVerified", payload={
            "attempt_id": "a-1", "sha256": GOOD_HASH, "verified_size": 123,
            "verification_result": "PASS",
        })
        persisted = self.store.append(event, media=media)
        stored = self.store.media_for_request("request-1")
        self.assertEqual(len(stored), 1)
        self.assertEqual(stored[0]["event_id"], str(persisted.envelope.event_id))

    def test_media_metadata_requires_verified_event_and_matching_request(self) -> None:
        media = MediaMetadata("request-1", "a-1", "media/a-1.png", 123, GOOD_HASH, T0)
        with self.assertRaises(ValueError):
            self.store.append(self.make_event("MediaStored"), media=media)
        with self.assertRaises(ValueError):
            self.store.append(self.make_event(
                "MediaVerified", aggregate_id="other", payload={
                    "attempt_id": "a-1", "sha256": GOOD_HASH, "verified_size": 123,
                    "verification_result": "PASS",
                }
            ), media=media)
        with self.assertRaises(ValueError):
            self.store.append(self.make_event("MediaVerified", payload={"attempt_id": "a-1"}))
        with self.assertRaises(ValueError):
            self.store.append(self.make_event("MediaVerified", payload={
                "attempt_id": "wrong-attempt", "sha256": GOOD_HASH, "verified_size": 123,
                "verification_result": "PASS",
            }), media=media)
        invalid_payloads = (
            {"attempt_id": "a-1", "sha256": "b" * 64, "verified_size": 123, "verification_result": "PASS"},
            {"attempt_id": "a-1", "sha256": GOOD_HASH, "verified_size": 122, "verification_result": "PASS"},
            {"attempt_id": "a-1", "sha256": GOOD_HASH, "verified_size": 123, "verification_result": "FAIL"},
        )
        for payload in invalid_payloads:
            with self.subTest(payload=payload), self.assertRaises(ValueError):
                self.store.append(self.make_event("MediaVerified", payload=payload), media=media)
        self.assertEqual(self.store.list_events(), ())

    def test_media_insert_failure_rolls_back_event_transaction(self) -> None:
        event = self.make_event("MediaVerified", payload={
            "attempt_id": "a-2", "sha256": GOOD_HASH, "verified_size": 2**63,
            "verification_result": "PASS",
        })
        too_large = MediaMetadata("request-1", "a-2", "media/a-2.png", 2**63, GOOD_HASH, T0)
        with self.assertRaises(OverflowError):
            self.store.append(event, media=too_large)
        self.assertIsNone(self.store.get(event.event_id))
        self.assertEqual(self.store.media_for_request("request-1"), ())

    def test_read_model_rebuild_is_idempotent_and_survives_reopen(self) -> None:
        first = self.store.append(self.make_event())
        second = self.store.append(
            self.make_event("CaptureScheduled", causation_id=first.envelope.event_id)
        )
        self.assertEqual(self.store.rebuild_request_status(), 1)
        self.assertEqual(self.store.rebuild_request_status(), 1)
        status = self.store.request_status("request-1")
        self.assertIsNotNone(status)
        assert status is not None
        self.assertEqual(status["event_count"], 2)
        self.assertEqual(status["last_append_sequence"], second.append_sequence)
        self.assertEqual(status["last_event_type"], "CaptureScheduled")
        reopened = SQLiteEventStore(self.database_path, self.clock)
        self.assertEqual(reopened.request_status("request-1")["event_count"], 2)

    def test_restart_recovery_classifies_interrupted_and_verified_attempts(self) -> None:
        self.store.append(self.make_event("CaptureStarted", payload={"attempt_id": "plain"}))
        self.store.append(self.make_event("CaptureStarted", payload={"attempt_id": "verified"}))
        recovery_media = MediaMetadata("request-1", "verified", "media/verified.png", 40, GOOD_HASH, T0)
        self.store.append(self.make_event("MediaVerified", payload={
            "attempt_id": "verified", "sha256": GOOD_HASH, "verified_size": 40,
            "verification_result": "PASS",
        }), media=recovery_media)
        self.store.append(self.make_event("CaptureStarted", payload={"attempt_id": "done"}))
        self.store.append(self.make_event("CaptureFailed", payload={"attempt_id": "done"}))
        reopened = SQLiteEventStore(self.database_path, self.clock)
        found = {(item.attempt_id, item.recovery_kind) for item in reopened.incomplete_attempts()}
        self.assertEqual(found, {("plain", "INTERRUPTED"), ("verified", "VERIFIED_UNFINALIZED")})

    def test_capture_completed_requires_and_persists_factual_observation(self) -> None:
        observation = ObservationArtifact(
            uuid4(), "request-1", "attempt-observed", "https://example.com", "https://example.com/",
            T0 - timedelta(seconds=1), T0, T0 + timedelta(seconds=1), "Chromium 1208",
            1280, 800, 1280, 800, "PNG", 40, GOOD_HASH, "media/attempt-observed.png",
        )
        completed = self.make_event("CaptureCompleted", payload=observation.to_payload())
        with self.assertRaisesRegex(ValueError, "requires an atomic factual observation"):
            self.store.append(completed)
        verified = self.make_event("MediaVerified", payload={
            "attempt_id": "attempt-observed", "sha256": GOOD_HASH, "verified_size": 40,
            "verification_result": "PASS",
        })
        self.store.append(verified, media=MediaMetadata(
            "request-1", "attempt-observed", "media/attempt-observed.png", 40, GOOD_HASH, T0,
        ))
        with self.assertRaisesRegex(ValueError, "causally depend"):
            self.store.append(completed, observation=observation)
        self.store.append(completed, causal_predecessors=(verified.event_id,), observation=observation)
        self.assertEqual(self.store.get_observation("request-1", "attempt-observed"), observation)

    def test_non_json_event_payload_is_rejected_before_persistence(self) -> None:
        with self.assertRaises((TypeError, ValueError)):
            self.make_event(payload={"not-json": object()})
        self.assertEqual(self.store.list_events(), ())

    def test_event_envelope_normalizes_offsets_and_rejects_naive_time(self) -> None:
        offset = timezone(timedelta(hours=-5))
        event = self.make_event(occurred_at=datetime(2026, 3, 1, 7, tzinfo=offset))
        self.assertEqual(event.occurred_at_utc, T0)
        with self.assertRaises(ValueError):
            self.make_event(occurred_at=datetime(2026, 3, 1, 12))

    def test_idempotent_media_retry_requires_identical_metadata(self) -> None:
        media = MediaMetadata("request-1", "same", "media/same.png", 88, GOOD_HASH, T0)
        payload = {
            "attempt_id": "same", "sha256": GOOD_HASH, "verified_size": 88,
            "verification_result": "PASS",
        }
        original = self.make_event("MediaVerified", payload=payload, idempotency_key="media:same")
        first = self.store.append(original, media=media)
        retry = self.make_event("MediaVerified", payload=payload, idempotency_key="media:same")
        self.assertEqual(self.store.append(retry, media=media).envelope.event_id, first.envelope.event_id)
        with self.assertRaises(ValueError):
            self.store.append(retry)
        self.assertEqual(len(self.store.media_for_request("request-1")), 1)


if __name__ == "__main__":
    unittest.main()

