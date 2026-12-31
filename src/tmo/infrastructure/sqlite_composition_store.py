"""Transactional storage of immutable temporal media composition versions."""
from __future__ import annotations

from uuid import UUID, uuid4

from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.temporal_media import CompositionState, DependencyState, TemporalMediaComposition, TemporalReference
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class CompositionConflict(ValueError):
    """A version or its immutable intent conflicts with persisted history."""


class SQLiteCompositionStore:
    def __init__(self, store: SQLiteEventStore, clock: PhysicalClock | None = None):
        self.store = store
        self.clock = clock or SystemPhysicalClock()

    def save(self, composition: TemporalMediaComposition) -> None:
        db = self.store._connect()
        try:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT sha256 FROM temporal_media_versions WHERE version_id = ?",
                             (str(composition.version_id),)).fetchone()
            if old:
                if old["sha256"] != composition.digest:
                    raise CompositionConflict("version identity reused with different content")
                db.execute("COMMIT")
                return
            now = self.clock.now_utc()
            if composition.created_at_utc > now:
                raise CompositionConflict("transaction cannot record a future-created version")
            latest = db.execute("SELECT MAX(version) FROM temporal_media_versions WHERE composition_id = ?",
                                (str(composition.composition_id),)).fetchone()[0]
            if composition.version != (latest or 0) + 1:
                raise CompositionConflict("version must follow the composition's latest version")
            parent_event = None
            if composition.parent_version_id:
                parent = db.execute("SELECT * FROM temporal_media_versions WHERE version_id = ?",
                                    (str(composition.parent_version_id),)).fetchone()
                if not parent or parent["composition_id"] != str(composition.composition_id):
                    raise CompositionConflict("parent must belong to the same composition")
                previous = TemporalMediaComposition.deserialize(parent["document_json"])
                branch_head = db.execute(
                    "SELECT version_id FROM temporal_media_versions WHERE composition_id = ? "
                    "AND COALESCE(json_extract(document_json, '$.branch'), 'main') = ? ORDER BY version DESC LIMIT 1",
                    (str(composition.composition_id), composition.branch)).fetchone()
                if branch_head and branch_head["version_id"] != str(composition.parent_version_id):
                    raise CompositionConflict("parent must be the head of the selected branch")
                intent = ("request_id", "source_url", "accepted_at_utc", "target_utc")
                if any(getattr(previous, key) != getattr(composition, key) for key in intent):
                    raise CompositionConflict("original temporal intent is immutable")
                if composition.created_at_utc < previous.created_at_utc:
                    raise CompositionConflict("version cannot precede its parent")
                parent_event = UUID(parent["event_id"])
            elif composition.state != CompositionState.PROJECTED:
                raise CompositionConflict("initial version must be projected")
            event = EventEnvelope(uuid4(), "TemporalCompositionVersionCreated", str(composition.composition_id),
                1, composition.created_at_utc, {"version_id": str(composition.version_id),
                "version": composition.version, "sha256": composition.digest}, str(composition.composition_id),
                causation_id=parent_event, idempotency_key="tmc-version:" + str(composition.version_id))
            predecessors = ()
            if composition.reconciliation:
                ref = composition.reconciliation.observation
                observation = db.execute(
                    "SELECT event_id, request_id, original_url, media_path, sha256, captured_at_utc FROM observation_artifacts WHERE observation_id = ?",
                    (str(ref.observation_id),)).fetchone()
                from datetime import datetime
                if (not observation or observation["request_id"] != str(composition.request_id)
                        or observation["original_url"] != composition.source_url
                        or observation["sha256"] != ref.sha256
                        or datetime.fromisoformat(observation["captured_at_utc"]) != ref.observed_at_utc
                        or not any(n.state in (DependencyState.OBSERVED, DependencyState.RESOLVED)
                            and n.reference and n.reference.sha256 == ref.sha256
                            and n.reference.observed_at_utc == ref.observed_at_utc
                            and n.reference.provenance == "capture:" + str(ref.observation_id)
                            and n.reference.locator == observation["media_path"] for n in composition.nodes)):
                    raise CompositionConflict("reconciliation requires a matching persisted observation")
                predecessors = (UUID(observation["event_id"]),)
            self.store._append_one(db, EventWrite(event, predecessors), self.store._format_utc(now))
            db.execute("INSERT INTO temporal_media_versions VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (str(composition.version_id), str(composition.composition_id), composition.version,
                 str(composition.parent_version_id) if composition.parent_version_id else None,
                 str(event.event_id), composition.created_at_utc.isoformat(), composition.serialize(), composition.digest))
            db.execute("COMMIT")
        except BaseException:
            if db.in_transaction:
                db.execute("ROLLBACK")
            raise
        finally:
            db.close()

    def versions(self, composition_id: UUID) -> tuple[TemporalMediaComposition, ...]:
        db = self.store._connect()
        try:
            rows = db.execute("SELECT document_json, sha256 FROM temporal_media_versions "
                              "WHERE composition_id = ? ORDER BY version", (str(composition_id),)).fetchall()
            result = []
            for row in rows:
                version = TemporalMediaComposition.deserialize(row["document_json"])
                if version.digest != row["sha256"]:
                    raise CompositionConflict("composition digest mismatch")
                result.append(version)
            return tuple(result)
        finally:
            db.close()

    def at(self, composition_id: UUID, reference: TemporalReference, *, branch: str = "main") -> TemporalMediaComposition | None:
        """Latest recorded version applicable at valid time; reads never dispatch captures."""
        db = self.store._connect()
        try:
            rows = db.execute(
                "SELECT v.document_json, v.sha256 FROM temporal_media_versions v "
                "JOIN events e ON e.event_id = v.event_id "
                "WHERE v.composition_id = ? AND e.recorded_at_utc <= ? "
                "AND COALESCE(json_extract(v.document_json, '$.branch'), 'main') = ? ORDER BY v.version DESC",
                (str(composition_id), self.store._format_utc(reference.recorded_at_utc), branch)).fetchall()
            for row in rows:
                version = TemporalMediaComposition.deserialize(row["document_json"])
                if version.digest != row["sha256"]:
                    raise CompositionConflict("composition digest mismatch")
                if version.valid_from_utc <= reference.valid_at_utc and (
                    version.valid_until_utc is None or reference.valid_at_utc < version.valid_until_utc
                ):
                    return version
            return None
        finally:
            db.close()

    def composition_ids(self) -> tuple[UUID, ...]:
        db = self.store._connect()
        try:
            return tuple(UUID(row[0]) for row in db.execute(
                "SELECT composition_id FROM temporal_media_versions WHERE version = 1 ORDER BY created_at_utc DESC, composition_id"))
        finally:
            db.close()
