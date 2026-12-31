"""Window-gated provider selection and execution with a durable one-shot claim."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import asyncio
import hashlib
from uuid import uuid4

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.provider_contracts import ObservationType, ProviderEvidence
from tmo.domain.observation_result import ObservationResult, ResultStatus
from tmo.domain.temporal import require_aware_utc, CaptureWindow
from tmo.infrastructure.capture_fence import CaptureFence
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
    normalized: ObservationResult | None = None


class ObservationOrchestrator:
    """A claim is never automatically retried, including after process interruption."""
    def __init__(self, store, planner, adapters, *, clock=None):
        self.store, self.planner, self.adapters = store, planner, adapters
        self.clock = clock or SystemPhysicalClock()
        self.fence = CaptureFence(store, self.clock)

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
            return OrchestrationResult(capture_id, status, reused=True, normalized=self.store.get_provider_result(capture_id))
        if terminal.event_type != "ProviderObservationRecorded":
            return OrchestrationResult(capture_id, terminal.payload["status"], reused=True,
                                       normalized=self.store.get_provider_result(capture_id))
        data = dict(terminal.payload["evidence"])
        data["observation_type"] = ObservationType(data["observation_type"])
        data["observed_at_utc"] = datetime.fromisoformat(data["observed_at_utc"])
        return OrchestrationResult(capture_id, terminal.payload["status"], ProviderEvidence(**data), True,
                                   self.store.get_provider_result(capture_id))

    def _unavailable(self, request, projection, reason, *, provider_id=None, version=None, status=None):
        return ObservationResult(uuid4(), request.capture_id, projection.projection_id, request.target_utc,
            ObservationType.UNAVAILABLE, ResultStatus.UNAVAILABLE, request.requested_url,
            provider_id=provider_id, provider_version=version, response_status=status, failure_reason=reason)

    def _normalized(self, request, projection, evidence, provenance, size):
        kind = evidence.observation_type
        status = ResultStatus.DISCOVERED if kind == ObservationType.SEARCH_DISCOVERY else ResultStatus.OBSERVED
        final_url = (provenance.get("final_url") or provenance.get("api_endpoint")
                     or provenance.get("search_endpoint"))
        response_status = provenance.get("main_document_status", provenance.get("status"))
        content_type = ("image/png" if kind in {ObservationType.BROWSER_SCREENSHOT, ObservationType.MANUAL_SCREENSHOT}
                        else "application/json" if kind in {ObservationType.STRUCTURED_API_OBSERVATION,
                             ObservationType.SEARCH_DISCOVERY} else provenance.get("headers", {}).get("content-type"))
        return ObservationResult(uuid4(), request.capture_id, projection.projection_id, request.target_utc,
            kind, status, request.requested_url, evidence.provider_id, evidence.provider_version, final_url,
            evidence.observed_at_utc, response_status, content_type, evidence.artifact_reference,
            evidence.artifact_sha256, size, evidence.provenance_reference, evidence.authorization_reference)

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
                if event.payload.get("scope") == "SUBRESOURCE":
                    continue
                failures.append(ProviderFailure("legacy", str(event.payload.get("category", "UNKNOWN")),
                                                True, event.payload.get("http_status")))
            elif event.event_type in {"CaptureDue", "CaptureStarted", "CaptureCompleted", "ProviderHttpStarted",
                                      "ManualEvidenceImported", "FactualCaptureFenceClaimed"}:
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
        unavailable = None
        if not plan.selected_provider:
            unavailable = self._unavailable(request, projection, "NO_AUTHORIZED_COMPATIBLE_PROVIDER")
            payload["normalized_result"] = unavailable.to_payload()
        projection_event = next((e for e in self._history(request.capture_id)
                                 if e.event_type == "ProjectionGenerated"
                                 and e.payload.get("projection_id") == str(projection.projection_id)), None)
        if projection_event is None:
            raise ValueError("persisted projection has no causal event")
        decision = self._event(request.capture_id, "ProviderSelectionDecided", payload, cause=projection_event.event_id,
                               key=f"provider-selection:{request.capture_id}")
        writes = [EventWrite(decision, provider_result=unavailable)]
        if not plan.selected_provider:
            prior_denial = next((e for e in reversed(self._history(request.capture_id))
                if e.event_type == "AccessFailureClassified" and e.payload.get("http_status") in {401, 403}
                and e.payload.get("scope") != "SUBRESOURCE"), None)
            if prior_denial:
                info = prior_denial.payload
                failure = AccessFailure(info["http_status"], info.get("endpoint") or request.requested_url,
                    redirects=tuple(info.get("redirect_origins", ())), headers=info.get("response_headers", {}),
                    scope=info.get("scope", "REQUESTED_RESOURCE"))
                strategy = self.planner.evaluate_failure(request, resources, "legacy", failure)
                strategy["decision_timestamp_utc"] = self.clock.now_utc().isoformat()
                strategy["prior_failure_event_id"] = str(prior_denial.event_id)
                evaluated = self._event(request.capture_id, "ProviderFailureStrategyEvaluated", strategy,
                    cause=decision.event_id, key=f"provider-failure-strategy:{request.capture_id}")
                writes.append(EventWrite(evaluated, (decision.event_id, prior_denial.event_id)))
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
            return OrchestrationResult(request.capture_id, "OBSERVATION_UNAVAILABLE", normalized=unavailable)
        provider = self.adapters.get(plan.selected_provider)
        admission = HostAdmission(self.store, self.clock, default_interval=plan.min_interval_seconds)
        rate_endpoint = f"source-rate:{plan.source_id}"
        reservation = None
        invoked = False
        fence_token = None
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
            fence_token = self.fence.claim(request.capture_id, plan.selected_provider,
                CaptureWindow(projection.window_start_utc, projection.window_end_utc), cause=claim.event_id)
            invoked = True
            with self.fence.activate(fence_token):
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
            normalized = self._normalized(request, projection, evidence, provenance, len(content))
            data = {"capture_id": evidence.capture_id, "provider_id": evidence.provider_id,
                    "provider_version": evidence.provider_version, "observation_type": evidence.observation_type.value,
                    "observed_at_utc": evidence.observed_at_utc.isoformat(),
                    "authorization_reference": evidence.authorization_reference,
                    "artifact_reference": evidence.artifact_reference, "artifact_sha256": evidence.artifact_sha256,
                    "provenance_reference": evidence.provenance_reference}
            media_manifest = provider.stage_artifact(evidence, str(normalized.observation_id))
            self.fence.stage(fence_token, {"normalized_result": normalized.to_payload(), "evidence": data,
                                           "media_manifest": media_manifest})
        except BaseException as error:
            known = not invoked or (isinstance(error, AccessFailure) and error.status is not None)
            status = "OBSERVATION_UNAVAILABLE" if known else "EXECUTION_UNCERTAIN"
            unavailable = self._unavailable(request, projection, type(error).__name__,
                provider_id=plan.selected_provider, version=provider.provider_version,
                status=getattr(error, "status", None)) if known else None
            failure_payload = {"status": status, "provider_id": plan.selected_provider,
                               "error_class": type(error).__name__, "http_status": getattr(error, "status", None)}
            if unavailable:
                failure_payload["normalized_result"] = unavailable.to_payload()
            event = self._event(request.capture_id,
                "ProviderExecutionFailed" if known else "ProviderExecutionUncertain",
                failure_payload,
                cause=claim.event_id, key=f"provider-terminal:{request.capture_id}")
            writes = [EventWrite(event, provider_result=unavailable)]
            if isinstance(error, AccessFailure):
                strategy = self.planner.evaluate_failure(request, resources, plan.selected_provider, error)
                strategy["decision_timestamp_utc"] = self.clock.now_utc().isoformat()
                evaluated = self._event(request.capture_id, "ProviderFailureStrategyEvaluated", strategy,
                    cause=event.event_id, key=f"provider-failure-strategy:{request.capture_id}")
                writes.append(EventWrite(evaluated, (event.event_id,)))
            self.store.append_many(tuple(writes))
            if fence_token is not None:
                self.fence.finish(fence_token, "FAILED" if known else "UNCERTAIN")
            if not isinstance(error, Exception):
                raise
            return OrchestrationResult(request.capture_id, status, normalized=unavailable)
        finally:
            if reservation is not None:
                admission.release(request.capture_id, str(claim.event_id), rate_endpoint, reservation)
        completed = self._event(request.capture_id, "ProviderObservationRecorded",
            {"status": normalized.result_status.value, "evidence": data, "normalized_result": normalized.to_payload()}, cause=claim.event_id,
            key=f"provider-terminal:{request.capture_id}")
        self.store.append_many((EventWrite(completed, provider_result=normalized),))
        self.fence.finish(fence_token, "COMPLETED")
        return OrchestrationResult(request.capture_id, normalized.result_status.value, evidence, normalized=normalized)
