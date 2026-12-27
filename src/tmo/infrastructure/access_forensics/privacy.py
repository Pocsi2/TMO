"""Allowlisted diagnostic fields and export-only retention."""
import math
import re
from urllib.parse import urlsplit
from uuid import UUID

STAGES = frozenset({"http_retrieval", "browser_launch", "browser_context", "browser_tls_details", "tls_validation", "navigation", "rendering",
    "screenshot", "storage_and_hash_verification", "media_write", "media_hash_verification", "browser_context_close",
    "browser_close", "proxy_dns", "proxy_tcp_connect", "resource_requested", "resource_response", "resource_failed",
    "resource_finished", "page_error", "main_http_response", "access_failure", "capture_failure", "reconciliation",
    "reconciliation_result"})
ERRORS = frozenset({"CancelledError", "TimeoutError", "Error", "OSError", "PermissionError", "ConnectionRefusedError", "ConnectionResetError",
    "gaierror", "SSLError", "SSLCertVerificationError", "MediaIntegrityError", "CaptureFailed", "AccessFailure",
    "TransportFailure", "ValueError", "FileNotFoundError", "PageError", "RuntimeError", "Exception"})
ENUMS = {"scope": {"MAIN_DOCUMENT", "SUBRESOURCE", "REQUESTED_RESOURCE"},
         "disposition": {"ACCESS_DENIED", "ACCESS_FAILURE", "TRANSPORT_FAILURE"}, "resource_type": {"document", "stylesheet", "image", "media", "font", "script", "texttrack", "xhr", "fetch", "eventsource", "websocket", "manifest", "other"},
         "method": {"GET", "HEAD", "POST"}, "readiness": {"load", "domcontentloaded"},
         "state": {"ACCESS_GRANTED", "ACCESS_PENDING", "ACCESS_DENIED", "ACCESS_RESTRICTED", "ACCESS_RETRY_SCHEDULED", "ACCESS_RECOVERY_REQUIRED", "ACCESS_AUTHENTICATION_REQUIRED", "ACCESS_UNAVAILABLE"},
         "outcome": {"RECONCILED", "RECONCILED_WITH_DIFFERENCES", "PENDING_OBSERVATION", "OBSERVATION_UNAVAILABLE", "INTEGRITY_FAILURE", "RECONCILIATION_FAILED"}}


def origin_only(value):
    try:
        p = urlsplit(value)
        host = p.hostname
        if p.scheme not in {"http", "https"} or not host or not re.fullmatch(r"[a-zA-Z0-9.:-]{1,253}", host):
            return ""
        host = f"[{host}]" if ":" in host else host.lower()
        return f"{p.scheme}://{host}" + (f":{p.port}" if p.port else "")
    except (ValueError, TypeError, AttributeError):
        return ""


def clean_evidence(data):
    result = {}
    for key, value in (data or {}).items():
        if key == "origin" and isinstance(value, str):
            result[key] = origin_only(value)
        elif key in ENUMS and isinstance(value, str) and value in ENUMS[key]:
            result[key] = value
        elif key == "main" and isinstance(value, bool):
            result[key] = value
        elif key in {"status", "width", "height", "bytes"} and type(value) is int and 0 <= value <= 2**40:
            result[key] = value
        elif key == "sha256" and isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value):
            result[key] = value
        elif key in {"observation_id", "projection_id"} and isinstance(value, str):
            try:
                result[key] = str(UUID(value))
            except ValueError:
                pass
    return result


def clean_duration(value):
    return value if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1e12 else None
