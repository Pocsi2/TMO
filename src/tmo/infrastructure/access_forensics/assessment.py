"""Evidence-based failure assessment. A response status does not establish intent."""
from dataclasses import dataclass
import hashlib
import json
import re


@dataclass(frozen=True)
class FailureAssessment:
    fingerprint: str
    signature: dict
    confidence: str
    observed_fact: str
    root_cause: str
    recovery: str


def assess_failure(origin, records):
    """Assess only recorded signals. Return None when no failure was observed."""
    # Prefer the main document or explicit access decision over incidental
    # subresource failures that may occur before navigation terminates.
    failure = next((r for r in records if r.stage in {"main_http_response", "access_failure"}
                    and isinstance(r.evidence.get("status"), int) and r.evidence["status"] >= 400), None)
    if failure is None:
        failure = next((r for r in records if r.outcome.value in {"FAILURE", "TIMEOUT"}
                        and (r.stage not in {"resource_failed", "resource_response"} or r.evidence.get("main") is True)), None)
    if failure is None:
        return None
    stage = failure.stage if re.fullmatch(r"[a-z_]{1,64}", failure.stage) else "unknown"
    error = failure.error_class if failure.error_class and re.fullmatch(r"[A-Za-z0-9_]{1,80}", failure.error_class) else None
    status = failure.evidence.get("status")
    status = status if isinstance(status, int) and 100 <= status <= 599 else None
    signature = {"version": 1, "origin": origin, "stage": stage, "status": status,
                 "error_class": error, "outcome": "FAILURE" if status and status >= 400 else failure.outcome.value}
    digest = hashlib.sha256(json.dumps(signature, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    fact = f"HTTP {status} observed" if status else f"{stage} reported {failure.outcome.value.lower()}"
    confidence, cause = "UNKNOWN", "Underlying cause not established"
    if stage == "proxy_tcp_connect" and error == "ConnectionRefusedError":
        confidence, cause = "CONFIRMED", "The tested proxy socket connection was refused"
    elif stage == "proxy_dns" and error == "gaierror":
        confidence, cause = "CONFIRMED", "The proxy resolver reported an address resolution error"
    recovery = "ACCESS_RECOVERY_REQUIRED" if status in {401, 403} else "FOLLOW_EXISTING_ACCESS_POLICY"
    return FailureAssessment(digest, signature, confidence, fact, cause, recovery)
