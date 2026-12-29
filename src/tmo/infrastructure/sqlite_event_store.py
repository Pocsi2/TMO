"""SQLite append-only event store with additive migrations and recovery views."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable
from uuid import UUID

from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite, MediaMetadata, PersistedEvent
from tmo.domain.projection import ProjectionArtifact
from tmo.domain.observation import ObservationArtifact
from tmo.domain.reconciliation import ReconciliationRecord, ProviderReconciliationEvidence
from tmo.domain.observation_result import ObservationResult, ResultStatus


class IdempotencyConflict(ValueError):
    """An idempotency key was reused for materially different event data."""


class MissingCausalPredecessor(ValueError):
    """An event references a predecessor that is not durably stored."""


class DuplicateEvent(ValueError):
    """An event ID is already present without a matching idempotent retry."""


class UnsupportedSchemaVersion(RuntimeError):
    """The database was written by a schema newer than this application knows."""


@dataclass(frozen=True, slots=True)
class IncompleteAttempt:
    request_id: str
    attempt_id: str
    recovery_kind: str


class SQLiteEventStore:
    CURRENT_SCHEMA_VERSION = 9

    def __init__(
        self,
        database_path: str | Path,
        clock: PhysicalClock | None = None,
        *,
        busy_timeout_ms: int = 5_000,
    ) -> None:
        if busy_timeout_ms < 0:
            raise ValueError("busy_timeout_ms must not be negative")
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._clock = clock or SystemPhysicalClock()
        self._busy_timeout_ms = busy_timeout_ms
        self._migrate()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.database_path,
            timeout=self._busy_timeout_ms / 1_000,
            isolation_level=None,
        )
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute(f"PRAGMA busy_timeout = {self._busy_timeout_ms}")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection

    def _migrate(self) -> None:
        connection = self._connect()
        try:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version INTEGER PRIMARY KEY, applied_at_utc TEXT NOT NULL)"
            )
            applied = {
                int(row[0])
                for row in connection.execute("SELECT version FROM schema_migrations")
            }
            if applied and max(applied) > self.CURRENT_SCHEMA_VERSION:
                raise UnsupportedSchemaVersion(
                    f"database schema {max(applied)} is newer than supported {self.CURRENT_SCHEMA_VERSION}"
                )
            migrations = {
                1: (
                    "CREATE TABLE events ("
                    "append_sequence INTEGER PRIMARY KEY AUTOINCREMENT, "
                    "event_id TEXT NOT NULL UNIQUE, event_type TEXT NOT NULL, "
                    "aggregate_id TEXT NOT NULL, schema_version INTEGER NOT NULL CHECK(schema_version > 0), "
                    "occurred_at_utc TEXT NOT NULL, recorded_at_utc TEXT NOT NULL, "
                    "payload_json TEXT NOT NULL, causation_id TEXT NULL REFERENCES events(event_id), "
                    "correlation_id TEXT NOT NULL, idempotency_key TEXT NULL, "
                    "UNIQUE(aggregate_id, idempotency_key))",
                    "CREATE INDEX events_aggregate_sequence ON events(aggregate_id, append_sequence)",
                    "CREATE TABLE causal_edges ("
                    "predecessor_event_id TEXT NOT NULL REFERENCES events(event_id), "
                    "successor_event_id TEXT NOT NULL REFERENCES events(event_id), "
                    "PRIMARY KEY(predecessor_event_id, successor_event_id), "
                    "CHECK(predecessor_event_id != successor_event_id))",
                    "CREATE INDEX causal_edges_successor ON causal_edges(successor_event_id)",
                ),
                2: (
                    "CREATE TABLE media_metadata ("
                    "event_id TEXT PRIMARY KEY REFERENCES events(event_id), "
                    "request_id TEXT NOT NULL, attempt_id TEXT NOT NULL, path TEXT NOT NULL, "
                    "byte_size INTEGER NOT NULL CHECK(byte_size >= 0), "
                    "sha256 TEXT NOT NULL CHECK(length(sha256) = 64), captured_at_utc TEXT NOT NULL)",
                    "CREATE INDEX media_metadata_request ON media_metadata(request_id, attempt_id)",
                ),
                3: (
                    "CREATE TABLE request_status ("
                    "aggregate_id TEXT PRIMARY KEY, event_count INTEGER NOT NULL, "
                    "last_append_sequence INTEGER NOT NULL, last_event_type TEXT NOT NULL, "
                    "last_recorded_at_utc TEXT NOT NULL)",
                ),
                4: (
                    "CREATE TABLE projection_artifacts ("
                    "event_id TEXT PRIMARY KEY REFERENCES events(event_id), "
                    "projection_id TEXT NOT NULL UNIQUE, request_id TEXT NOT NULL UNIQUE, original_url TEXT NOT NULL, "
                    "target_utc TEXT NOT NULL, window_start_utc TEXT NOT NULL, window_end_utc TEXT NOT NULL, "
                    "projection_created_at_utc TEXT NOT NULL, temporal_anchor_utc TEXT NOT NULL, "
                    "status TEXT NOT NULL CHECK(status = 'PROJECTED'), algorithm_version TEXT NOT NULL, "
                    "renderer_version TEXT NOT NULL, evidence_references_json TEXT NOT NULL, "
                    "causal_dependencies_json TEXT NOT NULL, logical_digest TEXT NOT NULL CHECK(length(logical_digest) = 64))",
                    "CREATE INDEX projection_artifacts_request ON projection_artifacts(request_id)",
                ),
                5: (
                    "CREATE TABLE observation_artifacts ("
                    "event_id TEXT PRIMARY KEY REFERENCES events(event_id), "
                    "observation_id TEXT NOT NULL UNIQUE, request_id TEXT NOT NULL, attempt_id TEXT NOT NULL, "
                    "original_url TEXT NOT NULL, final_url TEXT NOT NULL, attempt_started_at_utc TEXT NOT NULL, "
                    "captured_at_utc TEXT NOT NULL, capture_finished_at_utc TEXT NOT NULL, "
                    "browser_version TEXT NOT NULL, viewport_width INTEGER NOT NULL CHECK(viewport_width > 0), "
                    "viewport_height INTEGER NOT NULL CHECK(viewport_height > 0), "
                    "image_width INTEGER NOT NULL CHECK(image_width > 0), image_height INTEGER NOT NULL CHECK(image_height > 0), "
                    "image_format TEXT NOT NULL CHECK(image_format = 'PNG'), byte_size INTEGER NOT NULL CHECK(byte_size > 0), "
                    "sha256 TEXT NOT NULL CHECK(length(sha256) = 64), media_path TEXT NOT NULL, "
                    "status TEXT NOT NULL CHECK(status = 'OBSERVED'))",
                    "CREATE UNIQUE INDEX observation_attempt ON observation_artifacts(request_id, attempt_id)",
                ),
                6: (
                    "CREATE TABLE reconciliation_records ("
                    "event_id TEXT PRIMARY KEY REFERENCES events(event_id), reconciliation_id TEXT NOT NULL UNIQUE, "
                    "request_id TEXT NOT NULL, projection_id TEXT NULL REFERENCES projection_artifacts(projection_id), "
                    "observation_id TEXT NULL REFERENCES observation_artifacts(observation_id), "
                    "projection_algorithm_version TEXT NULL, observation_timestamp_utc TEXT NULL, target_timestamp_utc TEXT NULL, "
                    "actual_capture_timestamp_utc TEXT NULL, temporal_deviation_seconds REAL NULL, "
                    "observation_integrity_status TEXT NOT NULL CHECK(observation_integrity_status IN ('PASS','FAIL','NOT_APPLICABLE')), "
                    "projection_provenance_json TEXT NOT NULL, outcome TEXT NOT NULL CHECK(outcome IN "
                    "('RECONCILED','RECONCILED_WITH_DIFFERENCES','PENDING_OBSERVATION','OBSERVATION_UNAVAILABLE','INTEGRITY_FAILURE','RECONCILIATION_FAILED')), "
                    "findings_json TEXT NOT NULL, failure_reason TEXT NULL, rules_version TEXT NOT NULL)",
                    "CREATE INDEX reconciliation_records_request ON reconciliation_records(request_id, event_id)",
                ),
                7: (
                    "CREATE TABLE provider_observation_results ("
                    "event_id TEXT PRIMARY KEY REFERENCES events(event_id), "
                    "observation_id TEXT NOT NULL UNIQUE, capture_id TEXT NOT NULL UNIQUE, "
                    "projection_id TEXT NOT NULL REFERENCES projection_artifacts(projection_id), "
                    "observation_type TEXT NOT NULL CHECK(observation_type IN "
                    "('HTTP_DOCUMENT','BROWSER_SCREENSHOT','STRUCTURED_API_OBSERVATION','MANUAL_SCREENSHOT','SEARCH_DISCOVERY','UNAVAILABLE')), "
                    "result_status TEXT NOT NULL CHECK(result_status IN ('OBSERVED','DISCOVERED','UNAVAILABLE')), "
                    "result_json TEXT NOT NULL)",
                    "CREATE INDEX provider_results_projection ON provider_observation_results(projection_id)",
                ),
                8: (
                    "CREATE TABLE reconciliation_provider_evidence ("
                    "event_id TEXT PRIMARY KEY REFERENCES reconciliation_records(event_id), "
                    "provider_observation_id TEXT NOT NULL REFERENCES provider_observation_results(observation_id), "
                    "evidence_json TEXT NOT NULL)",
                ),
                9: (
                    "CREATE TABLE temporal_media_versions ("
                    "version_id TEXT PRIMARY KEY, composition_id TEXT NOT NULL, version INTEGER NOT NULL CHECK(version > 0), "
                    "parent_version_id TEXT REFERENCES temporal_media_versions(version_id), "
                    "event_id TEXT NOT NULL UNIQUE REFERENCES events(event_id), "
                    "created_at_utc TEXT NOT NULL, document_json TEXT NOT NULL, sha256 TEXT NOT NULL CHECK(length(sha256) = 64), "
                    "UNIQUE(composition_id, version))",
                    "CREATE INDEX temporal_media_composition ON temporal_media_versions(composition_id, version)",
                ),
            }
            for version in range(1, self.CURRENT_SCHEMA_VERSION + 1):
                if version in applied:
                    continue
                connection.execute("BEGIN IMMEDIATE")
                try:
                    for statement in migrations[version]:
                        connection.execute(statement)
                    applied_at = self._format_utc(self._clock.now_utc())
                    connection.execute(
                        "INSERT INTO schema_migrations(version, applied_at_utc) VALUES (?, ?)",
                        (version, applied_at),
                    )
                    connection.execute("COMMIT")
                except Exception:
                    connection.execute("ROLLBACK")
                    raise
        finally:
            connection.close()

    @staticmethod
    def _format_utc(value: datetime) -> str:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("persisted timestamp must be timezone-aware")
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds")

    @staticmethod
    def _parse_utc(value: str) -> datetime:
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("stored timestamp is not timezone-aware")
        return parsed.astimezone(timezone.utc)

    @staticmethod
    def _payload_json(payload: object) -> str:
        return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)

    def append(
        self,
        envelope: EventEnvelope,
        *,
        causal_predecessors: Iterable[UUID] = (),
        media: MediaMetadata | None = None,
        projection: ProjectionArtifact | None = None,
        observation: ObservationArtifact | None = None,
        reconciliation: ReconciliationRecord | None = None,
    ) -> PersistedEvent:
        return self.append_many((EventWrite(envelope, tuple(causal_predecessors), media, projection, observation, reconciliation),))[0]

    def append_many(self, writes: Iterable[EventWrite]) -> tuple[PersistedEvent, ...]:
        """Append a causal batch as one indivisible SQLite transaction."""
        batch = tuple(writes)
        if not batch:
            raise ValueError("event batch must not be empty")
        event_ids = [write.envelope.event_id for write in batch]
        if len(set(event_ids)) != len(event_ids):
            raise DuplicateEvent("event IDs must be unique within a batch")
        keys = [
            (write.envelope.aggregate_id, write.envelope.idempotency_key)
            for write in batch if write.envelope.idempotency_key is not None
        ]
        if len(set(keys)) != len(keys):
            raise IdempotencyConflict("idempotency keys must be unique within a batch")
        for write in batch:
            envelope = write.envelope
            result = write.provider_result
            if result is not None:
                if (envelope.event_type not in {"ProviderObservationRecorded", "ProviderExecutionFailed",
                        "ProviderSelectionDecided"} or result.capture_id != envelope.aggregate_id
                        or envelope.payload.get("normalized_result") != result.to_payload()):
                    raise ValueError("provider result must match its event and capture")
                if envelope.event_type == "ProviderSelectionDecided" and envelope.payload.get("selected_provider") is not None:
                    raise ValueError("a selected provider cannot record an unavailable result at selection")
                if ((envelope.event_type == "ProviderObservationRecorded") ==
                        (result.result_status == ResultStatus.UNAVAILABLE)):
                    raise ValueError("provider result status does not match event type")
            if envelope.event_type == "ProviderObservationRecorded" and result is None:
                raise ValueError("ProviderObservationRecorded requires normalized metadata")
            if write.media is not None and write.media.request_id != write.envelope.aggregate_id:
                raise ValueError("media request_id must match event aggregate_id")
            if write.media is not None and write.envelope.event_type != "MediaVerified":
                raise ValueError("media metadata must be committed with a MediaVerified event")
            if write.envelope.event_type == "MediaVerified":
                if write.media is None:
                    raise ValueError("MediaVerified requires atomic media metadata")
                payload = write.envelope.payload
                if payload.get("attempt_id") != write.media.attempt_id:
                    raise ValueError("verified metadata attempt_id must match event payload")
                if payload.get("sha256") != write.media.sha256:
                    raise ValueError("verified metadata sha256 must match event payload")
                if payload.get("verified_size") != write.media.byte_size:
                    raise ValueError("verified metadata byte_size must match event payload")
                if payload.get("verification_result") != "PASS":
                    raise ValueError("MediaVerified requires verification_result PASS")
            if write.projection is not None and envelope.event_type != "ProjectionGenerated":
                raise ValueError("projection artifact must be committed with ProjectionGenerated")
            if envelope.event_type == "ProjectionGenerated":
                if write.projection is None:
                    raise ValueError("ProjectionGenerated requires an atomic projection artifact")
                if str(write.projection.request_id) != envelope.aggregate_id:
                    raise ValueError("projection request_id must match event aggregate_id")
                if dict(envelope.payload) != write.projection.to_payload():
                    raise ValueError("ProjectionGenerated payload must exactly describe its artifact")
                predecessors = set(write.causal_predecessors)
                if envelope.causation_id is not None:
                    predecessors.add(envelope.causation_id)
                if predecessors != set(write.projection.causal_dependencies):
                    raise ValueError("projection causal dependencies must match event causal edges")
            if write.media is not None and write.projection is not None:
                raise ValueError("one event cannot bind both media and projection artifacts")
            if write.observation is not None and envelope.event_type != "CaptureCompleted":
                raise ValueError("observation artifact must be committed with CaptureCompleted")
            if envelope.event_type == "CaptureCompleted":
                if write.observation is None:
                    raise ValueError("CaptureCompleted requires an atomic factual observation artifact")
                if write.observation.request_id != envelope.aggregate_id:
                    raise ValueError("observation request_id must match event aggregate_id")
                if dict(envelope.payload) != write.observation.to_payload():
                    raise ValueError("CaptureCompleted payload must exactly describe its observation")
            if write.observation is not None and (write.media is not None or write.projection is not None):
                raise ValueError("one event cannot bind multiple artifact kinds")
            if write.reconciliation is not None:
                expected_type = "ReconciliationFailed" if write.reconciliation.outcome == "RECONCILIATION_FAILED" else "ProjectionReconciled"
                if envelope.event_type != expected_type:
                    raise ValueError("reconciliation artifact must be committed with its matching event type")
                if write.reconciliation.request_id != envelope.aggregate_id:
                    raise ValueError("reconciliation request_id must match event aggregate_id")
                if dict(envelope.payload) != write.reconciliation.to_payload():
                    raise ValueError("reconciliation event payload must exactly describe its artifact")
            if envelope.event_type in {"ProjectionReconciled", "ReconciliationFailed"} and write.reconciliation is None:
                raise ValueError(f"{envelope.event_type} requires an atomic reconciliation record")
            if any((write.media, write.projection, write.observation, write.reconciliation)) and sum(
                item is not None for item in (write.media, write.projection, write.observation, write.reconciliation)
            ) > 1:
                raise ValueError("one event cannot bind multiple artifact kinds")

        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            recorded_at = self._format_utc(self._clock.now_utc())
            committed_ids: list[str] = []
            for write in batch:
                committed_ids.append(self._append_one(connection, write, recorded_at))
            connection.execute("COMMIT")
            return tuple(self._row_to_event(connection, event_id) for event_id in committed_ids)
        except Exception:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def _append_one(self, connection: sqlite3.Connection, write: EventWrite, recorded_at: str) -> str:
        envelope = write.envelope
        predecessor_ids = set(write.causal_predecessors)
        if envelope.causation_id is not None:
            predecessor_ids.add(envelope.causation_id)
        occurred_at = self._format_utc(envelope.occurred_at_utc)
        payload_json = self._payload_json(dict(envelope.payload))
        media = write.media
        projection = write.projection
        observation = write.observation
        reconciliation = write.reconciliation
        provider_result = write.provider_result
        if envelope.idempotency_key is not None:
            existing = connection.execute(
                "SELECT * FROM events WHERE aggregate_id = ? AND idempotency_key = ?",
                (envelope.aggregate_id, envelope.idempotency_key),
            ).fetchone()
            if existing is not None:
                existing_predecessors = {
                    UUID(row[0])
                    for row in connection.execute(
                        "SELECT predecessor_event_id FROM causal_edges WHERE successor_event_id = ?",
                        (existing["event_id"],),
                    )
                }
                same = (
                    existing["event_type"] == envelope.event_type
                    and int(existing["schema_version"]) == envelope.schema_version
                    and existing["occurred_at_utc"] == occurred_at
                    and existing["payload_json"] == payload_json
                    and existing["causation_id"] == (str(envelope.causation_id) if envelope.causation_id else None)
                    and existing["correlation_id"] == envelope.correlation_id
                    and existing_predecessors == predecessor_ids
                )
                if not same:
                    raise IdempotencyConflict("idempotency key reused with different event content")
                current_media = connection.execute(
                    "SELECT request_id, attempt_id, path, byte_size, sha256, captured_at_utc "
                    "FROM media_metadata WHERE event_id = ?", (existing["event_id"],)
                ).fetchone()
                requested_media = (
                    (
                        media.request_id, media.attempt_id, media.path, media.byte_size,
                        media.sha256, self._format_utc(media.captured_at_utc),
                    )
                    if media is not None else None
                )
                stored_media = tuple(current_media) if current_media is not None else None
                if stored_media != requested_media:
                    raise IdempotencyConflict("idempotent retry supplied different media metadata")
                current_projection = self._projection_for_event(connection, existing["event_id"])
                if current_projection != projection:
                    raise IdempotencyConflict("idempotent retry supplied different projection artifact")
                if self._observation_for_event(connection, existing["event_id"]) != observation:
                    raise IdempotencyConflict("idempotent retry supplied different observation artifact")
                if self._reconciliation_for_event(connection, existing["event_id"]) != reconciliation:
                    raise IdempotencyConflict("idempotent retry supplied different reconciliation record")
                if self._provider_result_for_event(connection, existing["event_id"]) != provider_result:
                    raise IdempotencyConflict("idempotent retry supplied different provider result")
                return existing["event_id"]

        if connection.execute(
            "SELECT 1 FROM events WHERE event_id = ?", (str(envelope.event_id),)
        ).fetchone():
            raise DuplicateEvent(f"event ID already exists: {envelope.event_id}")

        if envelope.event_type == "CaptureCompleted" and observation is not None:
            verified = connection.execute(
                "SELECT e.event_id, m.sha256, m.byte_size FROM events e "
                "JOIN media_metadata m ON m.event_id = e.event_id "
                "WHERE e.aggregate_id = ? AND e.event_type = 'MediaVerified' AND m.attempt_id = ? "
                "ORDER BY e.append_sequence DESC LIMIT 1",
                (envelope.aggregate_id, observation.attempt_id),
            ).fetchone()
            if verified is None:
                raise ValueError("CaptureCompleted requires a prior verified media event for the same attempt")
            if verified["sha256"] != observation.sha256 or int(verified["byte_size"]) != observation.byte_size:
                raise ValueError("CaptureCompleted observation must match verified media hash and size")
            if UUID(verified["event_id"]) not in predecessor_ids:
                raise ValueError("CaptureCompleted must causally depend on its MediaVerified event")

        if envelope.event_type == "ProjectionReconciled" and reconciliation is not None:
            projection_row = connection.execute(
                "SELECT event_id FROM projection_artifacts WHERE projection_id = ? AND request_id = ?",
                (str(reconciliation.projection_id), reconciliation.request_id),
            ).fetchone() if reconciliation.projection_id else None
            if projection_row is None or UUID(projection_row["event_id"]) not in predecessor_ids:
                raise ValueError("ProjectionReconciled must causally depend on its projection artifact")
            if reconciliation.observation_id is not None:
                observed = connection.execute(
                    "SELECT event_id FROM observation_artifacts WHERE observation_id = ? AND request_id = ?",
                    (str(reconciliation.observation_id), reconciliation.request_id),
                ).fetchone()
                if observed is None or UUID(observed["event_id"]) not in predecessor_ids:
                    raise ValueError("ProjectionReconciled must causally depend on its observation artifact")

        if provider_result is not None:
            row = connection.execute(
                "SELECT event_id, request_id, original_url, target_utc, window_start_utc, window_end_utc "
                "FROM projection_artifacts WHERE projection_id = ?",
                (str(provider_result.projection_id),)).fetchone()
            if (row is None or row["request_id"] != provider_result.capture_id
                    or row["original_url"] != provider_result.requested_url
                    or row["target_utc"] != self._format_utc(provider_result.target_utc)):
                raise ValueError("provider result must reference the original projection and target")
            if provider_result.observed_at_utc is not None and not (
                self._parse_utc(row["window_start_utc"]) <= provider_result.observed_at_utc
                <= self._parse_utc(row["window_end_utc"])
            ):
                raise ValueError("provider observation is outside the original capture window")
            if envelope.event_type == "ProviderSelectionDecided":
                if UUID(row["event_id"]) not in predecessor_ids:
                    raise ValueError("unavailable selection must depend on the projection")
            else:
                parent = connection.execute(
                    "SELECT event_type, aggregate_id FROM events WHERE event_id = ?",
                    (str(envelope.causation_id),)).fetchone() if envelope.causation_id else None
                if parent is None or parent["event_type"] != "ProviderExecutionClaimed" or parent["aggregate_id"] != provider_result.capture_id:
                    raise ValueError("provider result must depend on its execution claim")

        for predecessor in predecessor_ids:
            if connection.execute(
                "SELECT 1 FROM events WHERE event_id = ?", (str(predecessor),)
            ).fetchone() is None:
                raise MissingCausalPredecessor(str(predecessor))

        connection.execute(
            "INSERT INTO events(event_id, event_type, aggregate_id, schema_version, "
            "occurred_at_utc, recorded_at_utc, payload_json, causation_id, correlation_id, idempotency_key) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                str(envelope.event_id), envelope.event_type, envelope.aggregate_id,
                envelope.schema_version, occurred_at, recorded_at, payload_json,
                str(envelope.causation_id) if envelope.causation_id else None,
                envelope.correlation_id, envelope.idempotency_key,
            ),
        )
        for predecessor in sorted(predecessor_ids, key=str):
            connection.execute(
                "INSERT INTO causal_edges(predecessor_event_id, successor_event_id) VALUES (?, ?)",
                (str(predecessor), str(envelope.event_id)),
            )
        if media is not None:
            self._insert_media(connection, str(envelope.event_id), media)
        if projection is not None:
            self._insert_projection(connection, str(envelope.event_id), projection)
        if observation is not None:
            self._insert_observation(connection, str(envelope.event_id), observation)
        if reconciliation is not None:
            self._insert_reconciliation(connection, str(envelope.event_id), reconciliation)
        if provider_result is not None:
            connection.execute(
                "INSERT INTO provider_observation_results(event_id, observation_id, capture_id, projection_id, "
                "observation_type, result_status, result_json) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (str(envelope.event_id), str(provider_result.observation_id), provider_result.capture_id,
                 str(provider_result.projection_id), provider_result.observation_type.value,
                 provider_result.result_status.value, self._payload_json(provider_result.to_payload())))
        return str(envelope.event_id)

    @staticmethod
    def _provider_result_for_event(connection, event_id):
        row = connection.execute("SELECT result_json FROM provider_observation_results WHERE event_id = ?",
                                 (event_id,)).fetchone()
        return ObservationResult.from_payload(json.loads(row["result_json"])) if row else None

    def get_provider_result(self, capture_id):
        connection = self._connect()
        try:
            row = connection.execute("SELECT event_id FROM provider_observation_results WHERE capture_id = ?",
                                     (capture_id,)).fetchone()
            return self._provider_result_for_event(connection, row["event_id"]) if row else None
        finally:
            connection.close()

    @staticmethod
    def _insert_media(connection: sqlite3.Connection, event_id: str, media: MediaMetadata) -> None:
        connection.execute(
            "INSERT INTO media_metadata(event_id, request_id, attempt_id, path, byte_size, sha256, captured_at_utc) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                event_id, media.request_id, media.attempt_id, media.path, media.byte_size,
                media.sha256, SQLiteEventStore._format_utc(media.captured_at_utc),
            ),
        )

    def _row_to_event(self, connection: sqlite3.Connection, event_id: str) -> PersistedEvent:
        row = connection.execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
        if row is None:
            raise KeyError(event_id)
        predecessor_ids = tuple(
            UUID(item[0])
            for item in connection.execute(
                "SELECT predecessor_event_id FROM causal_edges WHERE successor_event_id = ? "
                "ORDER BY predecessor_event_id",
                (event_id,),
            )
        )
        envelope = EventEnvelope(
            event_id=UUID(row["event_id"]), event_type=row["event_type"],
            aggregate_id=row["aggregate_id"], schema_version=int(row["schema_version"]),
            occurred_at_utc=self._parse_utc(row["occurred_at_utc"]),
            payload=json.loads(row["payload_json"]), correlation_id=row["correlation_id"],
            causation_id=UUID(row["causation_id"]) if row["causation_id"] else None,
            idempotency_key=row["idempotency_key"],
        )
        return PersistedEvent(
            int(row["append_sequence"]), envelope,
            self._parse_utc(row["recorded_at_utc"]), predecessor_ids,
        )

    def get(self, event_id: UUID) -> PersistedEvent | None:
        connection = self._connect()
        try:
            row = connection.execute("SELECT 1 FROM events WHERE event_id = ?", (str(event_id),)).fetchone()
            return self._row_to_event(connection, str(event_id)) if row else None
        finally:
            connection.close()

    def list_events(self, *, recorded_at_cutoff: datetime | None = None,
                    aggregate_id: str | None = None) -> tuple[PersistedEvent, ...]:
        cutoff = self._format_utc(recorded_at_cutoff) if recorded_at_cutoff is not None else None
        connection = self._connect()
        try:
            if aggregate_id is not None and cutoff is None:
                rows = connection.execute("SELECT event_id FROM events WHERE aggregate_id = ? ORDER BY append_sequence",
                                          (aggregate_id,)).fetchall()
            elif aggregate_id is not None:
                rows = connection.execute("SELECT event_id FROM events WHERE aggregate_id = ? AND recorded_at_utc <= ? "
                                          "ORDER BY append_sequence", (aggregate_id, cutoff)).fetchall()
            elif cutoff is None:
                rows = connection.execute("SELECT event_id FROM events ORDER BY append_sequence").fetchall()
            else:
                rows = connection.execute(
                    "SELECT event_id FROM events WHERE recorded_at_utc <= ? ORDER BY append_sequence",
                    (cutoff,),
                ).fetchall()
            return tuple(self._row_to_event(connection, row[0]) for row in rows)
        finally:
            connection.close()

    def rebuild_request_status(self) -> int:
        """Rebuild a compact status index from immutable event history."""
        connection = self._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            connection.execute("DELETE FROM request_status")
            connection.execute(
                "INSERT INTO request_status(aggregate_id, event_count, last_append_sequence, "
                "last_event_type, last_recorded_at_utc) "
                "SELECT aggregate_id, COUNT(*), MAX(append_sequence), "
                "(SELECT e2.event_type FROM events e2 WHERE e2.aggregate_id = events.aggregate_id "
                " ORDER BY e2.append_sequence DESC LIMIT 1), "
                "(SELECT e3.recorded_at_utc FROM events e3 WHERE e3.aggregate_id = events.aggregate_id "
                " ORDER BY e3.append_sequence DESC LIMIT 1) "
                "FROM events GROUP BY aggregate_id"
            )
            count = int(connection.execute("SELECT COUNT(*) FROM request_status").fetchone()[0])
            connection.execute("COMMIT")
            return count
        except Exception:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def request_status(self, aggregate_id: str) -> sqlite3.Row | None:
        connection = self._connect()
        try:
            return connection.execute(
                "SELECT * FROM request_status WHERE aggregate_id = ?", (aggregate_id,)
            ).fetchone()
        finally:
            connection.close()

    def media_for_request(self, request_id: str) -> tuple[sqlite3.Row, ...]:
        connection = self._connect()
        try:
            return tuple(connection.execute(
                "SELECT * FROM media_metadata WHERE request_id = ? ORDER BY captured_at_utc, event_id",
                (request_id,),
            ).fetchall())
        finally:
            connection.close()

    def get_projection_for_request(self, request_id: str) -> ProjectionArtifact | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT event_id FROM projection_artifacts WHERE request_id = ?",
                (request_id,),
            ).fetchone()
            return self._projection_for_event(connection, row["event_id"]) if row else None
        finally:
            connection.close()

    @staticmethod
    def _insert_projection(
        connection: sqlite3.Connection, event_id: str, projection: ProjectionArtifact
    ) -> None:
        connection.execute(
            "INSERT INTO projection_artifacts(event_id, projection_id, request_id, original_url, "
            "target_utc, window_start_utc, window_end_utc, projection_created_at_utc, temporal_anchor_utc, "
            "status, algorithm_version, renderer_version, evidence_references_json, "
            "causal_dependencies_json, logical_digest) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                event_id, str(projection.projection_id), str(projection.request_id), projection.original_url,
                SQLiteEventStore._format_utc(projection.target_utc),
                SQLiteEventStore._format_utc(projection.window_start_utc),
                SQLiteEventStore._format_utc(projection.window_end_utc),
                SQLiteEventStore._format_utc(projection.projection_created_at_utc),
                SQLiteEventStore._format_utc(projection.temporal_anchor_utc), projection.status,
                projection.algorithm_version, projection.renderer_version,
                SQLiteEventStore._payload_json(list(projection.evidence_references)),
                SQLiteEventStore._payload_json([str(item) for item in projection.causal_dependencies]),
                projection.logical_digest,
            ),
        )

    def _projection_for_event(
        self, connection: sqlite3.Connection, event_id: str
    ) -> ProjectionArtifact | None:
        row = connection.execute(
            "SELECT * FROM projection_artifacts WHERE event_id = ?", (event_id,)
        ).fetchone()
        if row is None:
            return None
        return ProjectionArtifact(
            projection_id=UUID(row["projection_id"]), request_id=UUID(row["request_id"]),
            original_url=row["original_url"], target_utc=self._parse_utc(row["target_utc"]),
            window_start_utc=self._parse_utc(row["window_start_utc"]),
            window_end_utc=self._parse_utc(row["window_end_utc"]),
            projection_created_at_utc=self._parse_utc(row["projection_created_at_utc"]),
            temporal_anchor_utc=self._parse_utc(row["temporal_anchor_utc"]), status=row["status"],
            algorithm_version=row["algorithm_version"], renderer_version=row["renderer_version"],
            evidence_references=tuple(json.loads(row["evidence_references_json"])),
            causal_dependencies=tuple(UUID(item) for item in json.loads(row["causal_dependencies_json"])),
            logical_digest=row["logical_digest"],
        )

    @staticmethod
    def _insert_observation(
        connection: sqlite3.Connection, event_id: str, observation: ObservationArtifact
    ) -> None:
        connection.execute(
            "INSERT INTO observation_artifacts(event_id, observation_id, request_id, attempt_id, original_url, final_url, "
            "attempt_started_at_utc, captured_at_utc, capture_finished_at_utc, browser_version, viewport_width, viewport_height, "
            "image_width, image_height, image_format, byte_size, sha256, media_path, status) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'OBSERVED')",
            (event_id, str(observation.observation_id), observation.request_id, observation.attempt_id,
             observation.original_url, observation.final_url,
             SQLiteEventStore._format_utc(observation.attempt_started_at_utc),
             SQLiteEventStore._format_utc(observation.captured_at_utc),
             SQLiteEventStore._format_utc(observation.capture_finished_at_utc),
             observation.browser_version, observation.viewport_width, observation.viewport_height,
             observation.image_width, observation.image_height, observation.image_format.upper(), observation.byte_size,
             observation.sha256, observation.media_path),
        )

    def _observation_for_event(
        self, connection: sqlite3.Connection, event_id: str
    ) -> ObservationArtifact | None:
        row = connection.execute(
            "SELECT * FROM observation_artifacts WHERE event_id = ?", (event_id,)
        ).fetchone()
        if row is None:
            return None
        return ObservationArtifact(
            observation_id=UUID(row["observation_id"]), request_id=row["request_id"], attempt_id=row["attempt_id"],
            original_url=row["original_url"], final_url=row["final_url"],
            attempt_started_at_utc=self._parse_utc(row["attempt_started_at_utc"]),
            captured_at_utc=self._parse_utc(row["captured_at_utc"]),
            capture_finished_at_utc=self._parse_utc(row["capture_finished_at_utc"]),
            browser_version=row["browser_version"], viewport_width=int(row["viewport_width"]),
            viewport_height=int(row["viewport_height"]), image_width=int(row["image_width"]),
            image_height=int(row["image_height"]), image_format=row["image_format"], byte_size=int(row["byte_size"]),
            sha256=row["sha256"], media_path=row["media_path"],
        )

    def get_observation(self, request_id: str, attempt_id: str) -> ObservationArtifact | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT event_id FROM observation_artifacts WHERE request_id = ? AND attempt_id = ?",
                (request_id, attempt_id),
            ).fetchone()
            return self._observation_for_event(connection, row["event_id"]) if row else None
        finally:
            connection.close()

    @staticmethod
    def _insert_reconciliation(
        connection: sqlite3.Connection, event_id: str, record: ReconciliationRecord
    ) -> None:
        optional_time = lambda value: SQLiteEventStore._format_utc(value) if value is not None else None
        connection.execute(
            "INSERT INTO reconciliation_records(event_id, reconciliation_id, request_id, projection_id, observation_id, "
            "projection_algorithm_version, observation_timestamp_utc, target_timestamp_utc, actual_capture_timestamp_utc, "
            "temporal_deviation_seconds, observation_integrity_status, projection_provenance_json, outcome, findings_json, "
            "failure_reason, rules_version) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (event_id, str(record.reconciliation_id), record.request_id,
             str(record.projection_id) if record.projection_id else None,
             str(record.observation_id) if record.observation_id else None,
             record.projection_algorithm_version, optional_time(record.observation_timestamp_utc),
             optional_time(record.target_timestamp_utc), optional_time(record.actual_capture_timestamp_utc),
             record.temporal_deviation_seconds, record.observation_integrity_status,
             SQLiteEventStore._payload_json(list(record.projection_provenance)), record.outcome,
             SQLiteEventStore._payload_json(list(record.findings)), record.failure_reason, record.rules_version),
        )
        if record.provider_evidence is not None:
            evidence = record.provider_evidence
            connection.execute("INSERT INTO reconciliation_provider_evidence VALUES (?, ?, ?)",
                               (event_id, str(evidence.observation_id),
                                SQLiteEventStore._payload_json(evidence.to_payload())))

    def _reconciliation_for_event(
        self, connection: sqlite3.Connection, event_id: str
    ) -> ReconciliationRecord | None:
        row = connection.execute(
            "SELECT * FROM reconciliation_records WHERE event_id = ?", (event_id,)
        ).fetchone()
        if row is None:
            return None
        def optional_time(value):
            return self._parse_utc(value) if value is not None else None
        evidence_row = connection.execute("SELECT evidence_json FROM reconciliation_provider_evidence WHERE event_id = ?",
                                          (event_id,)).fetchone()
        return ReconciliationRecord(
            reconciliation_id=UUID(row["reconciliation_id"]), request_id=row["request_id"],
            projection_id=UUID(row["projection_id"]) if row["projection_id"] else None,
            observation_id=UUID(row["observation_id"]) if row["observation_id"] else None,
            projection_algorithm_version=row["projection_algorithm_version"],
            observation_timestamp_utc=optional_time(row["observation_timestamp_utc"]),
            target_timestamp_utc=optional_time(row["target_timestamp_utc"]),
            actual_capture_timestamp_utc=optional_time(row["actual_capture_timestamp_utc"]),
            temporal_deviation_seconds=float(row["temporal_deviation_seconds"]) if row["temporal_deviation_seconds"] is not None else None,
            observation_integrity_status=row["observation_integrity_status"],
            projection_provenance=tuple(json.loads(row["projection_provenance_json"])),
            outcome=row["outcome"], findings=tuple(json.loads(row["findings_json"])),
            failure_reason=row["failure_reason"], rules_version=row["rules_version"],
            provider_evidence=ProviderReconciliationEvidence.from_payload(json.loads(evidence_row["evidence_json"]))
                if evidence_row else None,
        )

    def get_reconciliation(self, reconciliation_id: UUID) -> ReconciliationRecord | None:
        connection = self._connect()
        try:
            row = connection.execute(
                "SELECT event_id FROM reconciliation_records WHERE reconciliation_id = ?",
                (str(reconciliation_id),),
            ).fetchone()
            return self._reconciliation_for_event(connection, row["event_id"]) if row else None
        finally:
            connection.close()

    def list_reconciliations(self, request_id: str) -> tuple[ReconciliationRecord, ...]:
        connection = self._connect()
        try:
            rows = connection.execute(
                "SELECT r.event_id FROM reconciliation_records r JOIN events e ON e.event_id = r.event_id "
                "WHERE r.request_id = ? ORDER BY e.append_sequence", (request_id,),
            ).fetchall()
            return tuple(self._reconciliation_for_event(connection, row["event_id"]) for row in rows)
        finally:
            connection.close()

    def incomplete_attempts(self) -> tuple[IncompleteAttempt, ...]:
        """Classify interrupted attempts without inventing a terminal event."""
        events = self.list_events()
        attempts: dict[tuple[str, str], dict[str, bool]] = {}
        terminal_types = {"CaptureCompleted", "CaptureFailed", "CaptureWindowMissed"}
        for event in events:
            payload = event.envelope.payload
            attempt_id = payload.get("attempt_id")
            if not isinstance(attempt_id, str):
                continue
            key = (event.envelope.aggregate_id, attempt_id)
            state = attempts.setdefault(key, {"started": False, "verified": False, "terminal": False})
            if event.envelope.event_type == "CaptureStarted":
                state["started"] = True
            elif event.envelope.event_type == "MediaVerified":
                state["verified"] = True
            elif event.envelope.event_type in terminal_types:
                state["terminal"] = True
        return tuple(
            IncompleteAttempt(request_id, attempt_id, "VERIFIED_UNFINALIZED" if state["verified"] else "INTERRUPTED")
            for (request_id, attempt_id), state in sorted(attempts.items())
            if state["started"] and not state["terminal"]
        )

