from dataclasses import FrozenInstanceError, replace
from datetime import datetime, timezone
import unittest

from tmo.domain.provider_contracts import (
    AuthorizationCheck, AuthorizationState, ObservationType as Kind, ProviderCapabilities,
    ProviderEvidence, ProviderRequest,
)


class ProviderContractTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
        self.capabilities = ProviderCapabilities(
            frozenset({Kind.STRUCTURED_API_OBSERVATION}), ("No rendered page",), True,
            ("Scoped API permission",), ("endpoint", "retrieved_at"),
        )

    def test_exact_evidence_compatibility(self):
        self.assertTrue(self.capabilities.supports(Kind.STRUCTURED_API_OBSERVATION))
        self.assertFalse(self.capabilities.supports(Kind.BROWSER_SCREENSHOT))
        self.assertFalse(self.capabilities.supports(Kind.MANUAL_SCREENSHOT))
        self.assertFalse(self.capabilities.supports(Kind.SEARCH_DISCOVERY))
        self.assertFalse(self.capabilities.can_produce_screenshot)
        self.assertTrue(self.capabilities.can_retrieve_structured_data)
        browser = replace(self.capabilities, observation_types=frozenset({Kind.BROWSER_SCREENSHOT}))
        self.assertTrue(browser.can_produce_screenshot)
        self.assertFalse(browser.supports(Kind.MANUAL_SCREENSHOT))

    def test_capability_declarations_required_and_frozen(self):
        for changes in ({"observation_types": frozenset()}, {"observation_types": {Kind.UNAVAILABLE}},
                        {"limitations": ()}, {"authorization_requirements": (" ",)},
                        {"provenance_fields": ()}):
            with self.assertRaises(ValueError):
                replace(self.capabilities, **changes)
        with self.assertRaises(FrozenInstanceError):
            self.capabilities.requires_authentication = False

    def test_authorization_is_separate_and_requires_reference(self):
        self.assertEqual(AuthorizationCheck(AuthorizationState.UNKNOWN).state, AuthorizationState.UNKNOWN)
        with self.assertRaises(ValueError):
            AuthorizationCheck(AuthorizationState.VERIFIED)
        self.assertEqual(AuthorizationCheck(AuthorizationState.VERIFIED, "permit-1").evidence_reference, "permit-1")

    def test_request_requires_aware_target_and_concrete_type(self):
        request = ProviderRequest("capture-1", "https://example.org/", self.now, Kind.BROWSER_SCREENSHOT)
        with self.assertRaises(ValueError):
            replace(request, target_utc=datetime(2026, 1, 1))
        with self.assertRaises(ValueError):
            replace(request, required_type=Kind.UNAVAILABLE)

    def test_screenshot_reference_and_digest_are_required(self):
        evidence = ProviderEvidence("capture-1", "browser", "1", Kind.BROWSER_SCREENSHOT,
                                    self.now, "permit-1", "local-artifact", "a" * 64)
        for changes in ({"artifact_reference": None}, {"artifact_sha256": "bad"},
                        {"artifact_reference": None, "artifact_sha256": None},
                        {"observed_at_utc": datetime(2026, 1, 1)}, {"authorization_reference": ""}):
            with self.assertRaises(ValueError):
                replace(evidence, **changes)
