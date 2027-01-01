"""Persist and select observed pixel versions at a target coordinate."""
from dataclasses import dataclass
from datetime import datetime
import json
import re

from tmo.application.pixel_decomposition import load_region
from tmo.domain.pixel_regions import PixelRegion, PixelRegionKind
from tmo.domain.pixel_versions import PixelRegionVersion, canonical_bytes
from tmo.domain.temporal import require_aware_utc
from tmo.infrastructure.v5_snapshots import publish_once, safe_path

STRATEGY = "CARRY_FORWARD_LAST_OBSERVATION"
RULE_VERSION = "carry-forward/1"


@dataclass(frozen=True)
class RegionDecision:
    region_id: str
    version_id: str | None
    status: str
    reason: str
    classification: str = "UNKNOWN"
    candidates: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class TemporalResolution:
    target_utc: datetime
    known_at_utc: datetime
    selected: tuple[PixelRegionVersion, ...]
    decisions: tuple[RegionDecision, ...]
    rule_version: str = RULE_VERSION

    @property
    def status(self):
        return "RESOLVED" if all(d.version_id for d in self.decisions) and self.decisions else "UNKNOWN"


def persist_version(root, version):
    version.validate()
    load_region(root, version.region)
    if version.region.mask_path:
        from tmo.application.pixel_decomposition import digest
        from tmo.infrastructure.v5_snapshots import read_bounded
        if digest(read_bounded(safe_path(root, version.region.mask_path))) != version.region.mask_sha256:
            raise ValueError("Version mask digest mismatch")
    path = safe_path(root, f"pixel_versions/{version.version_id}.json")
    data = canonical_bytes(version.document())
    try:
        publish_once(path, data)
    except FileExistsError:
        if path.read_bytes() != data:
            raise ValueError("Version record conflict")
    return path


def read_version_metadata(root, version_id):
    """Verify content-addressed metadata without opening its pixel assets."""
    if not re.fullmatch(r"[0-9a-f]{64}", version_id):
        raise ValueError("Invalid version ID")
    path = safe_path(root, f"pixel_versions/{version_id}.json")
    with path.open("rb") as stream:
        data = stream.read(1_000_001)
    if len(data) > 1_000_000:
        raise ValueError("Version record exceeds limit")
    doc = json.loads(data)
    region = doc.pop("region")
    region["kind"] = PixelRegionKind(region["kind"])
    version = PixelRegionVersion(region=PixelRegion(**region), **doc)
    if version.version_id != version_id:
        raise ValueError("Version record digest mismatch")
    version.validate()
    return version


def read_version(root, version_id):
    version = read_version_metadata(root, version_id)
    load_region(root, version.region)
    if version.region.mask_path:
        from tmo.application.pixel_decomposition import digest
        from tmo.infrastructure.v5_snapshots import read_bounded
        if digest(read_bounded(safe_path(root, version.region.mask_path))) != version.region.mask_sha256:
            raise ValueError("Version mask digest mismatch")
    return version


def resolve_versions(versions, target, known_at, region_ids=None, strategy=STRATEGY, rule_version=RULE_VERSION):
    """Select only versions observed and recorded by the knowledge cutoff.

    Validity is half-open [from, until). An open end carries the last observed
    pixels forward. Explicitly expired versions are never extended.
    """
    target = require_aware_utc(target, "target")
    known_at = require_aware_utc(known_at, "known_at")
    if strategy != STRATEGY or rule_version != RULE_VERSION:
        raise ValueError("Unsupported temporal strategy")
    versions = tuple(versions)
    for version in versions:
        version.validate()
    ids = sorted(set(region_ids) if region_ids is not None else {v.region.region_id for v in versions})
    selected, decisions = [], []
    for region_id in ids:
        candidates = []
        audit = {}
        for version in versions:
            if version.region.region_id != region_id:
                continue
            if version.region.kind != PixelRegionKind.OBSERVED:
                audit[version.version_id] = "NOT_OBSERVED"
                continue
            observed = datetime.fromisoformat(version.region.observed_at_utc)
            recorded = datetime.fromisoformat(version.recorded_at_utc)
            start = datetime.fromisoformat(version.valid_from_utc)
            end = datetime.fromisoformat(version.valid_until_utc) if version.valid_until_utc else None
            if observed > known_at or recorded > known_at:
                audit[version.version_id] = "AFTER_KNOWLEDGE_CUTOFF"
            elif observed > target:
                audit[version.version_id] = "OBSERVED_AFTER_TARGET"
            elif target < start or (end is not None and target >= end):
                audit[version.version_id] = "OUTSIDE_VALIDITY"
            else:
                audit[version.version_id] = "ELIGIBLE"
                candidates.append((observed, start, recorded, version))
        def candidate_audit():
            return tuple(sorted(audit.items()))
        if not candidates:
            decisions.append(RegionDecision(region_id, None, "UNKNOWN", "NO_VALID_OBSERVED_VERSION", candidates=candidate_audit()))
            continue
        rank = max(item[:3] for item in candidates)
        best = {item[3].version_id: item[3] for item in candidates if item[:3] == rank}
        if len({(v.region.pixel_sha256, v.region.mask_sha256, v.region.x, v.region.y,
                 v.region.width, v.region.height, v.region.layer_order) for v in best.values()}) > 1:
            decisions.append(RegionDecision(region_id, None, "UNKNOWN", "AMBIGUOUS_VERSIONS", candidates=candidate_audit()))
            continue
        version = best[sorted(best)[0]]
        for _, _, _, candidate in candidates:
            audit[candidate.version_id] = ("SELECTED" if candidate.version_id == version.version_id
                                           else "EQUIVALENT_TIE" if candidate.version_id in best
                                           else "LOWER_PRECEDENCE")
        selected.append(version)
        reason = ("OBSERVED_AT_TARGET" if rank[0] == target else "LATEST_VALID_OBSERVATION")
        decisions.append(RegionDecision(region_id, version.version_id, "SELECTED", reason,
            "KNOWN" if rank[0] == target else "INFERRED", candidate_audit()))
    selected.sort(key=lambda v: (v.region.layer_order, v.region.region_id))
    return TemporalResolution(target, known_at, tuple(selected), tuple(decisions))


def classification_summary(composition):
    """Summarize recorded decisions without inferring claims for legacy artifacts."""
    decisions = (composition or {}).get("decisions") or []
    counts = {name: 0 for name in ("KNOWN", "INFERRED", "UNKNOWN")}
    for decision in decisions:
        classification = decision.get("classification")
        counts[classification if classification in counts else "UNKNOWN"] += 1
    return {"rule_version": (composition or {}).get("temporal_rule_version"),
            "target_utc": (composition or {}).get("target_utc"),
            "known_at_utc": (composition or {}).get("known_at_utc"),
            "region_counts": counts,
            "classification_recorded": bool(decisions) and all(
                d.get("classification") in counts for d in decisions)}
