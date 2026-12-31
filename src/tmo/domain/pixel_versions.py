"""Immutable, evidence-bound versions of independently managed pixel regions."""
from dataclasses import asdict, dataclass
from datetime import datetime
import hashlib
import json

from tmo.domain.pixel_regions import PixelRegion
from tmo.domain.temporal import require_aware_utc


def canonical_bytes(document):
    return json.dumps(document, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()


def utc_text(value):
    return require_aware_utc(value, "temporal coordinate").isoformat()


@dataclass(frozen=True)
class PixelRegionVersion:
    version_id: str
    region: PixelRegion
    valid_from_utc: str
    valid_until_utc: str | None
    recorded_at_utc: str
    validity_provenance: str

    def document(self):
        return asdict(self)

    def identity_payload(self):
        doc = self.document()
        del doc["version_id"]
        return doc

    def verify_identity(self):
        return hashlib.sha256(canonical_bytes(self.identity_payload())).hexdigest() == self.version_id

    def validate(self):
        observed = require_aware_utc(datetime.fromisoformat(self.region.observed_at_utc), "observed")
        start = require_aware_utc(datetime.fromisoformat(self.valid_from_utc), "valid_from")
        end = require_aware_utc(datetime.fromisoformat(self.valid_until_utc), "valid_until") if self.valid_until_utc else None
        recorded = require_aware_utc(datetime.fromisoformat(self.recorded_at_utc), "recorded_at")
        if (not self.verify_identity() or not self.validity_provenance.strip()
                or recorded < observed or (end is not None and end <= start)):
            raise ValueError("Invalid pixel version")

    @classmethod
    def create(cls, region, valid_from, valid_until, recorded_at, validity_provenance):
        observed = require_aware_utc(datetime.fromisoformat(region.observed_at_utc), "observed")
        start = require_aware_utc(valid_from, "valid_from")
        end = require_aware_utc(valid_until, "valid_until") if valid_until is not None else None
        recorded = require_aware_utc(recorded_at, "recorded_at")
        if not validity_provenance or not validity_provenance.strip() or recorded < observed or (end and end <= start):
            raise ValueError("Invalid version interval, recording time or provenance")
        values = dict(region=region, valid_from_utc=utc_text(start),
                      valid_until_utc=utc_text(end) if end else None,
                      recorded_at_utc=utc_text(recorded), validity_provenance=validity_provenance)
        provisional = cls("", **values)
        return cls(hashlib.sha256(canonical_bytes(provisional.identity_payload())).hexdigest(), **values)
