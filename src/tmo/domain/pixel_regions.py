"""Pixel regions describe observed or derived raster data, without DOM semantics."""
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum

from tmo.domain.temporal import require_aware_utc


class PixelRegionKind(StrEnum):
    OBSERVED = "OBSERVED_PIXEL_REGION"
    DERIVED = "DERIVED_PIXEL_REGION"
    COMPOSED = "COMPOSED_PIXEL_REGION"
    UNKNOWN = "UNKNOWN_REGION"


@dataclass(frozen=True)
class RegionSpec:
    x: int
    y: int
    width: int
    height: int
    layer_order: int
    mask_png: bytes | None = None


@dataclass(frozen=True)
class PixelRegion:
    region_id: str
    parent_image_id: str
    x: int
    y: int
    width: int
    height: int
    layer_order: int
    observed_at_utc: str
    kind: PixelRegionKind
    pixel_sha256: str
    artifact_sha256: str
    artifact_path: str
    mask_sha256: str | None
    mask_path: str | None
    provenance: str
    resolution: str = "VERIFIED_LOCAL"

    def __post_init__(self):
        require_aware_utc(datetime.fromisoformat(self.observed_at_utc), "observed_at")

    def document(self):
        return asdict(self)
