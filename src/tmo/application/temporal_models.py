"""Explicit, deterministic temporal model execution over verified pixel versions."""
from datetime import datetime

from tmo.domain.temporal import require_aware_utc

PRESERVATION = "PRESERVATION_MODEL"
TRANSFORMATION = "PIXEL_TRANSFORMATION_MODEL"
SWAP = "DECLARED_REGION_SWAP_MODEL"
VERSIONS = {PRESERVATION: "1", TRANSFORMATION: "1", SWAP: "1", "CAUSAL_SCENE_MODEL": "1"}
EXECUTION_CONTRACT_VERSION = "1"
CONTRACTS = {
    SWAP: "Swap two equal sized observed regions at an explicitly declared instant",
    PRESERVATION: "Reuse selected observed pixels without transformation",
    "MOVEMENT_MODEL": "Bounded spatial placement from an explicit motion rule",
    TRANSFORMATION: "Reflect observed pixels horizontally at an authored instant",
    "TEMPORAL_REGION_EVOLUTION_MODEL": "Select evidenced region versions by validity",
    "SCENARIO_SIMULATION_MODEL": "Unavailable outside the no-simulation scope",
    "CAUSAL_SCENE_MODEL": "Evaluate declared causal scene rules at a target coordinate",
}


def discover_temporal_models():
    return [{"model_id": key, "version": VERSIONS.get(key),
             "availability": "AVAILABLE" if key in VERSIONS else "UNAVAILABLE",
             "contract": description} for key, description in CONTRACTS.items()]


def validate_model_spec(spec):
    if spec is None:
        return {"model_id": PRESERVATION, "version": "1"}
    if not isinstance(spec, dict):
        raise ValueError("Model specification must be an object")
    model = spec.get("model_id")
    if model == "CAUSAL_SCENE_MODEL":
        from tmo.application.scene_evolution import validate_scene_spec
        return validate_scene_spec(spec)
    if not isinstance(model, str) or model not in VERSIONS or spec.get("version") != VERSIONS[model]:
        raise ValueError("MODEL_UNAVAILABLE")
    allowed = {"model_id", "version"}
    if model in (TRANSFORMATION, SWAP):
        allowed |= {"effective_at_utc", "rule_reference", "rule_recorded_at_utc"}
        if not isinstance(spec.get("rule_reference"), str) or not spec["rule_reference"].strip():
            raise ValueError("A rule reference is required")
        try:
            instant = require_aware_utc(datetime.fromisoformat(spec["effective_at_utc"]), "effective_at")
            recorded = require_aware_utc(datetime.fromisoformat(spec["rule_recorded_at_utc"]), "rule_recorded_at")
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("An aware effective time is required") from error
    if set(spec) != allowed:
        raise ValueError("Unexpected or missing model parameters")
    normalized = dict(spec)
    if model in (TRANSFORMATION, SWAP):
        normalized["effective_at_utc"] = instant.isoformat()
        normalized["rule_recorded_at_utc"] = recorded.isoformat()
    return normalized


class TemporalModelError(ValueError):
    def __init__(self, state, reason):
        super().__init__(state + ": " + reason)
        self.state = state
        self.reason = reason


def execute_temporal_model(spec, resolution, *, enabled=True):
    """Execute a selected rule; output operations refer to selected evidence IDs."""
    try:
        spec = validate_model_spec(spec)
    except ValueError as error:
        state = "UNAVAILABLE" if str(error) == "MODEL_UNAVAILABLE" else "REJECTED"
        raise TemporalModelError(state, str(error)) from error
    if not enabled:
        raise TemporalModelError("UNAVAILABLE", "Model execution disabled")
    if resolution.status != "RESOLVED":
        raise TemporalModelError("FAILED", "Unresolved input")
    if (spec["model_id"] in (TRANSFORMATION, SWAP) and
            datetime.fromisoformat(spec["rule_recorded_at_utc"]) > resolution.known_at_utc):
        raise TemporalModelError("REJECTED", "Rule was recorded after knowledge cutoff")
    model = spec["model_id"]
    if model == "CAUSAL_SCENE_MODEL":
        raise TemporalModelError("REJECTED", "Causal scene requires bound scene evidence")
    discovered = next((entry for entry in discover_temporal_models()
                       if entry["model_id"] == model and entry["version"] == spec["version"]), None)
    if not discovered or discovered["availability"] != "AVAILABLE":
        raise TemporalModelError("UNAVAILABLE", "Selected model is not available")
    flip = (model == TRANSFORMATION and resolution.target_utc >=
            datetime.fromisoformat(spec["effective_at_utc"]))
    operations = [{"region_id": v.region.region_id, "version_id": v.version_id,
                   "source_pixel_sha256": v.region.pixel_sha256,
                   "operation": "REFLECT_X" if flip else "REUSE",
                   "x": v.region.x, "y": v.region.y}
                  for v in resolution.selected]
    if model == SWAP and resolution.target_utc >= datetime.fromisoformat(spec["effective_at_utc"]):
        if len(resolution.selected) != 2:
            raise TemporalModelError("REJECTED", "Swap requires exactly two regions")
        a, b = (v.region for v in resolution.selected)
        adjacent = ((a.x == b.x and abs(a.y-b.y) == a.height)
                    or (a.y == b.y and abs(a.x-b.x) == a.width))
        if ((a.width, a.height) != (b.width, b.height) or a.mask_path or b.mask_path
                or not adjacent):
            raise TemporalModelError("REJECTED", "Swap requires equal adjacent unmasked regions")
        operations[0].update(operation="PLACE_REGION", x=b.x, y=b.y)
        operations[1].update(operation="PLACE_REGION", x=a.x, y=a.y)
    region_states = [{"region_id": op["region_id"], "version_id": op["version_id"],
                      "state": "PRESERVED" if op["operation"] == "REUSE" else "TRANSFORMED",
                      "operation": op["operation"]} for op in operations]
    return {"requested": spec, "effective": spec, "availability": discovered["availability"],
            "selection": "SELECTED", "selection_reason": "EXPLICIT_RULE" if model in (TRANSFORMATION, SWAP)
                else "PRESERVATION_DEFAULT_OR_EXPLICIT", "execution": "EXECUTED",
            "target_utc": resolution.target_utc.isoformat(),
            "known_at_utc": resolution.known_at_utc.isoformat(),
            "classification": "INFERRED" if any(op["operation"] != "REUSE" for op in operations) or any(
                d.classification == "INFERRED" for d in resolution.decisions) else "KNOWN",
            "operations": operations,
            "execution_contract_version": EXECUTION_CONTRACT_VERSION,
            "pixel_state": "TRANSFORMED" if any(r["state"] == "TRANSFORMED" for r in region_states)
                else "PRESERVED",
            "region_states": region_states,
            "unknown_regions": [d.region_id for d in resolution.decisions if d.classification == "UNKNOWN"],
            "assumptions": ["SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET"] if model == PRESERVATION
                else ["DECLARED_RULE_EVALUATED_AT_TARGET"],
            "rules": [] if model == PRESERVATION else [{
                "reference": spec["rule_reference"], "recorded_at_utc": spec["rule_recorded_at_utc"],
                "effective_at_utc": spec["effective_at_utc"], "model_id": model,
                "applied": resolution.target_utc >= datetime.fromisoformat(spec["effective_at_utc"])}]}
