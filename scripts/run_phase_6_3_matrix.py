"""Run the controlled Phase 6.3 scenario matrix and record actual unittest outcomes."""
import json
import platform
import sqlite3
import subprocess
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tests")]
PREFIX = {
    "P": "integration.test_observation_providers.ProviderTests",
    "F": "integration.test_forensic_fixtures.FixtureTests",
    "B": "integration.test_playwright_capture.PlaywrightCaptureTests",
    "O": "integration.test_observation_orchestrator.OrchestratorTests",
    "C": "unit.test_capture_fence.CaptureFenceTests",
    "M": "unit.test_media_staging.MediaStagingTests",
    "S": "unit.test_source_planning.SourcePlanningTests",
    "H": "unit.test_history_reader.HistoryReaderTests",
    "T": "unit.test_temporal_core.TemporalCoreTests",
}
# Each scenario points to assertions in a controlled test. Parameterized tests
# fail the entire scenario group if any of their subtests fails.
MATRIX = {
    "HTTP 200": ["P.http_redirect_hash_and_denial"],
    "HTTP 301": ["P.redirect_codes_and_transport_failure_matrix"],
    "HTTP 302": ["P.redirect_codes_and_transport_failure_matrix"],
    "HTTP 401": ["P.http_statuses_and_bounded_retry"],
    "HTTP 403": ["P.http_redirect_hash_and_denial", "O.denial_and_unknown_failure_never_retry"],
    "HTTP 404": ["P.http_statuses_and_bounded_retry"],
    "HTTP 408": ["P.http_statuses_and_bounded_retry"],
    "HTTP 429": ["P.http_statuses_and_bounded_retry"],
    "HTTP 500": ["P.http_statuses_and_bounded_retry"],
    "HTTP 503": ["P.http_statuses_and_bounded_retry"],
    "HTTP DNS failure": ["P.redirect_codes_and_transport_failure_matrix", "F.injected_resolver_and_connect_failures_record_scoped_evidence"],
    "HTTP TLS failure": ["P.redirect_codes_and_transport_failure_matrix", "F.local_untrusted_tls_certificate_is_rejected"],
    "HTTP connection reset": ["P.redirect_codes_and_transport_failure_matrix"],
    "Browser navigation": ["P.browser_real_chromium_uses_existing_fence"],
    "Browser main 403": ["P.browser_main_document_denial_has_no_screenshot"],
    "Browser main 404": ["F.browser_http_matrix_preserves_requests_and_classifications"],
    "Browser subresource 403": ["F.browser_main_failure_and_subresource_error_persist"],
    "Browser redirect": ["F.browser_http_matrix_preserves_requests_and_classifications"],
    "Browser JavaScript": ["F.browser_main_failure_and_subresource_error_persist"],
    "Browser navigation timeout": ["F.navigation_and_rendering_timeouts"],
    "Browser initialization failure": ["F.injected_browser_and_storage_failures_are_not_observations"],
    "Browser screenshot": ["B.real_chromium_captures_controlled_local_page_and_verifies_media"],
    "Browser screenshot integrity": ["M.tampering_and_mismatched_provenance_are_rejected", "F.corrupted_media_readback_is_rejected"],
    "Browser restart": ["F.process_exit_during_capture_is_recovered_as_incomplete", "O.concurrent_claim_and_restart_uncertainty"],
    "API authorized success": ["P.api_schema_and_discovery_are_distinct"],
    "API authentication failure": ["P.api_failure_matrix"],
    "API rate limiting": ["P.api_failure_matrix"],
    "API schema validation": ["P.api_schema_and_discovery_are_distinct"],
    "API invalid response": ["P.api_schema_and_discovery_are_distinct"],
    "API persistence": ["P.api_schema_and_discovery_are_distinct", "M.publish_reopen_verify_and_reject_conflicting_identity"],
    "Manual valid import": ["P.manual_import_and_tamper"],
    "Manual missing provenance": ["P.manual_invalid_submission_matrix"],
    "Manual missing timestamp": ["P.manual_invalid_submission_matrix"],
    "Manual invalid image": ["P.manual_invalid_submission_matrix"],
    "Manual duplicate": ["P.manual_import_and_tamper"],
    "Manual hash mismatch": ["P.manual_import_and_tamper"],
    "Single provider": ["S.selection_and_constraints_are_explicit"],
    "Multiple providers": ["S.deterministic_priority_and_exact_type"],
    "First provider failure": ["O.denial_and_unknown_failure_never_retry"],
    "Authorized alternative before execution": ["S.pre_execution_failure_can_select_an_authorized_alternative"],
    "Alternative unavailable": ["S.technical_resource_and_health_limits"],
    "Alternative type mismatch": ["S.deterministic_priority_and_exact_type"],
    "Authorization unknown": ["S.capability_does_not_grant_permission"],
    "Authorization revoked": ["S.revocation_and_scope_fail_closed"],
    "Denied alternative requires review": ["S.denial_evaluation_never_grants_automatic_switch"],
    "Duplicate capture": ["C.concurrent_claim_has_one_winner_across_connections"],
    "Restart during capture": ["C.process_exit_leaves_uncertain_and_never_reexecutes"],
    "Recovery after staging": ["M.interrupted_promotion_recovers_only_durable_bytes"],
    "Immutable target": ["C.known_failure_requires_later_explicit_recovery", "O.unavailable_and_immutable_target"],
    "Immediate projection": ["integration.test_projection_service.ProjectionServiceTests.test_commit_generates_and_persists_unobserved_projection_atomically"],
    "No future factual observation": ["B.capture_workflow_rejects_early_and_records_missed_window"],
    "Read-only replay and seek": ["H.seek_and_replay_are_read_only"],
    "No duplicate physical capture": ["O.success_reopen_and_replay_without_execution", "C.uncertain_cannot_be_retried_with_a_permit"],
    "Reconciliation provenance": ["O.reconciliation_requires_matching_type_and_verified_media"],
    "Discovery is not factual": ["P.discovery_persists_as_discovered"],
}

def full_id(reference):
    prefix, name = reference.split(".", 1)
    return PREFIX[prefix] + ".test_" + name

class Results(unittest.TextTestResult):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes = {}

    def addSuccess(self, test):
        super().addSuccess(test)
        self.outcomes[test.id()] = "PASS"

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.outcomes[test.id()] = "FAIL"

    def addError(self, test, error):
        super().addError(test, error)
        self.outcomes[test.id()] = "FAIL"

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.outcomes[test.id()] = "NOT_RUN"

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        if error is not None:
            self.outcomes[test.id()] = "FAIL"

def main():
    started = datetime.now(timezone.utc).isoformat()
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    status = subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True)
    ids = {full_id(ref) if not ref.startswith("integration.") else ref
           for refs in MATRIX.values() for ref in refs}
    loader = unittest.TestLoader()
    suite = loader.loadTestsFromNames(sorted(ids))
    result = unittest.TextTestRunner(verbosity=2, resultclass=Results).run(suite)
    scenarios = {}
    for name, refs in MATRIX.items():
        tests = [full_id(ref) if not ref.startswith("integration.") else ref for ref in refs]
        statuses = [result.outcomes.get(test, "NOT_RUN") for test in tests]
        scenarios[name] = {"status": "FAIL" if "FAIL" in statuses else
                           "PASS" if all(s == "PASS" for s in statuses) else "NOT_RUN", "tests": tests}
    passed = result.wasSuccessful() and all(s["status"] == "PASS" for s in scenarios.values())
    report = {"status": "PASS" if passed else "FAIL", "git_head": head, "working_tree": status,
              "started_at_utc": started, "finished_at_utc": datetime.now(timezone.utc).isoformat(),
              "command": "python scripts/run_phase_6_3_matrix.py" + (" " + sys.argv[1] if len(sys.argv) > 1 else ""),
              "python": platform.python_version(),
              "platform": platform.platform(), "sqlite": sqlite3.sqlite_version, "tests_run": result.testsRun,
              "failures": len(result.failures), "errors": len(result.errors), "skipped": len(result.skipped),
              "external_network": "NOT_USED", "scenarios": scenarios}
    path = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "docs/phase-gates/PHASE_6_3_MOVEMENT_11_MATRIX.json"
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['status']}: {len(scenarios)} scenarios; {result.testsRun} tests")
    return 0 if passed else 1

if __name__ == "__main__":
    raise SystemExit(main())
