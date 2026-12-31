"""Authorized HTTP access classification and bounded recovery policy."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
import random
import re


def filtered_headers(headers):
    """Allow only diagnostic fields with bounded, non-credential values."""
    result = {}
    for key, value in headers.items():
        key = key.lower()
        if key in {"x-request-id", "x-correlation-id", "cf-ray"} and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
            result[key] = value
        elif key == "retry-after" and value.isdigit() and len(value) <= 8:
            result[key] = value
        elif key == "content-type" and re.fullmatch(r"[a-zA-Z0-9.+-]+/[a-zA-Z0-9.+-]+", value.split(";")[0].strip()):
            result[key] = value.split(";")[0].strip()
    return result


def retry_after_seconds(value: str | None, now: datetime) -> str | None:
    if not value:
        return None
    if value.isdigit() and len(value) <= 8:
        return value
    try:
        date = parsedate_to_datetime(value)
        if date.tzinfo is None:
            return None
        return str(max(0, int((date - now).total_seconds() + 0.999999)))
    except (ValueError, TypeError, OverflowError):
        return None


@dataclass(frozen=True)
class Classification:
    category: str
    state: str
    transient: bool = False


def classify(status: int | None = None, failure: str | None = None) -> Classification:
    if status is not None:
        if 200 <= status < 300:
            return Classification("HTTP_SUCCESS", "ACCESS_GRANTED")
        if 300 <= status < 400:
            return Classification("HTTP_REDIRECT", "ACCESS_PENDING")
        mapping = {
            401: ("AUTHENTICATION", "ACCESS_AUTHENTICATION_REQUIRED", False),
            403: ("FORBIDDEN_UNKNOWN_CAUSE", "ACCESS_RECOVERY_REQUIRED", False),
            404: ("NOT_FOUND", "ACCESS_UNAVAILABLE", False),
            408: ("REQUEST_TIMEOUT", "ACCESS_RETRY_SCHEDULED", True),
            409: ("CONFLICT", "ACCESS_RECOVERY_REQUIRED", False),
            429: ("RATE_LIMIT", "ACCESS_RETRY_SCHEDULED", True),
        }
        if status in mapping:
            return Classification(*mapping[status])
        if 500 <= status < 600:
            return Classification("SERVER_ERROR", "ACCESS_RETRY_SCHEDULED", True)
        return Classification("HTTP_ERROR", "ACCESS_DENIED")
    transient = failure in {"DNS", "CONNECTION_RESET", "CONNECTION_TIMEOUT", "NAVIGATION_TIMEOUT"}
    known = {"DNS", "TLS", "CERTIFICATE", "CONNECTION_REFUSED", "CONNECTION_RESET",
             "CONNECTION_TIMEOUT", "BROWSER_INITIALIZATION", "NAVIGATION_TIMEOUT", "BROWSER_TERMINATED"}
    return Classification(failure if failure in known else "UNKNOWN",
                          "ACCESS_RETRY_SCHEDULED" if transient else "ACCESS_RECOVERY_REQUIRED", transient)


def safe_endpoint(url: str) -> str:
    parts = urlsplit(url)
    host = parts.hostname or ""
    if ":" in host:
        host = "[" + host + "]"
    port = f":{parts.port}" if parts.port else ""
    return f"{parts.scheme}://{host}{port}"


class AccessFailure(RuntimeError):
    def __init__(self, status: int, url: str, *, retry_after: str | None = None,
                 redirects: tuple[str, ...] = (), browser_version: str = "unknown", headers=None,
                 scope: str = "REQUESTED_RESOURCE"):
        if scope not in {"REQUESTED_RESOURCE", "MAIN_DOCUMENT", "SUBRESOURCE"}:
            raise ValueError("invalid access failure scope")
        self.scope = scope
        self.status = status
        self.disposition = "ACCESS_DENIED" if status in {401, 403} else "ACCESS_FAILURE"
        self.endpoint = safe_endpoint(url)
        self.retry_after = retry_after[:64] if retry_after and retry_after.isdigit() else None
        self.classification = classify(status)
        self.redirects = tuple(safe_endpoint(item) for item in redirects)
        self.browser_version = browser_version
        self.headers = filtered_headers(headers or {})
        super().__init__(f"HTTP {status} at {self.endpoint}")


def transport_category(message: str) -> str:
    text = message.lower()
    for marker, category in (("err_name_not_resolved", "DNS"), ("err_cert_", "CERTIFICATE"),
                             ("err_ssl_", "TLS"), ("err_connection_refused", "CONNECTION_REFUSED"),
                             ("err_connection_reset", "CONNECTION_RESET"),
                             ("err_connection_timed_out", "CONNECTION_TIMEOUT"),
                             ("target closed", "BROWSER_TERMINATED"), ("timeout", "NAVIGATION_TIMEOUT")):
        if marker in text:
            return category
    return "UNKNOWN"


class TransportFailure(AccessFailure):
    def __init__(self, category: str, url: str):
        self.scope = "REQUESTED_RESOURCE"
        self.disposition = "TRANSPORT_FAILURE"
        self.status = None
        self.endpoint = safe_endpoint(url)
        self.retry_after = None
        self.redirects = ()
        self.browser_version = "unknown"
        self.headers = {}
        self.classification = classify(failure=category)
        RuntimeError.__init__(self, f"{category} at {self.endpoint}")


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    base_seconds: float = 1
    max_seconds: float = 30
    max_duration_seconds: float = 60
    min_host_interval_seconds: float = 1

    def __post_init__(self):
        if not 1 <= self.max_attempts <= 10 or not 0 < self.base_seconds <= self.max_seconds <= 300:
            raise ValueError("invalid retry bounds")
        if not 0 < self.max_duration_seconds <= 3600 or self.min_host_interval_seconds < 0:
            raise ValueError("invalid duration bounds")

    def delay(self, classification: Classification, attempt: int, elapsed: float,
              retry_after: int | None = None, jitter=random.uniform) -> float | None:
        if not classification.transient or attempt >= self.max_attempts or attempt < 1:
            return None
        delay = max(self.min_host_interval_seconds,
                    jitter(0, min(self.max_seconds, self.base_seconds * 2 ** (attempt - 1))),
                    retry_after or 0)
        if delay > self.max_seconds or elapsed + delay > self.max_duration_seconds:
            return None
        return delay


@dataclass
class CircuitBreaker:
    threshold: int = 3
    failures: int = 0
    denied: bool = False

    def record(self, result: Classification) -> None:
        self.failures += 1
        self.denied = self.denied or result.category in {"FORBIDDEN_UNKNOWN_CAUSE", "AUTHENTICATION"}

    @property
    def open(self) -> bool:
        return self.denied or self.failures >= self.threshold

    def authorize_recovery(self, authorization_reference: str) -> None:
        if not authorization_reference.strip():
            raise ValueError("documented authorization reference required")
        self.failures = 0
        self.denied = False
