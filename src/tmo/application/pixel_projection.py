"""Production pixel projection: extract, resolve, render and replay verified regions."""
from datetime import datetime
import hashlib

from tmo.application.pixel_decomposition import (
    decode, extract_regions, pixel_digest, split_horizontal,
)
from tmo.application.pixel_temporal_resolver import (
    persist_version, read_version, read_version_metadata, resolve_versions, STRATEGY,
)
from tmo.application.temporal_compositor import CompositionBlocked, Layer, compose
from tmo.domain.pixel_versions import PixelRegionVersion
from tmo.domain.temporal import require_aware_utc
from tmo.application.temporal_models import execute_temporal_model, validate_model_spec

PIXEL_RENDERER = "pixel-temporal/1"


def describe_pixel_artifacts(evidence, source, projection, local_target):
    """Describe actual encoded files and normalized pixels, including equality."""
    source_image, projection_image = decode(source), decode(projection)
    source_pixels = pixel_digest(source_image)
    projection_pixels = pixel_digest(projection_image)
    timezone_name = "UTC"
    if local_target:
        timezone_name = local_target.get("timezone") or datetime.fromisoformat(
            local_target["local_datetime"]).tzname()
    evidence.update(
        temporal_coordinates={"source_observed_at_utc": evidence["source_observed_at_utc"],
            "target_utc": evidence["target_utc"], "target_local": local_target,
            "source_timezone": "UTC", "target_timezone": timezone_name},
        composition_rules=["SELECT_LATEST_VALID_OBSERVED_VERSION", "CARRY_FORWARD_OPEN_INTERVAL",
                           "PAINT_BY_LAYER_ORDER", "REPLACE_UNMASKED_REGIONS"],
        source_pixel_sha256=source_pixels, projection_pixel_sha256=projection_pixels,
        source_byte_size=len(source), projection_byte_size=len(projection),
        pixel_comparison={"method": "QT_RGBA8888_SHA256", "equal":
            source_image.size() == projection_image.size() and source_pixels == projection_pixels})
    if any(op["operation"] == "REFLECT_X" for op in evidence.get("temporal_model", {}).get("operations", [])):
        evidence["composition_rules"].append("REFLECT_X_AT_AUTHORED_EFFECTIVE_TIME")
    if any(op["operation"] == "PLACE_REGION" for op in evidence.get("temporal_model", {}).get("operations", [])):
        evidence["composition_rules"].append("SWAP_REGIONS_AT_AUTHORED_EFFECTIVE_TIME")


def render_pixel_versions(root, version_ids, region_ids, target, known_at, size, legacy=False,
                          model_spec=None, include_model=True, scope_version=2):
    if scope_version == 1:
        # Reproduce the historical manifest contract without rewriting old artifacts.
        versions = tuple(read_version(root, vid) for vid in version_ids)
        resolution = resolve_versions(versions, target, known_at, region_ids)
    elif scope_version == 2:
        known_at = require_aware_utc(known_at, "known_at")
        # Version records must be readable and hash-valid to establish their cutoff.
        # Pixel files are opened only after selection, never for post-K versions.
        metadata = (read_version_metadata(root, vid) for vid in sorted(set(version_ids)))
        versions = tuple(v for v in metadata
                         if datetime.fromisoformat(v.recorded_at_utc) <= known_at
                         and datetime.fromisoformat(v.region.observed_at_utc) <= known_at)
        region_ids = sorted(set(region_ids)) if region_ids is not None else sorted(
            {v.region.region_id for v in versions})
        resolution = resolve_versions(versions, target, known_at, region_ids)
    else:
        raise ValueError("Unsupported evidence scope version")
    if resolution.status != "RESOLVED":
        raise CompositionBlocked("Unknown pixel regions: " + str(resolution.decisions))
    if scope_version == 2:
        for selected in resolution.selected:
            read_version(root, selected.version_id)
    if (len(size) != 2 or any(type(n) is not int or n <= 0 for n in size)
            or any(type(n) is not int for v in resolution.selected
                   for n in (v.region.x, v.region.y, v.region.width, v.region.height))
            or any(v.region.x < 0 or v.region.y < 0 or v.region.width <= 0 or v.region.height <= 0
                   or v.region.x + v.region.width > size[0]
                   or v.region.y + v.region.height > size[1] for v in resolution.selected)):
        raise CompositionBlocked("Pixel region outside canvas")
    if len({v.region.layer_order for v in resolution.selected}) != len(resolution.selected):
        raise CompositionBlocked("Duplicate pixel region layer order")
    model = execute_temporal_model(model_spec, resolution) if include_model else None
    operations = {op["region_id"]: op for op in model["operations"]} if model else {}
    for version in resolution.selected:
        if operations.get(version.region.region_id, {}).get("operation") == "REFLECT_X":
            from tmo.application.pixel_decomposition import load_region
            from tmo.application.temporal_models import TemporalModelError
            from PySide6.QtGui import QImage
            image = load_region(root, version.region).convertToFormat(QImage.Format_RGBA8888)
            if version.region.mask_path or any(alpha != 255 for alpha in image.constBits().cast("B")[3::4]):
                raise TemporalModelError("REJECTED", "Reflection requires opaque unmasked regions")
    layers = []
    for version in resolution.selected:
        region = version.region
        from tmo.infrastructure.v5_snapshots import safe_path
        op = operations.get(region.region_id, {})
        layers.append(Layer(region.region_id, safe_path(root, region.artifact_path),
                            region.artifact_sha256, op.get("x", region.x), op.get("y", region.y),
                            datetime.fromisoformat(region.observed_at_utc),
                            mask_path=safe_path(root, region.mask_path) if region.mask_path else None,
                            mask_sha256=region.mask_sha256, blend="SOURCE_OVER" if region.mask_path else "SOURCE",
                            flip_x=operations.get(region.region_id, {}).get("operation") == "REFLECT_X"))
    transformed = any(op["operation"] != "REUSE" for op in operations.values())
    if transformed:
        output, raster = compose(layers, size, resolution.target_utc,
                                 assumption="SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE")
    else:
        output, raster = compose(layers, size, resolution.target_utc)
    evidence = {"renderer_version": PIXEL_RENDERER, "compositor_version": raster["renderer_version"],
        "strategy": STRATEGY, "assumption": raster["assumption"], "target_utc": resolution.target_utc.isoformat(),
        "known_at_utc": resolution.known_at_utc.isoformat(), "dimensions": list(size),
        "version_ids": ([v.version_id for v in versions] if scope_version == 2 else list(version_ids)), "region_ids": list(region_ids),
        "selected_versions": [v.version_id for v in resolution.selected],
        "decisions": [vars(d) for d in resolution.decisions],
        "regions": [v.document() for v in versions], "raster": raster,
        "projection_sha256": hashlib.sha256(output).hexdigest(), "status": "MATERIALIZED"}
    if scope_version == 2:
        evidence["evidence_scope_version"] = "knowledge-cutoff/1"
    if model:
        model["output_sha256"] = evidence["projection_sha256"]
        evidence["temporal_model"] = model
    if legacy:
        evidence["decisions"] = [{k: d[k] for k in ("region_id", "version_id", "status", "reason")}
                                 for d in evidence["decisions"]]
    else:
        evidence["temporal_rule_version"] = resolution.rule_version
        # JSON-native values ensure equality after manifest persistence.
        evidence["decisions"] = [{**d, "candidates": [list(c) for c in d["candidates"]]}
                                 for d in evidence["decisions"]]
    return output, evidence


def render_causal_projection(root, versions, spec, target, known_at, size, authority, scene_records=()):
    from tmo.application.scene_evolution import RuleRecord, instant, render_scene, validate_scene_spec, select_rule_revisions
    spec = validate_scene_spec(spec)
    if not authority or set(authority) != {"event_id", "recorded_at_utc"}:
        raise CompositionBlocked("Missing persisted scene authority")
    recorded = instant(authority["recorded_at_utc"])
    if recorded > known_at:
        raise CompositionBlocked("Scene declaration recorded after K")
    records = [RuleRecord(r, recorded, authority["event_id"]) for r in spec["rules"]]
    records += select_rule_revisions(spec.get("rule_refs", []), scene_records, known_at)
    output, plan = render_scene(root, spec, versions, records, target, known_at, size)
    ordered = sorted(versions, key=lambda v: v.region.layer_order)
    evidence = {"renderer_version": PIXEL_RENDERER, "compositor_version": plan["renderer_version"],
        "strategy": STRATEGY, "assumption": "SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE",
        "target_utc": target.isoformat(), "known_at_utc": known_at.isoformat(), "dimensions": list(size),
        "version_ids": [v.version_id for v in ordered], "region_ids": [v.region.region_id for v in ordered],
        "selected_versions": [v.version_id for v in ordered], "regions": [v.document() for v in ordered],
        "raster": plan["raster"], "projection_sha256": hashlib.sha256(output).hexdigest(),
        "status": "MATERIALIZED", "evidence_scope_version": "knowledge-cutoff/1",
        "temporal_model": {"requested": spec, "effective": spec, "execution": "EXECUTED",
            "selection": "SELECTED", "availability": "AVAILABLE", "output_sha256": plan["output_sha256"],
            "authority": authority, "scene": plan}}
    return output, evidence


def projection_diagnostic(evidence, versions, source, output):
    """Observe the completed plan without changing resolution or raster output."""
    from tmo.application.semantic_evolution import (
        baseline_from_versions, compare_png_pixels, diagnose_scene)
    model = evidence.get("temporal_model") or {}
    requested, effective = model.get("requested"), model.get("effective")
    pixels = compare_png_pixels(source, output)
    if (effective or {}).get("model_id") == "CAUSAL_SCENE_MODEL":
        baseline = baseline_from_versions(effective, versions)
        diagnostic = diagnose_scene(baseline, model["scene"], requested_model=requested,
                                    effective_model=effective, pixel_comparison=pixels)
        if diagnostic["evolution_status"] == "BLOCKED":
            raise CompositionBlocked("Semantic diagnostic: " + diagnostic["blocking_reason"])
        return diagnostic
    # The scene contract does not describe legacy model operations. Do not
    # misreport an unexamined legacy plan as a successful no-op.
    diagnostic = diagnose_scene([], None, requested_model=requested, effective_model=effective,
                                pixel_comparison=pixels)
    diagnostic["evaluation_reason"] = "MODEL_HAS_NO_CAUSAL_SCENE_PLAN"
    return diagnostic


def create_pixel_projection(root, cid, operation, target, source, observed_at, known_at, model_spec=None,
                            scene_authority=None, scene_records=()):
    if known_at >= datetime.fromisoformat(target) or observed_at > known_at:
        raise CompositionBlocked("Projection knowledge must precede the target")
    image = decode(source)
    source_sha = hashlib.sha256(source).hexdigest()
    regions = extract_regions(root, cid + ":scene", source, observed_at,
                              split_horizontal(image.width(), image.height()), source_sha)
    versions = [PixelRegionVersion.create(r, observed_at, None, known_at,
                "OBSERVED_SOURCE_CARRY_FORWARD") for r in regions]
    for version in versions:
        persist_version(root, version)
    if model_spec and model_spec.get("model_id") == "CAUSAL_SCENE_MODEL":
        output, evidence = render_causal_projection(root, versions, model_spec, datetime.fromisoformat(target),
            known_at, (image.width(), image.height()), scene_authority, scene_records)
    else:
        output, evidence = render_pixel_versions(root, [v.version_id for v in versions],
            [r.region_id for r in regions], datetime.fromisoformat(target), known_at,
            (image.width(), image.height()), model_spec=model_spec)
    evidence.update(manifest_schema="pixel-composition/1", capture_id=cid,
                    source_operation_id=operation, source_sha256=source_sha,
                    source_observed_at_utc=observed_at.isoformat())
    evidence["semantic_evolution_diagnostic"] = projection_diagnostic(evidence, versions, source, output)
    return output, evidence


def replay_pixel_projection(root, cid, operation, target, source, observed_at, saved, model_spec=None, scene_authority=None, scene_records=()):
    source_sha = hashlib.sha256(source).hexdigest()
    if saved.get("evidence_scope_version") not in (None, "knowledge-cutoff/1"):
        raise ValueError("Unsupported evidence scope version")
    if (saved.get("manifest_schema") != "pixel-composition/1" or saved.get("capture_id") != cid
            or saved.get("source_operation_id") != operation or saved.get("source_sha256") != source_sha
            or saved.get("source_observed_at_utc") != observed_at
            or saved.get("target_utc") != target):
        raise ValueError("Pixel composition source binding mismatch")
    if "temporal_model" in saved and saved["temporal_model"].get("requested") != validate_model_spec(model_spec):
        raise ValueError("Temporal model request binding mismatch")
    if model_spec is not None and "temporal_model" not in saved:
        raise ValueError("Missing temporal model evidence")
    image = decode(source)
    versions = [read_version(root, vid) for vid in saved["version_ids"]]
    specs = split_horizontal(image.width(), image.height())
    if saved.get("evidence_scope_version") == "knowledge-cutoff/1":
        versions.sort(key=lambda v: v.region.layer_order)
    if len(versions) != len(specs):
        raise ValueError("Pixel region count mismatch")
    for version, spec in zip(versions, specs):
        r = version.region
        if (r.parent_image_id != cid + ":scene" or (r.x, r.y, r.width, r.height, r.layer_order)
                != (spec.x, spec.y, spec.width, spec.height, spec.layer_order)
                or r.observed_at_utc != observed_at
                or r.provenance != "RECTANGULAR_CROP_OF_SHA256:" + source_sha
                or r.pixel_sha256 != pixel_digest(image.copy(r.x, r.y, r.width, r.height))
                or version.valid_from_utc != observed_at or version.valid_until_utc is not None
                or version.validity_provenance != "OBSERVED_SOURCE_CARRY_FORWARD"):
            raise ValueError("Pixel region provenance mismatch")
    if model_spec and model_spec.get("model_id") == "CAUSAL_SCENE_MODEL":
        if saved.get("temporal_model", {}).get("authority") != scene_authority:
            raise ValueError("Scene authority binding mismatch")
        # Replay binds to the original recorded rule events. Never rediscover a
        # newer revision, even if the system clock moved backwards after K.
        inventory = saved["temporal_model"]["scene"]["rule_inventory"]
        refs = set(model_spec.get("rule_refs", []))
        bound = {r["rule_id"]: r for r in inventory if r["rule_id"] in refs}
        by_event = {r.event_id: r for r in scene_records}
        from tmo.application.scene_evolution import revision_id
        selected = []
        for key in sorted(refs):
            item = bound.get(key)
            record = by_event.get(item["event_id"]) if item else None
            if (record is None or record.rule["id"] != key or record.revision != item["revision"]
                    or record.sequence != item["recording_sequence"]
                    or revision_id({"revision": record.revision, "rule": record.rule}) != item["rule_revision_id"]):
                raise ValueError("Bound scene rule revision unavailable or changed")
            selected.append(record)
        output, evidence = render_causal_projection(root, versions, model_spec, datetime.fromisoformat(target),
            datetime.fromisoformat(saved["known_at_utc"]), (image.width(), image.height()), scene_authority, selected)
    else:
        output, evidence = render_pixel_versions(root, saved["version_ids"], [v.region.region_id for v in versions],
            datetime.fromisoformat(target), datetime.fromisoformat(saved["known_at_utc"]),
            (image.width(), image.height()), legacy="temporal_rule_version" not in saved,
            model_spec=model_spec, include_model="temporal_model" in saved,
            scope_version=2 if saved.get("evidence_scope_version") == "knowledge-cutoff/1" else 1)
    # Older manifests were committed before the additive execution contract.
    # Replay their original evidence shape without changing historical artifacts.
    if ("temporal_model" in saved and "execution_contract_version" not in saved["temporal_model"]
            and "temporal_model" in evidence):
        for key in ("execution_contract_version", "pixel_state", "region_states",
                    "unknown_regions", "assumptions", "rules"):
            evidence["temporal_model"].pop(key, None)
    evidence.update(manifest_schema="pixel-composition/1", capture_id=cid,
                    source_operation_id=operation, source_sha256=source_sha,
                    source_observed_at_utc=observed_at)
    # Historical manifests retain their original shape during replay.
    if "semantic_evolution_diagnostic" in saved:
        evidence["semantic_evolution_diagnostic"] = projection_diagnostic(evidence, versions, source, output)
    return output, evidence
