"""Read-only forensic reports derived from persisted events."""
import json
import math
from pathlib import Path
import re
import shutil
import tempfile
from datetime import timezone
import warnings
from uuid import uuid4

from .export import forensic_document, identifier, utc_text
from .privacy import origin_only

REPORT_STAGES = ("browser_launch", "browser_context", "proxy_dns", "proxy_tcp_connect",
                 "browser_tls_details", "tls_validation", "navigation", "main_http_response", "resource_requested",
                 "resource_response", "resource_failed", "page_error", "rendering", "screenshot",
                 "media_write", "media_hash_verification", "storage_and_hash_verification",
                 "reconciliation", "browser_context_close", "browser_close")
CONTEXT_EVENTS = {"CaptureRequested", "CaptureScheduled", "CaptureDue", "CaptureStarted", "CaptureFailed",
                  "CaptureRetryScheduled", "MediaCaptured", "MediaStored", "MediaVerified", "CaptureCompleted",
                  "AccessFailureClassified", "AccessRecoveryRequired", "AccessRecoveryAuthorized",
                  "AccessGranted", "ProjectionReconciled", "ReconciliationFailed"}
OUTCOMES = {"RECONCILED", "RECONCILED_WITH_DIFFERENCES", "PENDING_OBSERVATION", "OBSERVATION_UNAVAILABLE",
            "INTEGRITY_FAILURE", "RECONCILIATION_FAILED"}
STATES = {"ACCESS_GRANTED", "ACCESS_PENDING", "ACCESS_DENIED", "ACCESS_RESTRICTED", "ACCESS_RETRY_SCHEDULED",
          "ACCESS_RECOVERY_REQUIRED", "ACCESS_AUTHENTICATION_REQUIRED", "ACCESS_UNAVAILABLE"}


def build_report(events, capture_id, session_id, now):
    events = list(events)
    base = forensic_document(events, capture_id, session_id)
    capture_id, session_id = base["capture_id"], base["diagnostic_session_id"]
    if now.utcoffset() is None:
        raise ValueError("aware report timestamp required")
    scoped = [item.envelope for item in events if item.envelope.aggregate_id == capture_id]
    starts = [e for e in scoped if e.event_type == "ForensicSessionStarted"
              and e.payload.get("diagnostic_session_id") == session_id]
    ends = [e for e in scoped if e.event_type == "ForensicSessionCompleted"
            and e.payload.get("diagnostic_session_id") == session_id]
    if len(starts) != 1 or len(ends) != 1:
        raise ValueError("one completed diagnostic session required")
    start = starts[0]
    attempt = identifier(start.payload.get("attempt_id"))
    correlation = identifier(start.correlation_id)
    if not attempt or not correlation:
        raise ValueError("valid attempt and correlation IDs required")
    requested = next((e for e in scoped if e.event_type == "CaptureRequested"), None)
    target = utc_text(requested.payload.get("target_utc")) if requested else None
    origin = origin_only(requested.payload.get("original_url", "")) if requested else ""
    context = []
    context_truncated = False
    for e in scoped:
        p = e.payload
        if e.event_type not in CONTEXT_EVENTS:
            continue
        if e.event_type not in {"CaptureRequested", "CaptureScheduled"} and p.get("attempt_id") != attempt and not (
                e.event_type == "CaptureRetryScheduled" and p.get("previous_attempt_id") == attempt):
            # Reconciliation identifies the observation, not the attempt.
            observation_ids = {identifier(x.payload.get("observation_id")) for x in scoped
                               if x.event_type == "CaptureCompleted" and x.payload.get("attempt_id") == attempt}
            if e.event_type not in {"ProjectionReconciled", "ReconciliationFailed"} or (
                    identifier(p.get("observation_id")) not in observation_ids and
                    not (not p.get("observation_id") and not observation_ids)):
                continue
        if len(context) >= 1024:
            context_truncated = True
            break
        row = {"event_id": identifier(e.event_id), "event_type": e.event_type,
               "timestamp_utc": e.occurred_at_utc.isoformat()}
        for key in ("observation_id", "projection_id", "reconciliation_id", "previous_attempt_id"):
            if identifier(p.get(key)):
                row[key] = identifier(p[key])
        for key in ("target_utc", "target_timestamp_utc", "retry_at_utc", "captured_at_utc"):
            if utc_text(p.get(key)):
                row[key] = utc_text(p[key])
        for key, choices in (("outcome", OUTCOMES), ("access_state", STATES),
                             ("verification_result", {"PASS", "FAIL"}), ("observation_integrity_status", {"PASS", "FAIL", "NOT_APPLICABLE"})):
            if isinstance(p.get(key), str) and p[key] in choices:
                row[key] = p[key]
        digest = p.get("sha256")
        if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest):
            row["sha256"] = digest
        status = p.get("http_status")
        if type(status) is int and 100 <= status <= 599:
            row["http_status"] = status
        if e.event_type == "AccessFailureClassified" and type(p.get("retry_allowed")) is bool:
            row["retry_allowed"] = p["retry_allowed"]
        if e.event_type == "AccessRecoveryRequired" and p.get("reason") in {"persistent_denial", "circuit_open"}:
            row["reason"] = p["reason"]
        context.append(row)
    timeline = base["timeline"]
    diagnostics = [r for r in timeline if r["event_type"] == "DiagnosticEvidenceRecorded"]
    coverage = {}
    for stage in REPORT_STAGES:
        outcomes = [r["outcome"] for r in diagnostics if r["stage"] == stage]
        coverage[stage] = ("FAILED" if any(o in {"FAILURE", "TIMEOUT"} for o in outcomes)
                           else "OBSERVED" if "SUCCESS" in outcomes
                           else "NOT_SUPPORTED" if "NOT_SUPPORTED" in outcomes
                           else "NOT_APPLICABLE" if "NOT_APPLICABLE" in outcomes else "NOT_OBSERVED")
    failures = [r for r in diagnostics if r["outcome"] in {"FAILURE", "TIMEOUT"} or
                (r.get("stage") == "main_http_response" and r.get("evidence", {}).get("status", 0) >= 400)]
    failures.sort(key=lambda r: r.get("started_at_utc") or r["timestamp_utc"])
    assessments = [r for r in timeline if r["event_type"] == "RootCauseAssessmentRecorded"]
    fingerprint = next((r["fingerprint"] for r in timeline if r["event_type"] == "AccessFailureFingerprintGenerated"), None)
    decisions = [r for r in context if r["event_type"] in {"AccessRecoveryRequired", "AccessRecoveryAuthorized", "AccessGranted"}]
    denied = bool(decisions and decisions[-1]["event_type"] == "AccessRecoveryRequired")
    retry = any(r["event_type"] == "CaptureRetryScheduled" for r in context)
    eligibility = next((r["retry_allowed"] for r in reversed(context) if "retry_allowed" in r), None)
    raw_assessment = next((e for e in reversed(scoped) if e.event_type == "RootCauseAssessmentRecorded"
                           and e.payload.get("diagnostic_session_id") == session_id), None)
    known_causes = {"Underlying cause not established", "The tested proxy socket connection was refused",
                    "The proxy resolver reported an address resolution error"}
    cause = raw_assessment.payload.get("root_cause") if raw_assessment else None
    confidence = assessments[-1]["confidence"] if assessments else "NOT_OBSERVED"
    return {"schema": "tmo.forensics.report.v1", "generated_at_utc": now.astimezone(timezone.utc).isoformat(),
            "identity": {"capture_id": capture_id, "attempt_id": attempt, "correlation_id": correlation,
                         "diagnostic_session_id": session_id, "original_target_utc": target, "original_origin": origin,
                         "session_started_at_utc": start.occurred_at_utc.isoformat(),
                         "session_finished_at_utc": ends[0].occurred_at_utc.isoformat()},
            "timeline": sorted(timeline + context, key=lambda r: r.get("started_at_utc") or r["timestamp_utc"]),
            "coverage": coverage, "failure_analysis": {"first_observed": failures[0] if failures else None,
                "subsequent": failures[1:], "fingerprint": fingerprint},
            "root_cause": {"confidence": confidence,
                           "evidence_event_ids": [r["event_id"] for r in assessments],
                           "confirmed_facts": [f"HTTP {r['evidence']['status']} observed" for r in diagnostics
                                               if r.get("stage") == "main_http_response" and "status" in r.get("evidence", {})],
                           "inferences": [], "unknowns": ["Underlying cause not established"] if confidence == "UNKNOWN" else [],
                           "underlying_cause": cause if cause in known_causes else "NOT_OBSERVED"},
            "recovery": {"authorization_required": denied, "retry_scheduled": retry,
                         "retry_eligibility": "DENIED" if denied or eligibility is False else "SCHEDULED" if retry else
                         "ELIGIBLE" if eligibility is True else "NOT_ESTABLISHED",
                         "required_authorization": "Documented operator authorization" if denied else None,
                         "original_target_utc": target, "decision": "AUTHORIZATION_REQUIRED" if denied else
                         "RETRY_SCHEDULED" if retry else "NO_RETRY_RECORDED",
                         "recommended_next_action": "Obtain documented authorization" if denied else
                         "Follow recorded retry schedule" if retry else "Review recorded evidence"},
            "integrity": {"media_verifications": [r for r in context if r["event_type"] == "MediaVerified"],
                          "reconciliations": [r for r in context if r["event_type"] in {"ProjectionReconciled", "ReconciliationFailed"}]},
            "truncated": base["truncated"] or context_truncated}


def markdown(report):
    sections = (("Capture identity", "identity"), ("Execution timeline", "timeline"),
                ("Diagnostic coverage", "coverage"), ("Failure analysis", "failure_analysis"),
                ("Root-cause assessment", "root_cause"), ("Recovery", "recovery"), ("Integrity", "integrity"))
    parts = ["# TMO forensic report", f"Schema: {report['schema']}  \nGenerated UTC: {report['generated_at_utc']}"]
    for title, key in sections:
        parts.append(f"## {title}\n\n```json\n{json.dumps(report[key], indent=2, allow_nan=False)}\n```")
    if report["truncated"]:
        parts.append("Diagnostic timeline truncated.")
    return "\n\n".join(parts) + "\n"


class ForensicReporter:
    """Publish immutable report revisions in an operator-controlled directory."""
    def __init__(self, root):
        self.root = Path(root).resolve()

    def publish(self, events, capture_id, session_id, now):
        events = list(events)
        report = build_report(events, capture_id, session_id, now)
        identity = report["identity"]
        parent = self.root / identity["capture_id"] / identity["attempt_id"] / identity["diagnostic_session_id"]
        parent.mkdir(parents=True, exist_ok=True)
        temporary = Path(tempfile.mkdtemp(prefix=".pending-", dir=parent))
        destination = parent / str(uuid4())
        try:
            timeline = report["timeline"]
            files = {"forensic_report.json": json.dumps(report, indent=2, allow_nan=False) + "\n",
                     "forensic_report.md": markdown(report),
                     "diagnostic_events.json": json.dumps(timeline, indent=2, allow_nan=False) + "\n",
                     "failure_fingerprint.json": json.dumps({"fingerprint": report["failure_analysis"]["fingerprint"],
                         "root_cause": report["root_cause"]}, indent=2, allow_nan=False) + "\n"}
            for name, content in files.items():
                (temporary / name).write_text(content, encoding="utf-8")
            temporary.rename(destination)
        except Exception:
            shutil.rmtree(temporary, ignore_errors=True)
            raise
        return destination


def publish_session(store, capture_id, session_id, clock):
    """Best-effort derived output. The event store remains authoritative."""
    try:
        reporter = ForensicReporter(store.database_path.parent / "diagnostics" / "reports")
        return reporter.publish(store.list_events(), capture_id, session_id, clock.now_utc())
    except Exception as error:
        warnings.warn(f"Forensic report could not be published ({type(error).__name__})", RuntimeWarning)
        return None
