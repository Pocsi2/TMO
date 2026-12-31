from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from tmo.application.source_planning import (
    PlanningResources, ProviderFailure, SourceAdapterRegistry, SourceCapabilityRegistry, SourcePlanner,
)
from tmo.domain.provider_contracts import AuthorizationState as Auth, ObservationType as Kind, ProviderRequest
from tmo.domain.source_policy import SourceAuthorization, SourceCapability, TechnicalCapability as Tech, source_origin
from tmo.domain.provider_contracts import ProviderCapabilities


class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)

    def now_utc(self):
        return self.now


class Adapter:
    provider_version = "1"

    def __init__(self, name, kind, healthy=True):
        self.provider_id, self.healthy = name, healthy
        self.capabilities = ProviderCapabilities(frozenset({kind}), ("Fixture only",), False,
                                                 ("Explicit permission",), ("source",))

    def health_check(self):
        return self.healthy

    def authorization_endpoints(self, request):
        return (request.requested_url,)


class SourcePlanningTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.url = "https://example.org/page"
        self.cap = SourceCapability("source", "https://example.org", "browser", "1",
            Kind.BROWSER_SCREENSHOT, Tech.SOURCE_ADDRESSABLE, 1, 2, 100)
        self.grant = SourceAuthorization("source", "browser", Kind.BROWSER_SCREENSHOT,
            "https://example.org/", True, Auth.VERIFIED, "permit", retention_seconds=60)
        self.sources = SourceCapabilityRegistry([self.cap], [self.grant], clock=self.clock)
        self.adapters = SourceAdapterRegistry([Adapter("browser", Kind.BROWSER_SCREENSHOT)])
        self.planner = SourcePlanner(self.sources, self.adapters, clock=self.clock)
        self.request = ProviderRequest("capture", self.url, self.clock.now, Kind.BROWSER_SCREENSHOT)

    def test_selection_and_constraints_are_explicit(self):
        plan = self.planner.plan(self.request)
        self.assertEqual(plan.selected_provider, "browser")
        self.assertEqual(plan.authorization_reference, "permit")
        self.assertEqual(plan.retention_seconds, 60)
        self.assertEqual(plan.min_interval_seconds, 2)
        self.assertEqual(plan.decision_timestamp_utc, self.clock.now)
        self.assertEqual(self.sources.authorizer("browser")(self.url, Kind.BROWSER_SCREENSHOT).state, Auth.VERIFIED)
        self.assertEqual(self.planner.plan(self.request, PlanningResources(browser_workers=0)).status,
                         "OBSERVATION_UNAVAILABLE")

    def test_capability_does_not_grant_permission(self):
        self.sources.set_authorization(replace(self.grant, state=Auth.REQUIRED, evidence_reference=None))
        self.assertIsNone(self.planner.plan(self.request).selected_provider)
        self.sources.set_authorization(replace(self.grant, retention_seconds=0))
        self.assertEqual(self.sources.check("browser", self.url, Kind.BROWSER_SCREENSHOT).state, Auth.REQUIRED)
        self.sources.set_authorization(replace(self.grant, expires_at_utc=self.clock.now))
        self.assertEqual(self.sources.check("browser", self.url, Kind.BROWSER_SCREENSHOT).state, Auth.REQUIRED)

    def test_revocation_and_scope_fail_closed(self):
        with self.assertRaises(ValueError):
            replace(self.grant, scope_url=self.url, origin_wide=False)
        self.sources.set_authorization(replace(self.grant, state=Auth.REVOKED))
        self.assertEqual(self.sources.check("browser", self.url, Kind.BROWSER_SCREENSHOT).state, Auth.REVOKED)
        self.assertEqual(self.sources.check("browser", "https://other.org/", Kind.BROWSER_SCREENSHOT).state, Auth.UNKNOWN)

    def test_no_fallback_after_denial_or_uncertain_execution(self):
        for failure in (ProviderFailure("other", "FORBIDDEN_UNKNOWN_CAUSE", execution_uncertain=False),
                        ProviderFailure("other", "HTTP_ERROR", execution_uncertain=False, http_status=403),
                        ProviderFailure("other", "TIMEOUT", execution_uncertain=True)):
            plan = self.planner.plan(self.request, failures=(failure,))
            self.assertIsNone(plan.selected_provider)
            self.assertIn(("browser", "RECOVERY_REVIEW_REQUIRED"), plan.rejected_providers)

    def test_deterministic_priority_and_exact_type(self):
        self.sources.register_capability(replace(self.cap, adapter_id="alpha"))
        self.sources.set_authorization(replace(self.grant, adapter_id="alpha", evidence_reference="alpha-permit"))
        self.adapters.register(Adapter("alpha", Kind.BROWSER_SCREENSHOT))
        self.assertEqual(self.planner.plan(self.request).selected_provider, "alpha")
        self.assertEqual(self.planner.plan(self.request).rejected_providers, (("browser", "LOWER_PRIORITY"),))
        wrong = replace(self.request, required_type=Kind.STRUCTURED_API_OBSERVATION)
        self.assertIsNone(self.planner.plan(wrong).selected_provider)

    def test_technical_resource_and_health_limits(self):
        cap = replace(self.cap, adapter_id="future", technical=Tech.UNSUPPORTED_FUTURE)
        self.sources.register_capability(cap)
        self.adapters.register(Adapter("future", Kind.BROWSER_SCREENSHOT))
        self.adapters.get("browser").healthy = False
        plan = self.planner.plan(self.request)
        self.assertIn(("future", "TECHNICALLY_UNSUPPORTED"), plan.rejected_providers)
        self.assertIn(("browser", "PROVIDER_UNHEALTHY"), plan.rejected_providers)
        self.assertIsNone(plan.selected_provider)

    def test_invalid_and_duplicate_declarations(self):
        with self.assertRaises(ValueError):
            self.sources.register_capability(self.cap)
        with self.assertRaises(ValueError):
            self.adapters.register(Adapter("browser", Kind.BROWSER_SCREENSHOT))
        for url in ("https://user:secret@example.org/", "https://example.org/?token=x", "file:///tmp/a"):
            with self.assertRaises(ValueError):
                source_origin(url)
        self.assertEqual(source_origin("https://EXAMPLE.org:443/page"), "https://example.org")

    def test_exact_api_scope_and_physical_operator(self):
        api = replace(self.cap, adapter_id="api", observation_type=Kind.STRUCTURED_API_OBSERVATION)
        manual = replace(self.cap, adapter_id="manual", observation_type=Kind.MANUAL_SCREENSHOT,
                         technical=Tech.PHYSICAL_ONLY)
        for cap in (api, manual):
            self.sources.register_capability(cap)
            self.adapters.register(Adapter(cap.adapter_id, cap.observation_type))
            self.sources.set_authorization(SourceAuthorization("source", cap.adapter_id, cap.observation_type,
                self.url, False, Auth.VERIFIED, "scoped-permit", retention_seconds=50))
        api_request = replace(self.request, required_type=Kind.STRUCTURED_API_OBSERVATION)
        self.assertEqual(self.planner.plan(api_request).selected_provider, "api")
        self.assertIsNone(self.planner.plan(replace(api_request, requested_url=self.url + "/other")).selected_provider)
        manual_request = replace(self.request, required_type=Kind.MANUAL_SCREENSHOT)
        self.assertIsNone(self.planner.plan(manual_request).selected_provider)
        self.assertEqual(self.planner.plan(manual_request, PlanningResources(manual_operator_available=True)).selected_provider,
                         "manual")

    def test_denial_evaluation_never_grants_automatic_switch(self):
        from tmo.infrastructure.access_resilience import AccessFailure
        for name, authorized in (("alternative", True), ("unknown", False)):
            self.sources.register_capability(replace(self.cap, adapter_id=name, priority=2))
            if authorized:
                self.sources.set_authorization(replace(self.grant, adapter_id=name))
            self.adapters.register(Adapter(name, Kind.BROWSER_SCREENSHOT))
        failure = AccessFailure(403, self.url, scope="MAIN_DOCUMENT",
                                headers={"x-request-id": "request-123", "set-cookie": "secret"})
        decision = self.planner.evaluate_failure(self.request, PlanningResources(), "browser", failure)
        alternatives = {item["provider_id"]: item for item in decision["alternatives"]}
        self.assertFalse(decision["automatic_switch"])
        self.assertEqual(decision["disposition"], "ACCESS_DENIED")
        self.assertEqual(alternatives["alternative"]["status"], "REVIEW_REQUIRED")
        self.assertEqual(alternatives["unknown"]["status"], "INELIGIBLE")
        self.assertNotIn("secret", str(decision))
        sub = self.planner.evaluate_failure(self.request, PlanningResources(), "browser",
                                           AccessFailure(403, self.url, scope="SUBRESOURCE"))
        self.assertEqual(sub["decision"], "PRIMARY_UNAFFECTED")
        self.assertTrue(all(a["status"] == "NOT_APPLICABLE" for a in sub["alternatives"]))

    def test_pre_execution_failure_can_select_an_authorized_alternative(self):
        self.sources.register_capability(replace(self.cap, adapter_id="alternative", priority=2))
        self.sources.set_authorization(replace(self.grant, adapter_id="alternative"))
        self.adapters.register(Adapter("alternative", Kind.BROWSER_SCREENSHOT))
        plan = self.planner.plan(self.request, failures=(ProviderFailure("browser", "NOT_STARTED",
                                                                          execution_uncertain=False),))
        self.assertEqual(plan.selected_provider, "alternative")

    def test_api_endpoint_alias_requires_separate_permission(self):
        cap = replace(self.cap, adapter_id="api", observation_type=Kind.STRUCTURED_API_OBSERVATION,
                      endpoint_origins=("https://api.example.org",))
        self.sources.register_capability(cap)
        self.sources.set_authorization(SourceAuthorization("source", "api", cap.observation_type,
            self.url, False, Auth.VERIFIED, "page-permit", retention_seconds=50))
        endpoint = "https://api.example.org/data"
        adapter = Adapter("api", cap.observation_type)
        adapter.authorization_endpoints = lambda request: (request.requested_url, endpoint)
        self.adapters.register(adapter)
        request = replace(self.request, required_type=cap.observation_type)
        self.assertIsNone(self.planner.plan(request).selected_provider)
        self.assertEqual(self.sources.check("api", endpoint, cap.observation_type).state, Auth.UNKNOWN)
        self.sources.set_authorization(SourceAuthorization("source", "api", cap.observation_type,
            endpoint, False, Auth.VERIFIED, "api-permit", retention_seconds=30))
        self.assertEqual(self.sources.check("api", endpoint, cap.observation_type).evidence_reference, "api-permit")
        plan = self.planner.plan(request)
        self.assertEqual(plan.selected_provider, "api")
        self.assertEqual(plan.retention_seconds, 30)
        self.assertEqual(plan.authorization_references, ("page-permit", "api-permit"))
        self.assertEqual(self.sources.check("browser", endpoint, Kind.BROWSER_SCREENSHOT).state, Auth.UNKNOWN)

    def test_policy_restart_and_revocation_persistence(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "policy.json"
            self.sources.save(path)
            restored = SourceCapabilityRegistry.load(path, clock=self.clock)
            self.assertEqual(restored.check("browser", self.url, Kind.BROWSER_SCREENSHOT).state, Auth.VERIFIED)
            restored.set_authorization(replace(self.grant, state=Auth.REVOKED))
            with self.assertRaises(FileExistsError):
                restored.save(path)
            restored.save(path, replace_existing=True)
            again = SourceCapabilityRegistry.load(path, clock=self.clock)
            self.assertEqual(again.check("browser", self.url, Kind.BROWSER_SCREENSHOT).state, Auth.REVOKED)
