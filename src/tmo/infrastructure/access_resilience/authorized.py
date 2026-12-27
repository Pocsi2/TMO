"""Explicitly configured, origin-scoped recovery integrations.

Providers own secure credential retrieval. No credentials are persisted by TMO.
"""
from dataclasses import dataclass
from typing import Callable
import re
from urllib.parse import urlsplit

from . import safe_endpoint


@dataclass(frozen=True)
class AuthorizedSession:
    origin: str
    authorization_reference: str
    load_state: Callable[[], dict]

    def state_for(self, url: str) -> dict:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", self.authorization_reference):
            raise PermissionError("non-secret authorization reference required")
        if urlsplit(self.origin).scheme != "https" or safe_endpoint(url) != self.origin:
            raise PermissionError("session origin is not authorized")
        state = self.load_state()
        host = urlsplit(self.origin).hostname
        # Restrict to exact-host cookies and origin-local storage.
        if any(cookie.get("domain", "") != host for cookie in state.get("cookies", [])):
            raise PermissionError("session contains an unapproved cookie domain")
        if any(item.get("origin") != self.origin for item in state.get("origins", [])):
            raise PermissionError("session contains an unapproved storage origin")
        return state


@dataclass(frozen=True)
class AuthorizedAPI:
    original_origin: str
    api_endpoint: str
    authorization_reference: str
    fetch: Callable[[str], object]

    def validate(self, original_url: str) -> None:
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", self.authorization_reference):
            raise PermissionError("non-secret authorization reference required")
        parts = urlsplit(self.api_endpoint)
        if (safe_endpoint(original_url) != self.original_origin or parts.scheme != "https"
                or not parts.hostname or parts.username or parts.password or parts.query or parts.fragment):
            raise PermissionError("API recovery is outside the authorized scope")

    def execute(self, original_url: str) -> object:
        self.validate(original_url)
        # API data is returned to the caller for review; it is never a screenshot observation.
        return self.fetch(self.api_endpoint)
