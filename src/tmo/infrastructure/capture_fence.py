"""Transactional one-shot capture fence shared by provider and legacy browser paths."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
import json
from uuid import UUID, uuid4

from tmo.domain.events import EventEnvelope, EventWrite
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict


class FenceConflict(ValueError):
    pass


@dataclass(frozen=True)
class FenceToken:
    capture_id: str
    owner_id: str
    claim_id: UUID
    provider_id: str
    v5_claim_id: UUID | None = None


active_fence = ContextVar("tmo_capture_fence", default=None)


class CaptureFence:
    def __init__(self, store, clock):
        self.store, self.clock = store, clock

    def _history(self, connection, capture_id):
        return connection.execute(
            "SELECT event_id, event_type, payload_json, append_sequence, causation_id FROM events "
            "WHERE aggregate_id = ? ORDER BY append_sequence", (capture_id,)).fetchall()

    @staticmethod
    def _latest(rows):
        return next((row for row in reversed(rows) if row["event_type"] in {
            "FactualCaptureFenceClaimed", "FactualCaptureFenceFinished"}), None)

    def claim(self, capture_id, provider_id, window, *, cause=None, recovery_event_id=None, v5_attempt_id=None):
        connection = self.store._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            now = self.clock.now_utc()
            if not window.contains(now):
                raise FenceConflict("physical capture window is closed")
            rows = self._history(connection, capture_id)
            if v5_attempt_id is not None:
                self._validate_v5_claim(rows, window, now, cause)
            latest = self._latest(rows)
            generation = 1
            if latest:
                payload = json.loads(latest["payload_json"])
                if latest["event_type"] != "FactualCaptureFenceFinished" or payload["state"] != "FAILED":
                    raise FenceConflict("capture is active or requires recovery; execution is uncertain or completed")
                if payload["provider_id"] != provider_id:
                    raise FenceConflict("recovery cannot silently switch providers")
                permit = next((r for r in rows if r["event_id"] == str(recovery_event_id)
                    and r["append_sequence"] > latest["append_sequence"]
                    and r["event_type"] in {"CaptureRetryScheduled", "AccessRecoveryAuthorized"}), None)
                if permit is None:
                    raise FenceConflict("a failed capture requires explicit recovery authorization or retry scheduling")
                permit_data = json.loads(permit["payload_json"])
                parent = next((r for r in rows if r["event_id"] == permit["causation_id"]), None)
                claim_row = next(r for r in reversed(rows) if r["event_type"] == "FactualCaptureFenceClaimed")
                original = json.loads(claim_row["payload_json"])
                if (original["window_start_utc"] != window.start_utc.isoformat()
                        or original["window_end_utc"] != window.end_utc.isoformat()):
                    raise FenceConflict("recovery cannot change the original capture window")
                if not parent or not claim_row["append_sequence"] < parent["append_sequence"] < latest["append_sequence"]:
                    if not (parent and permit["event_type"] == "AccessRecoveryAuthorized"
                            and parent["event_type"] == "AccessRecoveryRequired"
                            and claim_row["append_sequence"] < parent["append_sequence"] < permit["append_sequence"]):
                        raise FenceConflict("recovery decision is not linked to the failed capture")
                if permit["event_type"] == "CaptureRetryScheduled":
                    if (parent["event_type"] != "CaptureFailed"
                            or json.loads(parent["payload_json"]).get("attempt_id") != permit_data.get("previous_attempt_id")):
                        raise FenceConflict("retry does not reference the failed attempt")
                elif (parent["event_type"] != "AccessRecoveryRequired"
                      or not permit_data.get("authorization_reference")
                      or json.loads(parent["payload_json"]).get("endpoint") != permit_data.get("endpoint")):
                    raise FenceConflict("access recovery authorization does not match")
                generation = payload["generation"] + 1
                cause = UUID(permit["event_id"])
            elif recovery_event_id is not None:
                raise FenceConflict("recovery cannot precede an initial capture claim")
            owner, claim_id = str(uuid4()), uuid4()
            event = EventEnvelope(claim_id, "FactualCaptureFenceClaimed", capture_id, 1, now,
                {"owner_id": owner, "provider_id": provider_id, "generation": generation,
                 "window_start_utc": window.start_utc.isoformat(), "window_end_utc": window.end_utc.isoformat()},
                capture_id, causation_id=cause, idempotency_key=f"factual-fence:{generation}")
            self.store._append_one(connection, EventWrite(event), self.store._format_utc(now))
            v5_claim_id = None
            if v5_attempt_id is not None:
                request = next(r for r in rows if r["event_type"] == "V5CaptureRequested")
                target = json.loads(request["payload_json"])["target_utc"]
                v5_claim_id = uuid4()
                v5_event = EventEnvelope(v5_claim_id, "V5CaptureClaimed", capture_id, 1, now,
                    {"target_utc": target, "provider": "playwright", "fence_claim_id": str(claim_id),
                     "owner_id": owner, "attempt_id": v5_attempt_id}, capture_id,
                    causation_id=claim_id, idempotency_key="v5:observation:claim")
                self.store._append_one(connection, EventWrite(v5_event), self.store._format_utc(now))
            connection.execute("COMMIT")
            return FenceToken(capture_id, owner, claim_id, provider_id, v5_claim_id)
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    @staticmethod
    def _v5_history(rows):
        from types import SimpleNamespace
        return [SimpleNamespace(event_type=r["event_type"], event_id=UUID(r["event_id"]),
                    payload=json.loads(r["payload_json"])) for r in rows
                if r["event_type"].startswith("V5")]

    def _validate_v5_claim(self, rows, window, now, cause):
        from datetime import datetime
        from tmo.application.v5_pipeline import CapturePipeline
        events = self._v5_history(rows)
        if not events or events[0].event_type != "V5CaptureRequested":
            raise FenceConflict("missing capture request")
        if not CapturePipeline._registered_history(events):
            raise FenceConflict("observation is not authorized and registered")
        p = events[0].payload
        if (window.start_utc != datetime.fromisoformat(p["window_start_utc"]) or
                window.end_utc != datetime.fromisoformat(p["window_end_utc"]) or
                now < datetime.fromisoformat(p["target_utc"])):
            raise FenceConflict("capture target or window mismatch")
        due = next((e for e in reversed(events) if e.event_type == "V5CaptureDue"), None)
        if not due or due.event_id != cause or due.payload.get("target_utc") != p["target_utc"]:
            raise FenceConflict("matching due event required")
        if any(e.event_type in {"V5CaptureClaimed", "V5ObservationCancelled",
                "V5ObservationCompleted", "V5ObservationFailed", "V5ObservationUncertain",
                "V5ObservationBlocked", "V5CaptureMissed"} for e in events):
            raise FenceConflict("capture already claimed, cancelled or terminal")

    def cancel_v5(self, capture_id):
        from tmo.application.v5_pipeline import CapturePipeline
        connection = self.store._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            rows = self._history(connection, capture_id)
            events = self._v5_history(rows)
            if not events or not CapturePipeline._authorized_history(events):
                raise ValueError("No authorized observation to cancel")
            if self._latest(rows) or any(e.event_type in {"V5CaptureClaimed", "V5ObservationCompleted",
                    "V5ObservationFailed", "V5ObservationUncertain", "V5ObservationBlocked",
                    "V5CaptureMissed"} for e in events):
                raise ValueError("Capture has already started or ended")
            active = set()
            for e in events:
                if e.event_type == "V5ReconstructionSourceStarted":
                    active.add(e.payload["source_operation_id"])
                elif e.event_type in {"V5ReconstructionSourceCompleted", "V5ReconstructionSourceStopped"}:
                    active.discard(e.payload["source_operation_id"])
            if active:
                raise ValueError("Current source capture is in progress; retry cancellation after it finishes")
            now = self.clock.now_utc()
            event = EventEnvelope(uuid4(), "V5ObservationCancelled", capture_id, 1, now,
                {"reason": "Operator cancelled"}, capture_id, causation_id=events[0].event_id,
                idempotency_key="v5:observation:cancelled")
            self.store._append_one(connection, EventWrite(event), self.store._format_utc(now))
            connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def owns(self, token):
        if not isinstance(token, FenceToken):
            return False
        connection = self.store._connect()
        try:
            latest = self._latest(self._history(connection, token.capture_id))
            return bool(latest and latest["event_type"] == "FactualCaptureFenceClaimed"
                        and latest["event_id"] == str(token.claim_id)
                        and json.loads(latest["payload_json"])["owner_id"] == token.owner_id
                        and json.loads(latest["payload_json"])["provider_id"] == token.provider_id)
        finally:
            connection.close()

    @contextmanager
    def activate(self, token):
        if not self.owns(token):
            raise FenceConflict("capture fence ownership is invalid")
        context = active_fence.set(token)
        try:
            yield
        finally:
            active_fence.reset(context)

    def stage(self, token, evidence):
        if not self.owns(token):
            raise FenceConflict("capture fence ownership is invalid")
        now = self.clock.now_utc()
        event = EventEnvelope(uuid4(), "ProviderEvidenceStaged", token.capture_id, 1, now,
            {"owner_id": token.owner_id, "provider_id": token.provider_id, "evidence": evidence},
            token.capture_id, causation_id=token.claim_id, idempotency_key=f"provider-stage:{token.owner_id}")
        self.store.append(event)

    def recover_media(self, capture_id, artifacts):
        """Verify durable staged media without claiming or repeating physical execution."""
        connection = self.store._connect()
        try:
            rows = self._history(connection, capture_id)
            claim = next((r for r in reversed(rows) if r["event_type"] == "FactualCaptureFenceClaimed"), None)
            if claim is None:
                raise FenceConflict("no capture claim exists")
            staged = next((r for r in reversed(rows) if r["event_type"] == "ProviderEvidenceStaged"
                           and r["causation_id"] == claim["event_id"]), None)
            if staged is None:
                raise FenceConflict("no durable provider evidence is staged")
            evidence = json.loads(staged["payload_json"])["evidence"]
            recorded = evidence.get("media_manifest")
            if not isinstance(recorded, dict) or recorded.get("capture_id") != capture_id:
                raise FenceConflict("no associated media manifest is staged")
            verified = artifacts.recover_evidence(capture_id, recorded["observation_id"])
            if verified != recorded:
                raise IOError("recovered media does not match the staged evidence")
            if not any(r["event_type"] == "ProviderMediaRecoveryVerified" and
                       r["causation_id"] == staged["event_id"] for r in rows):
                now = self.clock.now_utc()
                event = EventEnvelope(uuid4(), "ProviderMediaRecoveryVerified", capture_id, 1, now,
                    {"observation_id": verified["observation_id"], "artifact_sha256": verified["artifact_sha256"]},
                    capture_id, causation_id=UUID(staged["event_id"]),
                    idempotency_key=f"media-recovery:{staged['event_id']}")
                try:
                    self.store.append(event)
                except IdempotencyConflict:
                    refreshed = self._history(connection, capture_id)
                    if not any(r["event_type"] == "ProviderMediaRecoveryVerified" and
                               r["causation_id"] == staged["event_id"] for r in refreshed):
                        raise
            return verified
        finally:
            connection.close()

    def finish(self, token, state):
        if state not in {"COMPLETED", "FAILED", "UNCERTAIN"}:
            raise ValueError("invalid capture fence state")
        connection = self.store._connect()
        try:
            connection.execute("BEGIN IMMEDIATE")
            latest = self._latest(self._history(connection, token.capture_id))
            if (not latest or latest["event_type"] != "FactualCaptureFenceClaimed"
                    or latest["event_id"] != str(token.claim_id)
                    or json.loads(latest["payload_json"])["owner_id"] != token.owner_id
                    or json.loads(latest["payload_json"])["provider_id"] != token.provider_id):
                raise FenceConflict("capture fence ownership is invalid")
            payload = json.loads(latest["payload_json"])
            now = self.clock.now_utc()
            event = EventEnvelope(uuid4(), "FactualCaptureFenceFinished", token.capture_id, 1, now,
                {"owner_id": token.owner_id, "provider_id": token.provider_id, "generation": payload["generation"],
                 "state": state}, token.capture_id, causation_id=token.claim_id,
                idempotency_key=f"factual-fence-finish:{payload['generation']}")
            self.store._append_one(connection, EventWrite(event), self.store._format_utc(now))
            connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def inspect(self, capture_id):
        connection = self.store._connect()
        try:
            rows = self._history(connection, capture_id)
            latest = self._latest(rows)
            if latest is None:
                return {"state": "UNCLAIMED", "staged": False}
            payload = json.loads(latest["payload_json"])
            state = payload.get("state", "EXECUTION_UNCERTAIN")
            claim = next(r for r in reversed(rows) if r["event_type"] == "FactualCaptureFenceClaimed")
            staged = any(r["event_type"] == "ProviderEvidenceStaged" and r["append_sequence"] > claim["append_sequence"]
                         for r in rows)
            return {"state": state, "generation": payload["generation"], "provider_id": payload["provider_id"],
                    "staged": staged}
        finally:
            connection.close()
