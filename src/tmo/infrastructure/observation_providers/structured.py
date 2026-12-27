"""Configured, authorized JSON API and search adapters. No service is enabled by default."""
from dataclasses import replace
import json
from urllib.parse import urlsplit

from tmo.domain.provider_contracts import ObservationType as Kind, ProviderCapabilities
from .base import fenced_observation, AuthorizedProvider, validate_endpoint


class AuthorizedApiObservationProvider(AuthorizedProvider):
    provider_id = "authorized-api"
    capabilities = ProviderCapabilities(frozenset({Kind.STRUCTURED_API_OBSERVATION}),
        ("Structured API data only; no rendered screenshot",), True,
        ("Source and API endpoint permission, schema and retention scope",), ("api_identity", "api_version", "sha256"))

    def __init__(self, client, authorize, artifacts, *, endpoint, api_identity, api_version,
                 validate_schema, headers_factory=None, clock=None):
        super().__init__(authorize, artifacts, clock=clock or client.clock)
        self.client = client
        self.endpoint = validate_endpoint(endpoint)
        if headers_factory and urlsplit(self.endpoint).scheme != "https":
            raise ValueError("authenticated API endpoints require HTTPS")
        if not api_identity or not api_version or not callable(validate_schema):
            raise ValueError("API identity, version and schema validator are required")
        self.api_identity, self.api_version = api_identity, api_version
        self.validate_schema, self.headers_factory = validate_schema, headers_factory
        self.capabilities = replace(self.capabilities, requires_authentication=bool(headers_factory))

    def authorization_endpoints(self, request):
        return (request.requested_url, self.endpoint)

    @fenced_observation
    async def observe(self, request):
        self.require_type(request)
        self.require_window(request)
        self.require_authorized(request.requested_url, Kind.STRUCTURED_API_OBSERVATION)
        authorization = self.require_authorized(self.endpoint, Kind.STRUCTURED_API_OBSERVATION)
        response, final, redirects, stamp = await self.client.get(
            replace(request, requested_url=self.endpoint), Kind.STRUCTURED_API_OBSERVATION,
            headers_factory=self.headers_factory or (lambda _: {}))
        data = json.loads(response.body)
        # The configured validator returns the permitted, sanitized representation.
        validated = self.validate_schema(data)
        content = json.dumps(validated, sort_keys=True, allow_nan=False).encode()
        return self.record(request, Kind.STRUCTURED_API_OBSERVATION, stamp, authorization, content,
            {"requested_url": request.requested_url, "api_endpoint": final, "api_identity": self.api_identity,
             "api_version": self.api_version, "authentication": "configured" if self.headers_factory else "none",
             "representation": "validated_and_sanitized", "status": response.status})


class SearchDiscoveryProvider(AuthorizedProvider):
    provider_id = "search-discovery"
    capabilities = ProviderCapabilities(frozenset({Kind.SEARCH_DISCOVERY}),
        ("Search results are discovery evidence only",), True,
        ("Authorized search service and query retention",), ("query", "retrieved_at", "source_urls"))

    def __init__(self, client, authorize, artifacts, *, endpoint, service_name, query, parse_results,
                 headers_factory=None, clock=None):
        super().__init__(authorize, artifacts, clock=clock or client.clock)
        self.client, self.endpoint = client, validate_endpoint(endpoint)
        if headers_factory and urlsplit(self.endpoint).scheme != "https":
            raise ValueError("authenticated search endpoints require HTTPS")
        if not service_name or not query or not callable(parse_results):
            raise ValueError("search service, query and result parser are required")
        self.service_name, self.query, self.parse_results = service_name, query, parse_results
        self.headers_factory = headers_factory
        self.capabilities = replace(self.capabilities, requires_authentication=bool(headers_factory))

    def authorization_endpoints(self, request):
        return (request.requested_url, self.endpoint)

    @fenced_observation
    async def observe(self, request):
        self.require_type(request)
        self.require_window(request)
        self.require_authorized(request.requested_url, Kind.SEARCH_DISCOVERY)
        authorization = self.require_authorized(self.endpoint, Kind.SEARCH_DISCOVERY)
        response, final, _, stamp = await self.client.get(
            replace(request, requested_url=self.endpoint), Kind.SEARCH_DISCOVERY,
            headers_factory=self.headers_factory or (lambda _: {}), parameters={"q": self.query})
        results = self.parse_results(json.loads(response.body))
        if not isinstance(results, list) or not all(isinstance(item, dict) and item.get("url") for item in results):
            raise ValueError("search parser must return a list of source records with URLs")
        content = json.dumps(results, sort_keys=True, allow_nan=False).encode()
        return self.record(request, Kind.SEARCH_DISCOVERY, stamp, authorization, content,
            {"requested_url": request.requested_url, "search_endpoint": final, "search_provider": self.service_name,
             "query": self.query, "results": results, "discovery_only": True, "status": response.status})
