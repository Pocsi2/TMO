"""Read-only semantic diagnostics for evaluated causal pixel scenes.

The diagnostic never resolves rules or renders. Pixel comparison is independent
of the scene decision and is not evidence of a temporal change.
"""
import hashlib

DIAGNOSTIC_VERSION = "semantic-evolution/1"
STATE_FIELDS = ("x", "y", "width", "height", "visible", "paint_order", "version_id", "region_id", "flip_x")
REQUIRED_FIELDS = ("element_id", "x", "y", "width", "height", "visible", "paint_order")
EXCLUDED = {"OUTSIDE_VALIDITY", "TRIGGER_FALSE"}
OPERATIONS = {"PRESERVE_STATE", "MOVE_REGION", "SET_VISIBILITY", "REFLECT_X", "PLACE_REGION"}


def baseline_from_versions(spec, versions):
    """Recreate only the initial state bindings used by plan_scene."""
    by_index = {}
    for version in versions:
        index = version.region.layer_order
        if index in by_index:
            raise ValueError("Ambiguous source layer order")
        by_index[index] = version
    elements = spec["elements"]
    if set(by_index) != {e["source_index"] for e in elements}:
        raise ValueError("Scene source binding mismatch")
    result = []
    for element in elements:
        version = by_index[element["source_index"]]
        region = version.region
        result.append({"element_id": element["id"], "x": region.x, "y": region.y,
                       "width": region.width, "height": region.height, "visible": True,
                       "paint_order": region.layer_order, "version_id": version.version_id,
                       "region_id": region.region_id})
    return sorted(result, key=lambda e: e["element_id"])


def compare_png_pixels(source, projection):
    """Compare decoded RGBA pixels; byte hashes do not determine pixel equality."""
    from PySide6.QtGui import QImage
    from tmo.application.pixel_decomposition import decode
    a = decode(source).convertToFormat(QImage.Format_RGBA8888)
    b = decode(projection).convertToFormat(QImage.Format_RGBA8888)
    ax, bx = bytes(a.constBits()), bytes(b.constBits())
    sizes = [[a.width(), a.height()], [b.width(), b.height()]]
    result = {"method": "QT_RGBA8888", "dimensions": sizes,
              "normalized_sha256": [hashlib.sha256(ax).hexdigest(), hashlib.sha256(bx).hexdigest()],
              "mismatch_count": None, "pixel_count": None, "equal": None}
    if sizes[0] != sizes[1]:
        result["status"] = "DIMENSIONS_DIFFER"
        return result
    # RGBA8888 has four bytes per pixel, so rows have no padding.
    count = 0 if ax == bx else sum(x != y for x, y in zip(memoryview(ax).cast("I"), memoryview(bx).cast("I")))
    result.update(status="COMPARED", mismatch_count=count, pixel_count=a.width()*a.height(), equal=count == 0)
    return result


def _model_id(model):
    return model.get("model_id") if isinstance(model, dict) else model


def diagnose_scene(baseline_elements, plan, *, requested_model, effective_model,
                   pixel_comparison=None, blocked_reason=None, carry_forward_assumed=True):
    """Describe an existing plan without mutating any input or invoking a model.

    Counts of effective changes refer to executed rules that changed their
    operation's supported property. Unknown or inconsistent plans are blocked
    instead of being interpreted as an unchanged successful projection.
    """
    result = {
        "diagnostic_version": DIAGNOSTIC_VERSION,
        "requested_model": _model_id(requested_model), "effective_model": _model_id(effective_model),
        "evaluated": False, "evaluation_status": "NOT_EVALUATED", "evolution_status": None,
        "coverage_status": "UNKNOWN", "eligible_rule_count": None, "executed_rule_count": None,
        "effective_change_count": None, "preserved_element_count": None,
        "simulated_element_count": None, "inferred_element_count": None,
        "unknown_region_count": None, "semantic_change_detected": None,
        "normalized_pixel_comparison": pixel_comparison, "decision_summary": [],
        "carry_forward_assumed": bool(carry_forward_assumed),
        "unknowns": ["UNSUPPORTED_EXTERNAL_CHANGES_UNKNOWN"],
        "provenance": {},
    }

    def block(reason):
        result.update(evaluation_status="BLOCKED", evolution_status="BLOCKED",
                      blocking_reason=str(reason))
        return result

    if blocked_reason is not None:
        return block(blocked_reason)
    if plan is None:
        return result
    if not isinstance(plan, dict) or plan.get("status") == "BLOCKED":
        return block("Invalid or blocked scene plan")
    try:
        before = {}
        for element in baseline_elements:
            if any(k not in element for k in REQUIRED_FIELDS) or element["element_id"] in before:
                return block("Invalid or duplicate baseline element")
            before[element["element_id"]] = element
        after = {}
        for element in plan["elements"]:
            if any(k not in element for k in REQUIRED_FIELDS) or element["element_id"] in after:
                return block("Invalid or duplicate evaluated element")
            after[element["element_id"]] = element
        if not before or set(before) != set(after):
            return block("Scene element identities do not match baseline")
        decisions = plan["decisions"]
        if not isinstance(decisions, list) or any(d.get("decision") not in EXCLUDED | {"EXECUTED"} for d in decisions):
            return block("Unknown rule decision")
        rule_ids = [d["rule_id"] for d in decisions]
        if len(set(rule_ids)) != len(rule_ids):
            return block("Duplicate rule decision")
        holes = plan["unknown_regions"]
        if not isinstance(holes, list):
            return block("Missing coverage information")
        changed = {}
        for key in sorted(before):
            a, b = before[key], after[key]
            # Optional version and region identity affect the composed source.
            if any((field in a) != (field in b) for field in STATE_FIELDS if field != "flip_x"):
                return block("Inconsistent semantic properties")
            fields = [f for f in STATE_FIELDS if
                      (a.get(f, False) != b.get(f, False) if f == "flip_x"
                       else f in a and a[f] != b[f])]
            if fields:
                changed[key] = fields
        owners = {}
        for key, element in after.items():
            for rule_id in element.get("rules", []):
                if rule_id in owners:
                    return block("Ambiguous rule ownership")
                owners[rule_id] = key
        summary = []
        effective = 0
        executed = 0
        preservation = 0
        for decision in decisions:
            entry = {"rule_id": decision["rule_id"], "decision": decision["decision"],
                     "operation": decision.get("operation"), "effective_change": False}
            if decision["decision"] == "EXECUTED":
                executed += 1
                operation = decision.get("operation")
                owner = owners.get(decision["rule_id"])
                if operation not in OPERATIONS or owner not in after:
                    return block("Unsupported executed rule or missing rule ownership")
                relevant = {"PRESERVE_STATE": set(), "MOVE_REGION": {"x", "y"},
                            "PLACE_REGION": {"x", "y"}, "REFLECT_X": {"flip_x"},
                            "SET_VISIBILITY": {"visible"}}[operation]
                entry["effective_change"] = bool(relevant.intersection(changed.get(owner, [])))
                entry["element_id"] = owner
                effective += int(entry["effective_change"])
                preservation += int(operation == "PRESERVE_STATE")
            summary.append(entry)
        # Changes not explained by supported rule operations cannot be claimed as
        # verified evolution. In particular, source or paint order changes
        # require a rule contract that this renderer does not currently support.
        explained = set()
        for entry in summary:
            if entry["effective_change"]:
                fields = {"MOVE_REGION": {"x", "y"}, "PLACE_REGION": {"x", "y"},
                          "REFLECT_X": {"flip_x"}, "SET_VISIBILITY": {"visible"}}[entry["operation"]]
                explained.update((entry["element_id"], f) for f in fields)
        if any((key, field) not in explained for key, fields in changed.items() for field in fields):
            return block("Semantic change lacks supported rule provenance")
        if effective:
            status = "PARTIAL_EVOLUTION" if holes else "STATE_EVOLVED"
        elif executed and preservation == executed:
            status = "PRESERVATION_ONLY"
        elif executed:
            status = "RULES_EXECUTED_NO_STATE_CHANGE"
        else:
            status = "NO_RULES_APPLIED"
        result.update(evaluated=True, evaluation_status="EVALUATED", evolution_status=status,
                      coverage_status="PARTIAL" if holes else "COMPLETE",
                      eligible_rule_count=sum(d['decision'] != 'OUTSIDE_VALIDITY' for d in decisions), executed_rule_count=executed,
                      effective_change_count=effective,
                      preserved_element_count=sum(e.get("classification") == "PRESERVED" for e in after.values()),
                      simulated_element_count=sum(e.get("classification") == "SIMULATED" for e in after.values()),
                      inferred_element_count=sum(e.get("classification") == "INFERRED" for e in after.values()),
                      unknown_region_count=len(holes), semantic_change_detected=bool(changed),
                      decision_summary=summary,
                      provenance={k: plan[k] for k in ("scene_id", "scene_revision_id", "target_utc",
                                  "known_at_utc", "rule_inventory") if k in plan})
        if holes:
            result["unknowns"].append("UNCOVERED_SCENE_REGIONS")
        return result
    except (KeyError, TypeError, AttributeError):
        return block("Incomplete scene diagnostic inputs")
