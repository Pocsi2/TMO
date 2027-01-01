"""Compare verified projected and factual pixels without inferring web objects."""
from datetime import datetime
import hashlib

from PySide6.QtGui import QImage

from tmo.application.pixel_decomposition import decode, extract_regions, load_region, pixel_digest, split_horizontal
from tmo.application.pixel_temporal_resolver import persist_version, read_version
from tmo.domain.pixel_versions import PixelRegionVersion

SCHEMA = "pixel-region-reconciliation/1"


def observed_versions(root, cid, content, observed_at, recorded_at, observation_id):
    image = decode(content)
    sha = hashlib.sha256(content).hexdigest()
    regions = extract_regions(root, cid + ":scene", content, observed_at,
                              split_horizontal(image.width(), image.height()), sha)
    versions = [PixelRegionVersion.create(r, observed_at, None, recorded_at,
                "FACTUAL_OBSERVATION:" + observation_id) for r in regions]
    for version in versions:
        persist_version(root, version)
    return [v.version_id for v in versions]


def region_metrics(a, b):
    """Exact RGBA differences. Alpha coverage is not semantic object detection."""
    a = a.convertToFormat(QImage.Format_RGBA8888)
    b = b.convertToFormat(QImage.Format_RGBA8888)
    if a.size() != b.size():
        raise ValueError("Region dimensions differ")
    w, h = a.width(), a.height()
    av, bv = a.constBits().cast("B"), b.constBits().cast("B")
    changed = added = removed = delta = 0
    xmin, ymin, xmax, ymax = w, h, -1, -1
    for i in range(w*h):
        pos = i*4
        old, new = av[pos:pos+4], bv[pos:pos+4]
        if old == new:
            continue
        changed += 1
        x, y = i % w, i // w
        xmin, ymin, xmax, ymax = min(xmin, x), min(ymin, y), max(xmax, x), max(ymax, y)
        added += int(old[3] == 0 and new[3] != 0)
        removed += int(old[3] != 0 and new[3] == 0)
        delta += sum(abs(old[c]-new[c]) for c in range(3))
    displacement = {"status": "UNKNOWN"}
    # Exact, bounded patch matching provides a local displacement hint only.
    if changed and w >= 32 and h >= 32:
        x, y = w//2-8, h//2-8
        patch = a.copy(x, y, 16, 16)
        patch_hash = pixel_digest(patch)
        if patch_hash != pixel_digest(b.copy(x, y, 16, 16)):
            matches = []
            for dy in range(-4, 5):
                for dx in range(-4, 5):
                    if 0 <= x+dx <= w-16 and 0 <= y+dy <= h-16 and pixel_digest(
                            b.copy(x+dx, y+dy, 16, 16)) == patch_hash:
                        matches.append([dx, dy])
            if len(matches) == 1:
                displacement = {"status": "EXACT_PATCH_MATCH", "offset": matches[0], "patch_size": [16, 16]}
    return {"change": "CHANGED" if changed else "UNCHANGED", "changed_pixels": changed,
            "total_pixels": w*h, "changed_bounds": [xmin, ymin, xmax-xmin+1, ymax-ymin+1] if changed else None,
            "mean_absolute_rgb_delta": delta/(3*w*h), "alpha_added_pixels": added,
            "alpha_removed_pixels": removed, "displacement": displacement}


def compare_versions(root, cid, projected, factual, projected_ids, observed_ids,
                     observed_at, observation_id, model_evidence=None):
    a, b = decode(projected), decode(factual)
    source_versions = [read_version(root, vid) for vid in projected_ids]
    factual_versions = [read_version(root, vid) for vid in observed_ids]
    if not source_versions or not factual_versions:
        raise ValueError("Missing reconciliation regions")
    expected = split_horizontal(b.width(), b.height())
    if len(factual_versions) != len(expected):
        raise ValueError("Incomplete factual region inventory")
    for version, spec in zip(factual_versions, expected):
        r = version.region
        if (r.x, r.y, r.width, r.height, r.layer_order) != (spec.x, spec.y, spec.width, spec.height, spec.layer_order):
            raise ValueError("Factual region geometry mismatch")
    factual_sha = hashlib.sha256(factual).hexdigest()
    for v in factual_versions:
        r = v.region
        if (r.parent_image_id != cid + ":scene" or r.observed_at_utc != observed_at
                or r.provenance != "RECTANGULAR_CROP_OF_SHA256:" + factual_sha
                or v.validity_provenance != "FACTUAL_OBSERVATION:" + observation_id
                or r.x+r.width > b.width() or r.y+r.height > b.height()
                or pixel_digest(b.copy(r.x, r.y, r.width, r.height)) != r.pixel_sha256):
            raise ValueError("Factual region provenance mismatch")
    if model_evidence and model_evidence.get("requested", {}).get("model_id") == "CAUSAL_SCENE_MODEL":
        if (model_evidence.get("execution") != "EXECUTED"
                or model_evidence.get("output_sha256") != hashlib.sha256(projected).hexdigest()
                or model_evidence.get("scene", {}).get("output_sha256") != hashlib.sha256(projected).hexdigest()):
            raise ValueError("Scene projection binding mismatch")
        # Compare fixed screen coordinates. Evolved elements need not occupy their source rectangles.
        result = {"schema": SCHEMA, "projected_versions": list(projected_ids),
                  "observed_versions": list(observed_ids), "observation_id": observation_id,
                  "projected_dimensions": [a.width(), a.height()],
                  "observed_dimensions": [b.width(), b.height()], "regions": [],
                  "comparison_basis": "SCREEN_COORDINATES", "semantic_content_changes": "UNKNOWN"}
        if a.size() != b.size():
            result["status"] = "DIFFERENT_DIMENSIONS"
            return result
        for v, spec in zip(source_versions, split_horizontal(a.width(), a.height())):
            bounds = [spec.x, spec.y, spec.width, spec.height]
            result["regions"].append({"bounds": bounds, "source_version": v.version_id,
                **region_metrics(a.copy(*bounds), b.copy(*bounds))})
        result["status"] = "COMPARED"
        return result
    operations = {}
    if model_evidence:
        if (model_evidence.get("execution") != "EXECUTED"
                or model_evidence.get("output_sha256") != hashlib.sha256(projected).hexdigest()):
            raise ValueError("Model output binding mismatch")
        operations = {op["version_id"]: op for op in model_evidence["operations"]}
        if set(operations) != set(projected_ids):
            raise ValueError("Model input binding mismatch")
    for v in source_versions:
        r = v.region
        op = operations.get(v.version_id, {})
        expected_hash = r.pixel_sha256
        if op:
            if (op["region_id"] != r.region_id or op["source_pixel_sha256"] != r.pixel_sha256
                    or op["operation"] not in ("REUSE", "REFLECT_X", "PLACE_REGION")
                    or (op["operation"] != "PLACE_REGION" and [op["x"], op["y"]] != [r.x, r.y])):
                raise ValueError("Model region binding mismatch")
            if op["operation"] == "REFLECT_X":
                if r.mask_path:
                    raise ValueError("Masked reflection unsupported")
                expected_hash = pixel_digest(load_region(root, r).mirrored(True, False))
        px, py = (op["x"], op["y"]) if op.get("operation") == "PLACE_REGION" else (r.x, r.y)
        if (r.parent_image_id != cid + ":scene" or min(px, py) < 0 or px+r.width > a.width() or py+r.height > a.height()
                or pixel_digest(a.copy(px, py, r.width, r.height)) != expected_hash):
            raise ValueError("Projected region provenance mismatch")
    result = {"schema": SCHEMA, "projected_versions": list(projected_ids),
              "observed_versions": list(observed_ids), "observation_id": observation_id,
              "projected_dimensions": [a.width(), a.height()], "observed_dimensions": [b.width(), b.height()],
              "regions": []}
    if a.size() != b.size():
        result["status"] = "DIFFERENT_DIMENSIONS"
        return result
    by_id = {v.region.region_id: v for v in factual_versions}
    for version in source_versions:
        r = version.region
        other = by_id.get(r.region_id)
        if other is None:
            result["regions"].append({"region_id": r.region_id, "change": "UNKNOWN"})
            continue
        metrics = region_metrics(a.copy(r.x, r.y, r.width, r.height), b.copy(r.x, r.y, r.width, r.height))
        result["regions"].append({"region_id": r.region_id, "projected_version": version.version_id,
                                  "observed_version": other.version_id,
                                  "bounds": [r.x, r.y, r.width, r.height], **metrics})
    result["status"] = "COMPARED"
    result["semantic_content_changes"] = "UNKNOWN"
    return result
