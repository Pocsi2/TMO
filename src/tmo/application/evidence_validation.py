"""Validate type-specific bytes and provenance before accepting provider evidence."""
import json
from datetime import datetime

from tmo.domain.evidence_types import satisfies
from tmo.domain.png_validation import validate_png
from tmo.domain.provider_contracts import ObservationType as Kind
from tmo.domain.temporal import require_aware_utc


def validate_evidence(required, evidence, provenance, content):
    kind = evidence.observation_type
    if not satisfies(required, kind):
        raise ValueError("incompatible observation type")
    if not isinstance(content, bytes) or not content:
        raise ValueError("evidence requires nonempty stored bytes")
    if kind in {Kind.BROWSER_SCREENSHOT, Kind.MANUAL_SCREENSHOT}:
        dimensions = list(validate_png(content))
        if provenance.get("format") != "PNG" or provenance.get("image_dimensions") != dimensions:
            raise ValueError("screenshot dimensions or format do not match image bytes")
        if kind == Kind.BROWSER_SCREENSHOT:
            status = provenance.get("main_document_status")
            viewport = provenance.get("viewport")
            if (not provenance.get("browser_version") or not isinstance(viewport, list) or len(viewport) != 2
                    or any(type(n) is not int or n <= 0 for n in viewport)
                    or type(status) is not int or not 200 <= status < 300
                    or not provenance.get("attempt_id") or not provenance.get("final_url")):
                raise ValueError("browser screenshot requires successful navigation provenance")
            try:
                start = require_aware_utc(datetime.fromisoformat(provenance["navigation_started_at_utc"]), "navigation start")
                end = require_aware_utc(datetime.fromisoformat(provenance["navigation_finished_at_utc"]), "navigation end")
            except (KeyError, TypeError, ValueError) as error:
                raise ValueError("browser navigation timestamps are required") from error
            if not start <= end <= evidence.observed_at_utc:
                raise ValueError("browser navigation timestamps are inconsistent")
        elif (provenance.get("origin") != "manual_submission" or not provenance.get("operator_id")
              or not provenance.get("declaration")):
            raise ValueError("manual screenshot requires operator provenance")
    elif kind == Kind.HTTP_DOCUMENT:
        status = provenance.get("status")
        if (provenance.get("method") != "GET" or not provenance.get("final_url")
                or type(status) is not int or not 200 <= status < 300):
            raise ValueError("HTTP document requires successful response provenance")
    elif kind == Kind.STRUCTURED_API_OBSERVATION:
        if (not provenance.get("api_identity") or not provenance.get("api_version")
                or not provenance.get("api_endpoint")
                or provenance.get("representation") != "validated_and_sanitized"):
            raise ValueError("API evidence requires validated API provenance")
        if not isinstance(json.loads(content), (dict, list)):
            raise ValueError("structured API evidence must be a JSON object or array")
    elif kind == Kind.SEARCH_DISCOVERY:
        if (provenance.get("discovery_only") is not True or not provenance.get("query")
                or not provenance.get("search_provider") or not provenance.get("search_endpoint")):
            raise ValueError("discovery evidence requires search provenance")
        results = json.loads(content)
        if not isinstance(results, list) or results != provenance.get("results"):
            raise ValueError("discovery results do not match provenance")
    else:
        raise ValueError("unavailable observations cannot contain evidence")
