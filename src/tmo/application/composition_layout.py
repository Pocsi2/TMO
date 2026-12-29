"""Load explicitly supplied local layer layouts bound to a source screenshot."""
from datetime import datetime
import hashlib
import json
from PySide6.QtGui import QImage

from tmo.application.temporal_compositor import Layer, CompositionBlocked, compose
from tmo.infrastructure.v5_snapshots import safe_path, read_bounded


def render_layout(root, cid, target, source_sha256, source_observed_at_utc, source_png):
    path = safe_path(root, "composition_inputs/" + cid + ".json")
    if not path.is_file():
        raise CompositionBlocked("Verified layout and layer assets unavailable")
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000:
        raise CompositionBlocked("Layout exceeds size limit")
    doc = json.loads(raw)
    if doc["capture_id"] != cid or doc["target_utc"] != target or doc["source_sha256"] != source_sha256:
        raise CompositionBlocked("Layout does not match source and target")
    layers = []
    for item in doc["layers"]:
        if item["sha256"] == source_sha256:
            raise CompositionBlocked("Whole source screenshot cannot be used as a composition layer")
        if datetime.fromisoformat(item["observed_at_utc"]) > datetime.fromisoformat(source_observed_at_utc):
            raise CompositionBlocked("Layer observed after source")
        asset = safe_path(root, item["path"])
        layers.append(Layer(item["resource_id"], asset, item["sha256"], item["x"], item["y"],
            datetime.fromisoformat(item["observed_at_utc"]), tuple(item.get("dependencies", ())),
            item.get("required", True), item.get("fallback"), item.get("visible", True),
            item.get("opacity", 1.0), tuple(item["clip"]) if item.get("clip") else None))
    output, evidence = compose(layers, tuple(doc["size"]), datetime.fromisoformat(target))
    if hashlib.sha256(source_png).hexdigest() != source_sha256:
        raise CompositionBlocked("Source digest mismatch")
    source = QImage.fromData(source_png, "PNG").convertToFormat(QImage.Format_RGBA8888)
    reproduced = QImage.fromData(output, "PNG").convertToFormat(QImage.Format_RGBA8888)
    if source.isNull() or source != reproduced:
        raise CompositionBlocked("Layer layout does not reproduce observed source pixels")
    evidence.update(capture_id=cid, source_sha256=source_sha256,
                    layout_sha256=hashlib.sha256(raw).hexdigest(),
                    layout=doc, source_observed_at_utc=source_observed_at_utc)
    return output, evidence
