import asyncio
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tmo.application.observation_orchestrator import ObservationOrchestrator
from tmo.application.projection_service import ProjectionService
from tmo.application.source_planning import SourceAdapterRegistry, SourceCapabilityRegistry, SourcePlanner
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.provider_contracts import AuthorizationState, ObservationType as Kind, ProviderCapabilities, ProviderRequest
from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability
from tmo.domain.temporal import CaptureRequest
from tmo.infrastructure.access_resilience import AccessFailure
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.base import AuthorizedProvider
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


class FixtureProvider(AuthorizedProvider):
    provider_id = "fixture"
    capabilities = ProviderCapabilities(frozenset({Kind.HTTP_DOCUMENT}), ("Local fixture",), False,
                                        ("Test permit",), ("sha256",))

    def __init__(self, authorize, artifacts):
        super().__init__(authorize, artifacts)
        self.calls = 0
        self.started = asyncio.Event()
        self.resume = None
        self.failure = None

    async def observe(self, request):
        self.calls += 1
        self.started.set()
        if self.resume:
            await self.resume.wait()
        if self.failure:
            raise self.failure
        reference = self.require_authorized(request.requested_url, request.required_type)
        return self.record(request, request.required_type, self.clock.now_utc(), reference, b"local fixture",
                           {"requested_url": request.requested_url, "final_url": request.requested_url,
                            "method": "GET", "status": 200})


class OrchestratorTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.path = root / "events.sqlite3"
        self.store = SQLiteEventStore(self.path)
        self.clock = SystemPhysicalClock()
        self.url = "https://example.org/page"
        now = datetime.now(timezone.utc)
        self.capture = CaptureRequest.create(self.url, now - timedelta(days=1), now)
        ProjectionService(self.store).commit_request(self.capture)
        self.request = ProviderRequest(str(self.capture.request_id), self.url, now, Kind.HTTP_DOCUMENT)
        self.sources = SourceCapabilityRegistry(
            [SourceCapability("source", "https://example.org", "fixture", "1", Kind.HTTP_DOCUMENT,
                              TechnicalCapability.SOURCE_ADDRESSABLE, 1, 0, 60)],
            [SourceAuthorization("source", "fixture", Kind.HTTP_DOCUMENT, self.url, False,
                                 AuthorizationState.VERIFIED, "test-permit", retention_seconds=60)], clock=self.clock)
        self.provider = FixtureProvider(self.sources.authorizer("fixture"), ProviderArtifactStore(root / "blobs"))
        self.adapters = SourceAdapterRegistry([self.provider])
        self.planner = SourcePlanner(self.sources, self.adapters, clock=self.clock)
        self.orchestrator = ObservationOrchestrator(self.store, self.planner, self.adapters, clock=self.clock)

    async def test_success_reopen_and_replay_without_execution(self):
        result = await self.orchestrator.observe(self.request)
        self.assertEqual(result.status, "OBSERVED")
        self.assertEqual(result.normalized.result_status.value, "OBSERVED")
        reopened = ObservationOrchestrator(SQLiteEventStore(self.path), self.planner, self.adapters)
        repeated = await reopened.observe(self.request)
        self.assertTrue(repeated.reused)
        self.assertEqual(repeated.evidence, result.evidence)
        self.assertEqual(reopened.store.get_provider_result(self.request.capture_id), result.normalized)
        self.assertEqual(self.provider.calls, 1)
        manifest = reopened.fence.recover_media(self.request.capture_id, self.provider.artifacts)
        self.assertEqual(manifest["observation_id"], str(result.normalized.observation_id))
        self.assertEqual(reopened.fence.recover_media(self.request.capture_id, self.provider.artifacts), manifest)
        self.assertEqual(reopened.fence.inspect(self.request.capture_id)["state"], "COMPLETED")
        with self.assertRaises(ValueError):
            await reopened.observe(replace(self.request, required_type=Kind.BROWSER_SCREENSHOT))
        events = [e.envelope for e in self.store.list_events()]
        self.assertEqual(sum(e.event_type == "ProviderExecutionClaimed" for e in events), 1)
        decision = next(e for e in events if e.event_type == "ProviderSelectionDecided")
        self.assertEqual(decision.payload["target_utc"], self.request.target_utc.isoformat())
        self.assertEqual(decision.payload["authorization_references"], ["test-permit"])
        self.assertEqual(self.store.get_projection_for_request(self.request.capture_id).target_utc, self.request.target_utc)

    async def test_reconciliation_requires_matching_type_and_verified_media(self):
        from tmo.application.reconciliation import ReconciliationService
        result = await self.orchestrator.observe(self.request)
        service = ReconciliationService(self.store, artifact_store=self.provider.artifacts)
        record = service.reconcile(self.request.capture_id)
        self.assertEqual(record.outcome, "RECONCILED")
        self.assertEqual(record.provider_evidence.observation_id, result.normalized.observation_id)
        self.assertEqual(record.provider_evidence.observation_type, Kind.HTTP_DOCUMENT.value)
        reopened = SQLiteEventStore(self.path)
        self.assertEqual(reopened.get_reconciliation(record.reconciliation_id), record)
        self.assertEqual(service.reconcile(self.request.capture_id), record)
        mismatch = service.reconcile(self.request.capture_id, required_type=Kind.BROWSER_SCREENSHOT)
        self.assertEqual(mismatch.outcome, "OBSERVATION_UNAVAILABLE")
        self.assertEqual(mismatch.provider_evidence.required_type, Kind.BROWSER_SCREENSHOT.value)
        missing_verifier = ReconciliationService(reopened).reconcile(self.request.capture_id)
        self.assertEqual(missing_verifier.outcome, "INTEGRITY_FAILURE")
        from unittest.mock import patch
        wrong_target = replace(result.normalized, target_utc=result.normalized.target_utc + timedelta(seconds=1))
        with patch.object(self.store, "get_provider_result", return_value=wrong_target):
            wrong = service.reconcile(self.request.capture_id)
        self.assertEqual(wrong.outcome, "INTEGRITY_FAILURE")
        self.assertIsNone(wrong.actual_capture_timestamp_utc)
        self.assertIsNone(wrong.temporal_deviation_seconds)
        path = self.provider.artifacts._path(result.normalized.artifact_reference)
        path.write_bytes(b"tampered")
        damaged = service.reconcile(self.request.capture_id)
        self.assertEqual(damaged.outcome, "INTEGRITY_FAILURE")
        self.assertEqual(damaged.observation_integrity_status, "FAIL")
        self.assertEqual(self.provider.calls, 1)

    async def test_concurrent_claim_and_restart_uncertainty(self):
        self.provider.resume = asyncio.Event()
        task = asyncio.create_task(self.orchestrator.observe(self.request))
        await self.provider.started.wait()
        reopened = ObservationOrchestrator(SQLiteEventStore(self.path), self.planner, self.adapters)
        result = await reopened.observe(self.request)
        self.assertEqual(result.status, "EXECUTION_UNCERTAIN")
        self.assertTrue(result.reused)
        self.provider.resume.set()
        self.assertEqual((await task).status, "OBSERVED")
        self.assertEqual(self.provider.calls, 1)

    async def test_denial_and_unknown_failure_never_retry(self):
        cap = next(iter(self.sources._capabilities.values()))
        grant = next(iter(self.sources._authorizations.values()))
        self.sources.register_capability(replace(cap, adapter_id="alternative", priority=2))
        self.sources.set_authorization(replace(grant, adapter_id="alternative"))
        alternative = FixtureProvider(self.sources.authorizer("alternative"), self.provider.artifacts)
        alternative.provider_id = "alternative"
        self.adapters.register(alternative)
        self.provider.failure = AccessFailure(403, self.url)
        self.assertEqual((await self.orchestrator.observe(self.request)).status, "OBSERVATION_UNAVAILABLE")
        self.assertEqual(self.store.get_provider_result(self.request.capture_id).response_status, 403)
        self.assertTrue((await self.orchestrator.observe(self.request)).reused)
        self.assertEqual(self.provider.calls, 1)
        strategies = [e.envelope for e in self.store.list_events()
                      if e.envelope.aggregate_id == self.request.capture_id
                      and e.envelope.event_type == "ProviderFailureStrategyEvaluated"]
        self.assertEqual(len(strategies), 1)
        self.assertEqual(strategies[0].payload["disposition"], "ACCESS_DENIED")
        self.assertFalse(strategies[0].payload["automatic_switch"])
        self.assertEqual(strategies[0].payload["alternatives"][0]["status"], "REVIEW_REQUIRED")
        self.assertEqual(alternative.calls, 0)

    async def test_bad_evidence_is_uncertain(self):
        original = self.provider.observe
        async def invalid(request):
            return replace(await original(request), capture_id="other")
        self.provider.observe = invalid
        self.assertEqual((await self.orchestrator.observe(self.request)).status, "EXECUTION_UNCERTAIN")
        self.assertEqual((await self.orchestrator.observe(self.request)).status, "EXECUTION_UNCERTAIN")
        self.assertEqual(self.provider.calls, 1)

    async def test_unavailable_and_immutable_target(self):
        with self.assertRaises(ValueError):
            await self.orchestrator.observe(replace(self.request, target_utc=self.request.target_utc + timedelta(seconds=1)))
        self.sources._authorizations.clear()
        result = await self.orchestrator.observe(self.request)
        self.assertEqual(result.status, "OBSERVATION_UNAVAILABLE")
        self.assertEqual(result.normalized.observation_type, Kind.UNAVAILABLE)
        self.assertEqual(self.provider.calls, 0)
        self.assertTrue((await self.orchestrator.observe(self.request)).reused)

    async def test_legacy_denial_blocks_provider_switch(self):
        from tmo.domain.events import EventEnvelope
        from uuid import uuid4
        self.store.append(EventEnvelope(uuid4(), "AccessFailureClassified", self.request.capture_id, 1,
            self.clock.now_utc(), {"category": "FORBIDDEN_UNKNOWN_CAUSE", "http_status": 403}, self.request.capture_id))
        result = await self.orchestrator.observe(self.request)
        self.assertEqual(result.status, "OBSERVATION_UNAVAILABLE")
        self.assertEqual(self.provider.calls, 0)
