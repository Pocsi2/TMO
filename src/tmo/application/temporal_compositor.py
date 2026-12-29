"""Deterministic raster composition of verified, explicitly positioned layers."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter

from tmo.domain.temporal import require_aware_utc
from tmo.infrastructure.v5_snapshots import inspect_png, read_bounded

VERSION = "temporal-raster-layers/1"
STRATEGY = "CARRY_FORWARD_LAST_OBSERVATION"
ASSUMPTION = "SOURCE_STATE_HELD_CONSTANT_UNTIL_TARGET"


class CompositionBlocked(ValueError):
    pass


@dataclass(frozen=True)
class Layer:
    resource_id: str
    path: Path
    sha256: str
    x: int
    y: int
    observed_at_utc: datetime
    dependencies: tuple[str, ...] = ()
    required: bool = True
    fallback: str | None = None
    visible: bool = True
    opacity: float = 1.0
    clip: tuple[int, int, int, int] | None = None


def compose(layers, size, target, strategy=STRATEGY, background="transparent"):
    """Layer order is paint order. Return PNG bytes and evidence; never copy a page PNG."""
    target = require_aware_utc(target, "target")
    if (strategy != STRATEGY or len(size) != 2 or any(type(v) is not int for v in size)
            or min(size) <= 0 or max(size) > 8192 or size[0]*size[1] > 16_000_000):
        raise CompositionBlocked("Unsupported strategy or canvas")
    layers = tuple(layers)
    by_id = {layer.resource_id: layer for layer in layers}
    if len(by_id) != len(layers) or not layers or len(layers) > 256 or not any(l.visible for l in layers):
        raise CompositionBlocked("Missing or duplicate layers")
    resolved, visiting, decisions = {}, set(), {}
    decoded_pixels = 0

    def resolve(key):
        nonlocal decoded_pixels
        if key in resolved:
            return resolved[key]
        if key in visiting:
            raise CompositionBlocked("Resource dependency cycle")
        layer = by_id.get(key)
        if layer is None:
            raise CompositionBlocked("Missing dependency: " + key)
        visiting.add(key)
        try:
            if require_aware_utc(layer.observed_at_utc, "observed_at") >= target:
                raise CompositionBlocked("Resource must precede target: " + key)
            if not 0 <= layer.opacity <= 1 or (layer.clip and (len(layer.clip) != 4 or min(layer.clip[2:]) <= 0)):
                raise CompositionBlocked("Invalid layer geometry: " + key)
            for dependency in layer.dependencies:
                if resolve(dependency) is None:
                    raise CompositionBlocked("Unresolved dependency: " + dependency)
            data = read_bounded(layer.path)
            if hashlib.sha256(data).hexdigest() != layer.sha256:
                raise CompositionBlocked("Resource digest mismatch: " + key)
            dimensions = inspect_png(data)
            decoded_pixels += dimensions[0] * dimensions[1]
            if decoded_pixels > 16_000_000:
                raise CompositionBlocked("Aggregate resource pixel limit exceeded")
            image = QImage.fromData(data, "PNG")
            if image.isNull() or (image.width(), image.height()) != dimensions:
                raise CompositionBlocked("Invalid layer: " + key)
            resolved[key] = image
            decisions[key] = {"resource_id": key, "sha256": layer.sha256,
                "observed_at_utc": layer.observed_at_utc.isoformat(), "dimensions": list(dimensions),
                "position": [layer.x, layer.y], "dependencies": list(layer.dependencies), "decision": "REUSED"}
            return image
        except (OSError, ValueError) as error:
            if layer.fallback:
                image = resolve(layer.fallback)
                resolved[key] = image
                decisions[key] = {"resource_id": key, "decision": "FALLBACK", "fallback": layer.fallback}
                return image
            if not layer.required:
                resolved[key] = None
                decisions[key] = {"resource_id": key, "decision": "MISSING"}
                return None
            raise CompositionBlocked(str(error)) from error
        finally:
            visiting.remove(key)

    canvas = QImage(*size, QImage.Format_ARGB32_Premultiplied)
    if canvas.isNull():
        raise CompositionBlocked("Canvas allocation failed")
    if background not in ("transparent", "white"):
        raise CompositionBlocked("Unsupported canvas background")
    canvas.fill(0 if background == "transparent" else 0xffffffff)
    painter = QPainter(canvas)
    try:
        for layer in layers:
            if not layer.visible:
                decisions[layer.resource_id] = {"resource_id": layer.resource_id, "decision": "HIDDEN"}
                continue
            image = resolve(layer.resource_id)
            if image is not None:
                from PySide6.QtCore import QRect
                painter.save()
                painter.setOpacity(layer.opacity)
                if layer.clip:
                    painter.setClipRect(QRect(*layer.clip))
                painter.drawImage(layer.x, layer.y, image)
                painter.restore()
    finally:
        painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not canvas.save(buffer, "PNG"):
        raise ValueError("Composition encoding failed")
    output = bytes(buffer.data())
    inspect_png(output)
    return output, {"renderer_version": VERSION, "strategy": strategy, "assumption": ASSUMPTION,
        "background": background,
        "target_utc": target.isoformat(), "dimensions": list(size),
        "projection_sha256": hashlib.sha256(output).hexdigest(),
        "paint_order": [layer.resource_id for layer in layers], "decisions": list(decisions.values()),
        "status": "MATERIALIZED"}
