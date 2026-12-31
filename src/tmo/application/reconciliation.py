"""Deterministic projection-to-observation comparison and persistence."""

from __future__ import annotations

import hashlib
import json
import warnings
from pathlib import Path
from urllib.parse import urlsplit
from uuid import uuid4

from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.projection import ProjectionArtifact
from tmo.domain.reconciliation import ReconciliationRecord, ProviderReconciliationEvidence
from tmo.domain.provider_contracts import ObservationType
from tmo.domain.observation_result import ResultStatus
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict, SQLiteEventStore
from tmo.infrastructure.capture_fence import CaptureFence
from tmo.infrastructure.access_forensics import ForensicSession, Outcome
from tmo.infrastructure.access_forensics.reporting import publish_session


class ReconciliationService:
    RULES_VERSION = "reconciliation-v1"

    def __init__(self, event_store: SQLiteEventStore, *, clock: PhysicalClock | None = None,
                 artifact_store=None) -> None:
        self.event_store = event_store
        self.clock = clock or SystemPhysicalClock()
        self.artifact_store = artifact_store

    @staticmethod
    def _urls_differ(original: str, final: str) -> bool:
        def identity(value: str) -> tuple[object, ...]:
            parsed = urlsplit(value)
            scheme = parsed.scheme.lower()
            host = (parsed.hostname or "").lower().rstrip(".")
            port = parsed.port or (443 if scheme == "https" else 80)
            return scheme, host, port, parsed.path or "/", parsed.query
        return identity(original) != identity(final)

    @staticmethod
    def _integrity(path: str, expected_size: int, expected_hash: str) -> tuple[bool, tuple[str, ...]]:
        try:
            media_path = Path(path)
            stat = media_path.stat()
        except OSError:
            return False, ("stored screenshot is missing or unreadable",)
        findings = []
        if not media_path.is_file():
            return False, ("stored screenshot is not a regular file",)
        if stat.st_size > 32 * 1024 * 1024:
            return False, ("stored screenshot exceeds the supported 32 MiB integrity-check limit",)
        if stat.st_size != expected_size:
            findings.append("stored screenshot byte size differs from verified metadata")
        digest = hashlib.sha256()
        total_size = 0
        try:
            with media_path.open("rb") as stream:
                while chunk := stream.read(1024 * 1024):
                    total_size += len(chunk)
                    if total_size > 32 * 1024 * 1024:
                        return False, tuple(findings + ["stored screenshot exceeds the supported 32 MiB integrity-check limit"])
                    digest.update(chunk)
        except OSError:
            return False, tuple(findings + ["stored screenshot became unreadable during verification"])
        if total_size != expected_size and not findings:
            findings.append("stored screenshot byte size differs from verified metadata")
        if digest.hexdigest() != expected_hash:
            findings.append("stored screenshot SHA-256 differs from verified metadata")
        return not findings, tuple(findings)

    def reconcile(self, request_id: str, *, required_type: ObservationType | None = None) -> ReconciliationRecord:
        history = [e for e in self.event_store.list_events() if e.envelope.aggregate_id == request_id]
        session_event = next((e.envelope for e in reversed(history)
                              if e.envelope.event_type == "ForensicSessionCompleted"), None)
        if session_event is None:
            return self._reconcile(request_id, required_type)
        payload = session_event.payload
        session = ForensicSession(request_id, payload["attempt_id"], payload["correlation_id"],
                                  payload["target_host"], self.clock)
        session.session_id = payload["diagnostic_session_id"]
        existing = {r.reconciliation_id for r in self.event_store.list_reconciliations(request_id)}
        publish = True
        try:
            with session.span("reconciliation"):
                result = self._reconcile(request_id, required_type)
            if result.reconciliation_id in existing:
                publish = False
                return result
            session.record_safely("reconciliation_result", Outcome.SUCCESS,
                           evidence={"outcome": result.outcome, "projection_id": str(result.projection_id)})
            return result
        finally:
            if publish:
                try:
                    writes = session.writes(session_event.event_id, continuation=True)
                    self.event_store.append_many(writes)
                    publish_session(self.event_store, request_id, session.session_id, self.clock)
                except Exception:
                    warnings.warn("Reconciliation forensic evidence could not be persisted", RuntimeWarning)

    def _reconcile(self, request_id: str, required_type=None) -> ReconciliationRecord:
        events = tuple(event for event in self.event_store.list_events()
                       if event.envelope.aggregate_id == request_id)
        projection = self.event_store.get_projection_for_request(request_id)
        projection_event = next((event for event in events
            if event.envelope.event_type == "ProjectionGenerated" and projection is not None
            and event.envelope.payload.get("projection_id") == str(projection.projection_id)), None)
        if projection is None or projection_event is None:
            request_event = next((event for event in events if event.envelope.event_type == "CaptureRequested"), None)
            record = ReconciliationRecord(
                uuid4(), request_id, None, None, None, None, None, None, None,
                "NOT_APPLICABLE", (), "RECONCILIATION_FAILED", (),
                "persisted projection artifact is missing", self.RULES_VERSION,
            )
            return self._persist(record, "ReconciliationFailed",
                (request_event.envelope.event_id,) if request_event else ())

        decision = next((e for e in events if e.envelope.event_type == "ProviderSelectionDecided"), None)
        provider_result = self.event_store.get_provider_result(request_id)
        if decision is not None or provider_result is not None:
            return self._reconcile_provider(request_id, projection, projection_event, events, decision,
                                            provider_result, required_type)
        if required_type is not None and ObservationType(required_type) != ObservationType.BROWSER_SCREENSHOT:
            record = ReconciliationRecord(uuid4(), request_id, projection.projection_id, None,
                projection.algorithm_version, None, projection.target_utc, None, None, "NOT_APPLICABLE",
                tuple(projection.evidence_references), "OBSERVATION_UNAVAILABLE", (),
                "legacy capture can only satisfy a browser screenshot requirement", self.RULES_VERSION)
            return self._persist(record, "ProjectionReconciled", (projection_event.envelope.event_id,))

        completed_events = [event for event in events if event.envelope.event_type == "CaptureCompleted"]
        observation = None
        completed_event = None
        if completed_events:
            for candidate in reversed(completed_events):
                attempt_id = candidate.envelope.payload.get("attempt_id")
                if isinstance(attempt_id, str):
                    observation = self.event_store.get_observation(request_id, attempt_id)
                    if observation is not None:
                        completed_event = candidate
                        break
        # A browser may have persisted CaptureCompleted before provider
        # staging or fence finalization failed. Such execution is unresolved.
        if any(event.envelope.event_type == "FactualCaptureFenceClaimed" for event in events):
            if CaptureFence(self.event_store, self.clock).inspect(request_id)["state"] != "COMPLETED":
                observation = completed_event = None

        findings: list[str] = []
        integrity_status = "NOT_APPLICABLE"
        observation_id = None
        observation_timestamp = None
        actual_capture = None
        deviation = None
        failure_reason = None
        causal = {projection_event.envelope.event_id}

        if observation is None:
            missed = any(event.envelope.event_type == "CaptureWindowMissed" for event in events)
            missed_event = next((event for event in reversed(events)
                if event.envelope.event_type == "CaptureWindowMissed"), None)
            last_failure = next((event for event in reversed(events)
                if event.envelope.event_type == "CaptureFailed"), None)
            if missed_event is not None:
                causal.add(missed_event.envelope.event_id)
            if last_failure is not None:
                causal.add(last_failure.envelope.event_id)
            if missed or self.clock.now_utc() > projection.window_end_utc:
                outcome = "OBSERVATION_UNAVAILABLE"
                failure_reason = (
                    str(last_failure.envelope.payload.get("error_message")) if last_failure
                    else "frozen capture window closed without a verified observation"
                )
                findings.append(failure_reason)
            else:
                outcome = "PENDING_OBSERVATION"
                if last_failure:
                    findings.append(f"latest capture attempt failed: {last_failure.envelope.payload.get('error_type', 'unknown')}")
                else:
                    findings.append("no completed factual capture exists yet")
        else:
            observation_id = observation.observation_id
            observation_timestamp = observation.captured_at_utc
            actual_capture = observation.captured_at_utc
            deviation = (actual_capture - projection.target_utc).total_seconds()
            integrity_ok, integrity_findings = self._integrity(
                observation.media_path, observation.byte_size, observation.sha256
            )
            # Desktop dispatch can also stage provider evidence alongside the
            # legacy capture. Verify both copies before accepting the result.
            staged = next((event for event in reversed(events)
                if event.envelope.event_type == "ProviderEvidenceStaged"), None)
            if staged is not None and "media_manifest" in staged.envelope.payload.get("evidence", {}):
                try:
                    manifest = staged.envelope.payload["evidence"]["media_manifest"]
                    if self.artifact_store is None:
                        raise ValueError("staged artifact verifier unavailable")
                    verified = self.artifact_store.verify_evidence(request_id, manifest["observation_id"])
                    if (verified != manifest or verified["artifact_sha256"] != observation.sha256
                            or verified["observation_type"] != ObservationType.BROWSER_SCREENSHOT.value):
                        raise ValueError("staged screenshot differs from capture")
                except (OSError, ValueError, KeyError, TypeError):
                    integrity_ok = False
                    integrity_findings += ("staged provider screenshot could not be verified",)
            integrity_status = "PASS" if integrity_ok else "FAIL"
            findings.extend(integrity_findings)
            if not integrity_ok:
                outcome = "INTEGRITY_FAILURE"
            else:
                if not projection.window_start_utc <= actual_capture <= projection.window_end_utc:
                    findings.append("actual capture timestamp is outside the frozen capture window")
                if observation.original_url != projection.original_url:
                    findings.append("observation original URL differs from projected request URL")
                if self._urls_differ(projection.original_url, observation.final_url):
                    findings.append("final URL differs from projected request URL")
                outcome = "RECONCILED_WITH_DIFFERENCES" if findings else "RECONCILED"
            if completed_event is not None:
                causal.add(completed_event.envelope.event_id)

        record = ReconciliationRecord(
            uuid4(), request_id, projection.projection_id, observation_id,
            projection.algorithm_version, observation_timestamp, projection.target_utc,
            actual_capture, deviation, integrity_status,
            tuple(projection.evidence_references) + tuple(f"causal:{item}" for item in projection.causal_dependencies),
            outcome, tuple(findings), failure_reason, self.RULES_VERSION,
        )
        return self._persist(record, "ProjectionReconciled", tuple(causal))

    def _reconcile_provider(self, request_id, projection, projection_event, events, decision, result, required_type):
        selected_type = decision.envelope.payload["required_type"] if decision else None
        required = ObservationType(required_type or selected_type or ObservationType.UNAVAILABLE)
        causal = {projection_event.envelope.event_id}
        if decision:
            causal.add(decision.envelope.event_id)
        terminal = next((e for e in reversed(events) if e.envelope.event_type in {
            "ProviderObservationRecorded", "ProviderExecutionFailed", "ProviderExecutionUncertain"}), None)
        if terminal:
            causal.add(terminal.envelope.event_id)
        provenance = None
        findings = []
        integrity = "NOT_APPLICABLE"
        actual = deviation = failure = None
        if result is None:
            if terminal and terminal.envelope.event_type == "ProviderExecutionFailed":
                outcome, failure = "OBSERVATION_UNAVAILABLE", "provider execution failed"
            elif self.clock.now_utc() > projection.window_end_utc:
                outcome, failure = "OBSERVATION_UNAVAILABLE", "no verified provider result exists"
            else:
                outcome = "PENDING_OBSERVATION"
                findings.append("no verified provider result exists")
        else:
            provenance = ProviderReconciliationEvidence(result.observation_id, result.observation_type.value,
                required.value, result.provider_id, result.provider_version, result.artifact_sha256,
                result.provenance_reference, result.authorization_reference)
            if result.result_status == ResultStatus.UNAVAILABLE:
                outcome, failure = "OBSERVATION_UNAVAILABLE", result.failure_reason
            elif (result.observation_type != required or selected_type and selected_type != required.value
                  or result.observation_type == ObservationType.SEARCH_DISCOVERY
                  or result.result_status != ResultStatus.OBSERVED):
                outcome, failure = "OBSERVATION_UNAVAILABLE", "provider evidence cannot satisfy the required factual type"
                findings.append(f"received {result.observation_type.value}; required {required.value}")
            else:
                integrity = "FAIL"
                matches_projection = (result.projection_id == projection.projection_id
                                      and result.target_utc == projection.target_utc
                                      and result.requested_url == projection.original_url)
                if matches_projection:
                    actual = result.observed_at_utc
                    deviation = (actual - projection.target_utc).total_seconds()
                try:
                    if not matches_projection or self.artifact_store is None:
                        raise ValueError("projection mismatch or artifact verifier unavailable")
                    manifest = self.artifact_store.verify_evidence(request_id, str(result.observation_id))
                    source = self.artifact_store.get_manifest(manifest["provenance_reference"])
                    if (manifest["artifact_reference"] != result.artifact_reference
                            or manifest["artifact_sha256"] != result.artifact_sha256
                            or manifest["byte_size"] != result.artifact_size
                            or manifest["observation_type"] != result.observation_type.value
                            or manifest["provenance_reference"] != result.provenance_reference
                            or source.get("provider_id") != result.provider_id
                            or source.get("provider_version") != result.provider_version
                            or source.get("authorization_reference") != result.authorization_reference
                            or source.get("requested_url") != result.requested_url):
                        raise ValueError("provider metadata mismatch")
                    integrity = "PASS"
                except (OSError, ValueError, KeyError, TypeError):
                    findings.append("provider artifact or provenance could not be verified")
                if integrity == "FAIL":
                    outcome = "INTEGRITY_FAILURE"
                else:
                    if not projection.window_start_utc <= actual <= projection.window_end_utc:
                        findings.append("actual capture timestamp is outside the frozen capture window")
                    if (result.observation_type in {ObservationType.BROWSER_SCREENSHOT, ObservationType.HTTP_DOCUMENT,
                                                     ObservationType.MANUAL_SCREENSHOT} and result.final_url
                            and self._urls_differ(projection.original_url, result.final_url)):
                        findings.append("final URL differs from projected request URL")
                    outcome = "RECONCILED_WITH_DIFFERENCES" if findings else "RECONCILED"
        record = ReconciliationRecord(uuid4(), request_id, projection.projection_id, None,
            projection.algorithm_version, actual, projection.target_utc, actual, deviation, integrity,
            tuple(projection.evidence_references), outcome, tuple(findings), failure, self.RULES_VERSION, provenance)
        return self._persist(record, "ProjectionReconciled", tuple(sorted(causal, key=str)))

    def _persist(self, record: ReconciliationRecord, event_type: str,
                 causal_predecessors: tuple) -> ReconciliationRecord:
        prior = self.event_store.list_reconciliations(record.request_id)
        current_document = record.to_payload()
        current_document.pop("reconciliation_id", None)
        if prior:
            previous_document = prior[-1].to_payload()
            previous_document.pop("reconciliation_id", None)
            if previous_document == current_document:
                return prior[-1]
        # Concurrent callers observing the same predecessor and result compete
        # for the same unique store key. A later state change gets a new key.
        key_input = json.dumps(current_document, sort_keys=True, separators=(",", ":"))
        digest = hashlib.sha256(key_input.encode("utf-8")).hexdigest()
        predecessor = str(prior[-1].reconciliation_id) if prior else "initial"
        idempotency_key = f"reconciliation:{predecessor}:{digest}"
        now = self.clock.now_utc()
        envelope = EventEnvelope(
            uuid4(), event_type, record.request_id, 1, now, record.to_payload(),
            record.request_id, causation_id=causal_predecessors[0] if causal_predecessors else None,
            idempotency_key=idempotency_key,
        )
        try:
            self.event_store.append_many((EventWrite(
                envelope, causal_predecessors=causal_predecessors, reconciliation=record,
            ),))
        except IdempotencyConflict:
            for saved in reversed(self.event_store.list_reconciliations(record.request_id)):
                saved_document = saved.to_payload()
                saved_document.pop("reconciliation_id", None)
                if saved_document == current_document:
                    return saved
            raise
        return record
