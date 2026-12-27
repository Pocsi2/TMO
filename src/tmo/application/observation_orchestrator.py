"""Window-gated provider selection and execution with a durable one-shot claim."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import asyncio
import hashlib
from uuid import uuid4

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.provider_contracts import ObservationType, ProviderEvidence
from tmo.domain.temporal import require_aware_utc
from tmo.infrastructure.access_resilience import AccessFailure
from tmo.infrastructure.access_resilience.admission import HostAdmission
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict
from .source_planning import PlanningResources, ProviderFailure
from .evidence_validation import validate_evidence


@dataclass(frozen=True)
class OrchestrationResult:
    capture_id: str
    status: str
    evidence: ProviderEvidence | None = None
    reused: bool = False


class ObservationOrchestrator:
    """A claim is never automatically retried, including after process interruption."""
    def __init__(self, store, planner, adapters, *, clock=None):
        self.store, self.planner, self.adapters = store, planner, adapters
        self.clock = clock or SystemPhysicalClock()

    def _event(self, capture_id, kind, payload, *, cause=None, key=None):
        return EventEnvelope(uuid4(), kind, capture_id, 1, self.clock.now_utc(), payload,
                             capture_id, causation_id=cause, idempotency_key=key)

    def _history(self, capture_id):
        return tuple(e.envelope for e in self.store.list_events() if e.envelope.aggregate_id == capture_id)

    def _existing(self, capture_id, required_type):
        history = self._history(capture_id)
        decision = next((e for e in history if e.event_type == "ProviderSelectionDecided"), None)
        if decision is None:
            return None
        if decision.payload["required_type"] != required_type.value:
            raise ValueError("capture already has a decision for a different evidence type")
        terminal = next((e for e in reversed(history) if e.event_type in {
            "ProviderObservationRecorded", "ProviderExecutionFailed", "ProviderExecutionUncertain"
        }), None)
        if terminal is None:
            status = "OBSERVATION_UNAVAILABLE" if decision.payload["selected_provider"] is None else "EXECUTION_UNCERTAIN"
            return OrchestrationResult(capture_id, status, reused=True)
        if terminal.event_type != "ProviderObservationRecorded":
            return OrchestrationResult(capture_id, terminal.payload["status"], reused=True)
        data = dict(terminal.payload["evidence"])
        data["observation_type"] = ObservationType(data["observation_type"])
        data["observed_at_utc"] = datetime.fromisoformat(data["observed_at_utc"])
        return OrchestrationResult(capture_id, "OBSERVED", ProviderEvidence(**data), True)

    def _validate_projection(self, request):
        projection = self.store.get_projection_for_request(request.capture_id)
        if (projection is None or projection.original_url != request.requested_url
                or projection.target_utc != request.target_utc):
            raise ValueError("provider request must match the persisted immutable projection")
        return projection

    def _prior_failures(self, capture_id):
        failures = []
        for event in self._history(capture_id):
            if event.event_type == "AccessFailureClassified":
                failures.append(ProviderFailure("legacy", str(event.payload.get("category", "UNKNOWN")),
                                                True, event.payload.get("http_status")))
            elif event.event_type in {"CaptureDue", "CaptureStarted", "CaptureCompleted", "ProviderHttpStarted",
                                      "ManualEvidenceImported"}:
                failures.append(ProviderFailure("legacy", "PREVIOUS_EXECUTION", True))
        return tuple(failures)

    async def observe(self, request, resources=PlanningResources(), *, submission=None):
        projection = self._validate_projection(request)
        existing = self._existing(request.capture_id, request.required_type)
        if existing is not None:
            return existing
        now = require_aware_utc(self.clock.now_utc(), "now")
        if not projection.window_start_utc <= now <= projection.window_end_utc:
            raise TimeoutError("physical capture window has not opened or has closed")
        failures = self._prior_failures(request.capture_id)
        plan = self.planner.plan(request, resources, failures)
        payload = {"capture_id": request.capture_id, "projection_id": str(projection.projection_id),
                   "target_utc": request.target_utc.isoformat(), "required_type": request.required_type.value,
                   "selected_provider": plan.selected_provider, "rejected_providers": list(plan.rejected_providers),
                   "selection_policy_version": plan.selection_policy_version, "source_id": plan.source_id,
                   "authorization_reference": plan.authorization_reference,
                   "authorization_references": list(plan.authorization_references),
                   "decision_timestamp_utc": plan.decision_timestamp_utc.isoformat(),
                   "min_interval_seconds": plan.min_interval_seconds, "retention_seconds": plan.retention_seconds,
                   "prior_failure_categories": [f.category for f in failures],
                   "status": plan.status}
        projection_event = next((e for e in self._history(request.capture_id)
                                 if e.event_type == "ProjectionGenerated"
                                 and e.payload.get("projection_id") == str(projection.projection_id)), None)
        if projection_event is None:
            raise ValueError("persisted projection has no causal event")
        decision = self._event(request.capture_id, "ProviderSelectionDecided", payload, cause=projection_event.event_id,
                               key=f"provider-selection:{request.capture_id}")
        writes = [EventWrite(decision)]
        claim = None
        if plan.selected_provider:
            claim = self._event(request.capture_id, "ProviderExecutionClaimed",
                {"provider_id": plan.selected_provider, "target_utc": request.target_utc.isoformat()},
                cause=decision.event_id, key=f"provider-claim:{request.capture_id}")
            writes.append(EventWrite(claim))
        try:
            saved = self.store.append_many(writes)
        except IdempotencyConflict:
            existing = self._existing(request.capture_id, request.required_type)
            if existing is None:
                raise
            return existing
        if saved[0].envelope.event_id != decision.event_id:
            return self._existing(request.capture_id, request.required_type)
        if claim is None:
            return OrchestrationResult(request.capture_id, "OBSERVATION_UNAVAILABLE")
        provider = self.adapters.get(plan.selected_provider)
        admission = HostAdmission(self.store, self.clock, default_interval=plan.min_interval_seconds)
        rate_endpoint = f"source-rate:{plan.source_id}"
        reservation = None
        invoked = False
        try:
            while reservation is None:
                if self.clock.now_utc() > projection.window_end_utc:
                    raise TimeoutError("source admission window closed")
                reservation, delay = admission.reserve(request.capture_id, str(claim.event_id),
                                                         rate_endpoint, projection.window_end_utc)
                if reservation is None:
                    await asyncio.sleep(min(delay, 1))
            if self.clock.now_utc() > projection.window_end_utc:
                raise TimeoutError("source admission window closed")
            # Recheck permission immediately before invoking the adapter.
            fresh = self.planner.plan(request, resources, failures)
            if (fresh.selected_provider != plan.selected_provider
                    or fresh.authorization_references != plan.authorization_references
                    or fresh.min_interval_seconds != plan.min_interval_seconds
                    or fresh.retention_seconds != plan.retention_seconds):
                raise PermissionError("source policy changed after selection")
            if submission is not None and request.required_type != ObservationType.MANUAL_SCREENSHOT:
                raise ValueError("manual submission supplied for a non-manual provider")
            if submission is None and request.required_type == ObservationType.MANUAL_SCREENSHOT:
                raise ValueError("manual evidence requires an explicit submission")
            invoked = True
            if request.required_type == ObservationType.MANUAL_SCREENSHOT:
                evidence = await provider.observe(request, submission)
            else:
                evidence = await provider.observe(request)
            if (evidence.capture_id != request.capture_id or evidence.provider_id != plan.selected_provider
                    or evidence.provider_version != provider.provider_version
                    or evidence.observation_type != request.required_type
                    or evidence.authorization_reference not in plan.authorization_references):
                raise ValueError("provider evidence does not match the selected request")
            if not projection.window_start_utc <= evidence.observed_at_utc <= projection.window_end_utc:
                raise ValueError("provider observation is outside the original capture window")
            if evidence.observed_at_utc > self.clock.now_utc():
                raise ValueError("provider observation timestamp is in the future")
            if not evidence.artifact_reference or not evidence.artifact_sha256 or not evidence.provenance_reference:
                raise ValueError("provider evidence requires stored artifact and provenance references")
            content = provider.retrieve_artifact(evidence.artifact_reference)
            if hashlib.sha256(content).hexdigest() != evidence.artifact_sha256:
                raise ValueError("provider artifact integrity verification failed")
            provenance = provider.get_provenance(evidence)
            if (provenance.get("capture_id") != request.capture_id
                    or provenance.get("provider_id") != plan.selected_provider
                    or provenance.get("provider_version") != provider.provider_version
                    or provenance.get("authorization_reference") != evidence.authorization_reference
                    or provenance.get("requested_url") != request.requested_url
                    or provenance.get("observation_type") != request.required_type.value
                    or provenance.get("artifact_sha256") != evidence.artifact_sha256):
                raise ValueError("provider provenance does not match evidence")
            validate_evidence(request.required_type, evidence, provenance, content)
            data = {"capture_id": evidence.capture_id, "provider_id": evidence.provider_id,
                    "provider_version": evidence.provider_version, "observation_type": evidence.observation_type.value,
                    "observed_at_utc": evidence.observed_at_utc.isoformat(),
                    "authorization_reference": evidence.authorization_reference,
                    "artifact_reference": evidence.artifact_reference, "artifact_sha256": evidence.artifact_sha256,
                    "provenance_reference": evidence.provenance_reference}
        except BaseException as error:
            known = not invoked or (isinstance(error, AccessFailure) and error.status is not None)
            status = "OBSERVATION_UNAVAILABLE" if known else "EXECUTION_UNCERTAIN"
            event = self._event(request.capture_id,
                "ProviderExecutionFailed" if known else "ProviderExecutionUncertain",
                {"status": status, "provider_id": plan.selected_provider,
                 "error_class": type(error).__name__, "http_status": getattr(error, "status", None)},
                cause=claim.event_id, key=f"provider-terminal:{request.capture_id}")
            self.store.append(event)
            if not isinstance(error, Exception):
                raise
            return OrchestrationResult(request.capture_id, status)
        finally:
            if reservation is not None:
                admission.release(request.capture_id, str(claim.event_id), rate_endpoint, reservation)
        completed = self._event(request.capture_id, "ProviderObservationRecorded",
            {"status": "OBSERVED", "evidence": data}, cause=claim.event_id,
            key=f"provider-terminal:{request.capture_id}")
        self.store.append(completed)
        return OrchestrationResult(request.capture_id, "OBSERVED", evidence)
