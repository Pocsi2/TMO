"""Point-in-time causal scene planning over existing verified pixel versions."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
import json

from tmo.domain.temporal import require_aware_utc
from tmo.application.pixel_temporal_resolver import resolve_versions, read_version
from tmo.application.temporal_compositor import CompositionBlocked, Layer, compose
from tmo.infrastructure.v5_snapshots import safe_path

SCENE_MODEL = "CAUSAL_SCENE_MODEL"
SCENE_CONTRACT = "causal-scene/1"


def instant(value):
    return require_aware_utc(datetime.fromisoformat(value), "scene timestamp")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def revision_id(value):
    return hashlib.sha256(canonical(value).encode("utf-8")).hexdigest()


def validate_scene_spec(spec):
    required = {"model_id", "version", "scene_id", "elements", "rules", "allow_partial"}
    if (not isinstance(spec, dict) or not required <= set(spec) or set(spec) - required - {"rule_refs"}
            or spec["model_id"] != SCENE_MODEL or spec["version"] != "1"):
        raise ValueError("Invalid causal scene specification")
    def identifier(value):
        if not isinstance(value, str) or not value.strip() or len(value) > 128:
            raise ValueError("Invalid scene identifier")
        return value
    identifier(spec["scene_id"])
    if type(spec["allow_partial"]) is not bool:
        raise ValueError("allow_partial must be boolean")
    elements, rules = spec["elements"], spec["rules"]
    if not isinstance(elements, list) or not 1 <= len(elements) <= 64 or not isinstance(rules, list) or len(rules) > 128:
        raise ValueError("Invalid scene size")
    ids, indices = set(), set()
    for e in elements:
        if not isinstance(e, dict) or set(e) != {"id", "source_index"}:
            raise ValueError("Invalid element binding")
        key, index = identifier(e["id"]), e["source_index"]
        if key in ids or type(index) is not int or index < 0 or index in indices:
            raise ValueError("Duplicate or invalid element binding")
        ids.add(key)
        indices.add(index)
    rule_ids = set()
    for r in rules:
        if not isinstance(r, dict) or set(r) != {
            "id", "element_id", "operation", "valid_from_utc", "valid_until_utc",
            "depends_on", "trigger", "parameters"
        }:
            raise ValueError("Invalid rule fields")
        key = identifier(r["id"])
        if key in rule_ids or not isinstance(r["element_id"], str) or r["element_id"] not in ids:
            raise ValueError("Duplicate rule or unknown element")
        rule_ids.add(key)
        start = instant(r["valid_from_utc"])
        end = instant(r["valid_until_utc"]) if r["valid_until_utc"] is not None else None
        if end is not None and end <= start:
            raise ValueError("Empty rule interval")
        if not isinstance(r["depends_on"], list):
            raise ValueError("Invalid dependencies")
        for dep in r["depends_on"]:
            identifier(dep)
        if len(set(r["depends_on"])) != len(r["depends_on"]):
            raise ValueError("Duplicate dependencies")
        if r["trigger"] is not None:
            identifier(r["trigger"])
        p, op = r["parameters"], r["operation"]
        if op == "PRESERVE_STATE" and p == {}:
            continue
        if op == "SET_VISIBILITY" and isinstance(p, dict) and set(p) == {"visible"} and type(p["visible"]) is bool:
            continue
        if op == "MOVE_REGION" and isinstance(p, dict) and set(p) == {"start_utc", "end_utc", "dx", "dy"}:
            if (instant(p["end_utc"]) <= instant(p["start_utc"]) or
                    any(type(p[k]) is not int or abs(p[k]) > 8192 for k in ("dx", "dy"))):
                raise ValueError("Invalid movement")
            continue
        raise ValueError("Unsupported scene operation or parameters")
    refs = spec.get("rule_refs", [])
    if (not isinstance(refs, list) or len(refs) > 128 or
            any(not isinstance(r, str) or not r.strip() or len(r) > 128 for r in refs)
            or len(set(refs)) != len(refs) or set(refs) & rule_ids):
        raise ValueError("Invalid external rule references")
    # External rule bodies are validated after K-scoped catalog resolution.
    if not refs:
        rule_order(rules)
    return json.loads(canonical(spec))


def rule_order(rules):
    by_id = {r["id"]: r for r in rules}
    pending = {key: set(r["depends_on"]) | ({r["trigger"]} if r["trigger"] else set())
               for key, r in by_id.items()}
    if any(not deps <= by_id.keys() for deps in pending.values()):
        raise CompositionBlocked("Missing required scene dependency")
    order = []
    while pending:
        ready = sorted(key for key, deps in pending.items() if not deps)
        if not ready:
            raise CompositionBlocked("Cyclic scene dependencies")
        order.extend(ready)
        for key in ready:
            del pending[key]
        for deps in pending.values():
            deps.difference_update(ready)
    return order


def micros(delta):
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


@dataclass(frozen=True)
class RuleRecord:
    rule: dict
    recorded_at: datetime
    event_id: str
    revision: int = 1
    sequence: int = 0


def select_rule_revisions(refs, records, known_at):
    selected = {}
    for record in records:
        if require_aware_utc(record.recorded_at, "rule recorded_at") > known_at:
            continue
        key = record.rule["id"]
        if key not in refs:
            continue
        if type(record.revision) is not int or record.revision < 1 or not record.event_id:
            raise CompositionBlocked("Invalid rule revision provenance")
        old = selected.get(key)
        if old and old.sequence == record.sequence and (old.event_id != record.event_id or old.rule != record.rule):
            raise CompositionBlocked("Ambiguous rule recording sequence")
        if old is None or record.sequence > old.sequence:
            selected[key] = record
    if set(selected) != set(refs):
        raise CompositionBlocked("Missing eligible scene rule revision")
    return [selected[key] for key in sorted(selected)]


def plan_scene(spec, versions, records, target, known_at, size):
    """Pure evaluation. Records must be bound to persisted ingestion events by the caller."""
    spec = validate_scene_spec(spec)
    target = require_aware_utc(target, "target")
    known_at = require_aware_utc(known_at, "known_at")
    if known_at >= target:
        raise CompositionBlocked("Future scene requires K < T")
    if len(size) != 2 or min(size) <= 0 or max(size) > 8192 or size[0]*size[1] > 16_000_000:
        raise CompositionBlocked("Invalid scene canvas")
    versions = tuple(versions)
    if len(versions) != len(spec["elements"]):
        raise CompositionBlocked("Scene source binding count mismatch")
    by_index = {v.region.layer_order: v for v in versions}
    if len(by_index) != len(versions) or set(by_index) != {e["source_index"] for e in spec["elements"]}:
        raise CompositionBlocked("Scene source binding mismatch")
    # Source state is selected at its observation coordinate, never at a future output position.
    for v in versions:
        observed = instant(v.region.observed_at_utc)
        if observed > known_at or instant(v.recorded_at_utc) > known_at:
            raise CompositionBlocked("Scene source after K")
        resolved = resolve_versions([v], observed, known_at, [v.region.region_id])
        if resolved.status != "RESOLVED":
            raise CompositionBlocked("Invalid source at observation coordinate")
    supplied = {}
    for record in records:
        recorded = require_aware_utc(record.recorded_at, "rule recorded_at")
        if recorded > known_at:
            continue
        if not record.event_id:
            raise CompositionBlocked("Missing rule provenance")
        r = record.rule
        if r["id"] in supplied:
            raise CompositionBlocked("Conflicting rule revisions")
        supplied[r["id"]] = record
    declared = {r["id"]: r for r in spec["rules"]}
    refs = set(spec.get("rule_refs", []))
    if set(supplied) != set(declared) | refs or any(
            canonical(supplied[k].rule) != canonical(declared[k]) for k in declared):
        raise CompositionBlocked("Rule records do not match the eligible scene declaration")
    declared.update({k: supplied[k].rule for k in refs})
    resolved_spec = {**spec, "rules": list(declared.values())}
    resolved_spec.pop("rule_refs", None)
    validate_scene_spec(resolved_spec)
    order = rule_order(list(declared.values()))
    states = {}
    for e in spec["elements"]:
        v = by_index[e["source_index"]]
        r = v.region
        if min(r.x, r.y) < 0 or r.x+r.width > size[0] or r.y+r.height > size[1]:
            raise CompositionBlocked("Source region outside canvas")
        states[e["id"]] = {"element_id": e["id"], "version_id": v.version_id,
            "region_id": r.region_id, "x": r.x, "y": r.y, "width": r.width, "height": r.height,
            "paint_order": r.layer_order, "visible": True, "classification": "PRESERVED",
            "rules": [], "source_observed_at_utc": r.observed_at_utc}
    if len({s["paint_order"] for s in states.values()}) != len(states):
        raise CompositionBlocked("Ambiguous paint order")
    completed, signals, writes, decisions = {}, {}, set(), []
    for key in order:
        rule, record = declared[key], supplied[key]
        start = instant(rule["valid_from_utc"])
        end = instant(rule["valid_until_utc"]) if rule["valid_until_utc"] else None
        if target < start or (end is not None and target >= end):
            completed[key] = signals[key] = False
            decisions.append({"rule_id": key, "decision": "OUTSIDE_VALIDITY", "event_id": record.event_id})
            continue
        trigger = rule["trigger"]
        if trigger and not signals.get(trigger, False):
            completed[key] = signals[key] = False
            decisions.append({"rule_id": key, "decision": "TRIGGER_FALSE", "event_id": record.event_id})
            continue
        if any(not completed.get(dep, False) for dep in rule["depends_on"]):
            raise CompositionBlocked("Inactive required scene dependency: " + key)
        state, op, p = states[rule["element_id"]], rule["operation"], rule["parameters"]
        prop = {"MOVE_REGION": "position", "SET_VISIBILITY": "visibility"}.get(op)
        if ((op == "PRESERVE_STATE" and any(e == rule["element_id"] for e, _ in writes))
                or (prop and ((rule["element_id"], prop) in writes or
                              (rule["element_id"], "preserve") in writes))):
            raise CompositionBlocked("Conflicting scene writes: " + rule["element_id"])
        if op == "PRESERVE_STATE":
            writes.add((rule["element_id"], "preserve"))
        if prop and (rule["element_id"], prop) in writes:
            raise CompositionBlocked("Conflicting scene writes: " + rule["element_id"] + ":" + prop)
        if prop:
            writes.add((rule["element_id"], prop))
        if op == "MOVE_REGION":
            s, e = instant(p["start_utc"]), instant(p["end_utc"])
            elapsed, duration = min(max(micros(target-s), 0), micros(e-s)), micros(e-s)
            base = by_index[next(b["source_index"] for b in spec["elements"] if b["id"] == rule["element_id"])].region
            state["x"] = base.x + p["dx"] * elapsed // duration
            state["y"] = base.y + p["dy"] * elapsed // duration
            if min(state["x"], state["y"]) < 0 or state["x"]+state["width"] > size[0] or state["y"]+state["height"] > size[1]:
                raise CompositionBlocked("Movement outside canvas")
            state["classification"] = "SIMULATED"
        elif op == "SET_VISIBILITY":
            state["visible"] = p["visible"]
            if state["classification"] != "SIMULATED":
                state["classification"] = "INFERRED"
        state["rules"].append(key)
        completed[key] = True
        # Visibility rules expose their boolean result as a trigger signal.
        # Other supported operations signal successful execution.
        signals[key] = p["visible"] if op == "SET_VISIBILITY" else True
        decisions.append({"rule_id": key, "rule_revision_id": revision_id({"revision": record.revision, "rule": rule}),
                          "revision": record.revision,
                          "decision": "EXECUTED", "event_id": record.event_id,
                          "recorded_at_utc": record.recorded_at.isoformat(), "operation": op,
                          "trigger_signal": signals[key]})
    ordered = sorted(states.values(), key=lambda s: (s["paint_order"], s["element_id"]))
    # Exact rectangle coverage on a bounded grid of edges. Overlaps and masks require
    # conservative handling because a mask may expose unknown pixels.
    visible = [s for s in ordered if s["visible"]]
    if not visible:
        raise CompositionBlocked("No visible scene layers")
    if any(v.region.mask_path for v in versions):
        raise CompositionBlocked("Masked causal scene coverage is not supported")
    xs = sorted({0, size[0]} | {x for s in visible for x in (s["x"], s["x"]+s["width"])})
    ys = sorted({0, size[1]} | {y for s in visible for y in (s["y"], s["y"]+s["height"])})
    holes = []
    for x, right in zip(xs, xs[1:]):
        for y, bottom in zip(ys, ys[1:]):
            if not any(s["x"] <= x and right <= s["x"]+s["width"] and s["y"] <= y and bottom <= s["y"]+s["height"] for s in visible):
                holes.append([x, y, right-x, bottom-y])
    if holes and not spec["allow_partial"]:
        raise CompositionBlocked("Scene has unknown uncovered pixels")
    inventory = [{"rule_id": key, "revision": supplied[key].revision,
                  "rule_revision_id": revision_id({"revision": supplied[key].revision, "rule": declared[key]}),
                  "event_id": supplied[key].event_id, "recorded_at_utc": supplied[key].recorded_at.isoformat(),
                  "recording_sequence": supplied[key].sequence}
                 for key in sorted(declared)]
    return {"schema": SCENE_CONTRACT, "scene_id": spec["scene_id"], "rule_inventory": inventory,
            "scene_revision_id": revision_id(spec), "model_version": spec["version"], "target_utc": target.isoformat(),
            "known_at_utc": known_at.isoformat(), "elements": ordered, "dependency_order": order,
            "decisions": decisions, "unknown_regions": holes, "status": "PROJECTED_PARTIAL" if holes else "PROJECTED",
            "assumptions": ["DECLARED_RULES_ONLY", "UNSUPPORTED_EXTERNAL_CHANGES_UNKNOWN"]}


def render_scene(root, spec, versions, records, target, known_at, size):
    versions = tuple(versions)
    plan = plan_scene(spec, versions, records, target, known_at, size)
    by_id = {v.version_id: v for v in versions}
    layers = []
    for state in plan["elements"]:
        v = by_id[state["version_id"]]
        read_version(root, v.version_id)
        from tmo.application.pixel_decomposition import load_region
        from PySide6.QtGui import QImage
        image = load_region(root, v.region).convertToFormat(QImage.Format_RGBA8888)
        if any(alpha != 255 for alpha in image.constBits().cast("B")[3::4]):
            raise CompositionBlocked("Causal scene requires opaque source tiles")
        if state["visible"]:
            layers.append(Layer(state["element_id"], safe_path(root, v.region.artifact_path),
                v.region.artifact_sha256, state["x"], state["y"], instant(v.region.observed_at_utc),
                blend="SOURCE"))
    output, raster = compose(layers, size, target, assumption="SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE")
    from PySide6.QtCore import qVersion
    plan.update(output_sha256=hashlib.sha256(output).hexdigest(), renderer_version=raster["renderer_version"],
                render_environment={"qt_version": qVersion(), "pixel_format": "RGBA8888",
                                    "encoder": "QT_PNG"},
                dimensions=list(size), raster=raster)
    return output, plan
