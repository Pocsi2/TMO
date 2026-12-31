"""Deterministic raster composition of verified, explicitly positioned layers."""
from dataclasses import dataclass
from datetime import datetime
import hashlib
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, Qt
from PySide6.QtGui import QImage, QPainter, QTransform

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
    mask_path: Path | None = None
    mask_sha256: str | None = None
    quarter_turns: int = 0
    flip_x: bool = False
    flip_y: bool = False
    blend: str = "SOURCE_OVER"


def compose(layers, size, target, strategy=STRATEGY, background="transparent", assumption=ASSUMPTION):
    """Layer order is paint order. Return PNG bytes and evidence; never copy a page PNG."""
    target = require_aware_utc(target, "target")
    if (strategy != STRATEGY or len(size) != 2 or any(type(v) is not int for v in size)
            or min(size) <= 0 or max(size) > 8192 or size[0]*size[1] > 16_000_000):
        raise CompositionBlocked("Unsupported strategy or canvas")
    if assumption not in (ASSUMPTION, "SOURCE_PIXELS_TRANSFORMED_BY_EXPLICIT_RULE"):
        raise CompositionBlocked("Unsupported temporal assumption")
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
            if require_aware_utc(layer.observed_at_utc, "observed_at") > target:
                raise CompositionBlocked("Resource must not follow target: " + key)
            if not 0 <= layer.opacity <= 1 or (layer.clip and (len(layer.clip) != 4 or min(layer.clip[2:]) <= 0)):
                raise CompositionBlocked("Invalid layer geometry: " + key)
            if layer.quarter_turns not in (0, 1, 2, 3) or layer.blend not in ("SOURCE", "SOURCE_OVER"):
                raise CompositionBlocked("Unsupported layer transformation: " + key)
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
            if layer.mask_path:
                mask_data = read_bounded(layer.mask_path)
                if not layer.mask_sha256 or hashlib.sha256(mask_data).hexdigest() != layer.mask_sha256:
                    raise CompositionBlocked("Mask digest mismatch: " + key)
                if inspect_png(mask_data) != dimensions:
                    raise CompositionBlocked("Mask dimensions mismatch: " + key)
                mask = QImage.fromData(mask_data, "PNG")
                if not mask.hasAlphaChannel():
                    raise CompositionBlocked("Mask lacks alpha: " + key)
                image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
                painter = QPainter(image)
                painter.setCompositionMode(QPainter.CompositionMode_DestinationIn)
                painter.drawImage(0, 0, mask)
                painter.end()
            if layer.flip_x or layer.flip_y:
                image = image.mirrored(layer.flip_x, layer.flip_y)
            if layer.quarter_turns:
                image = image.transformed(QTransform().rotate(90*layer.quarter_turns), Qt.FastTransformation)
            resolved[key] = image
            decisions[key] = {"resource_id": key, "sha256": layer.sha256,
                "observed_at_utc": layer.observed_at_utc.isoformat(), "dimensions": list(dimensions),
                "position": [layer.x, layer.y], "dependencies": list(layer.dependencies), "decision": "REUSED"}
            if layer.mask_path or layer.quarter_turns or layer.flip_x or layer.flip_y or layer.blend != "SOURCE_OVER":
                decisions[key].update(mask_sha256=layer.mask_sha256, quarter_turns=layer.quarter_turns,
                                      flip=[layer.flip_x, layer.flip_y], blend=layer.blend)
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

    # Preserve unassociated RGB for exact, untransformed region replacement.
    exact_replace = all(l.blend == "SOURCE" and not l.mask_path and not l.clip
                        and not l.quarter_turns and not l.flip_x and not l.flip_y
                        and l.opacity == 1 for l in layers)
    canvas = QImage(*size, QImage.Format_RGBA8888 if exact_replace else QImage.Format_ARGB32_Premultiplied)
    if canvas.isNull():
        raise CompositionBlocked("Canvas allocation failed")
    if background not in ("transparent", "white"):
        raise CompositionBlocked("Unsupported canvas background")
    canvas.fill(0 if background == "transparent" else 0xffffffff)
    painter = None if exact_replace else QPainter(canvas)
    try:
        for layer in layers:
            if not layer.visible:
                decisions[layer.resource_id] = {"resource_id": layer.resource_id, "decision": "HIDDEN"}
                continue
            image = resolve(layer.resource_id)
            if image is not None:
                if exact_replace:
                    image = image.convertToFormat(QImage.Format_RGBA8888)
                    left, top = max(0, layer.x), max(0, layer.y)
                    right, bottom = min(size[0], layer.x+image.width()), min(size[1], layer.y+image.height())
                    src, dst = image.constBits(), canvas.bits()
                    for y in range(top, bottom):
                        if right <= left:
                            break
                        start = (y-layer.y)*image.bytesPerLine() + (left-layer.x)*4
                        dest = y*canvas.bytesPerLine() + left*4
                        dst[dest:dest+(right-left)*4] = src[start:start+(right-left)*4]
                    continue
                from PySide6.QtCore import QRect
                painter.save()
                painter.setOpacity(layer.opacity)
                if layer.blend == "SOURCE":
                    painter.setCompositionMode(QPainter.CompositionMode_Source)
                if layer.clip:
                    painter.setClipRect(QRect(*layer.clip))
                painter.drawImage(layer.x, layer.y, image)
                painter.restore()
    finally:
        if painter is not None:
            painter.end()
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if exact_replace:
        # Qt otherwise derives PNG pHYs from the current screen/application.
        # Fix it for pixel compositions so replay is byte reproducible.
        canvas.setDotsPerMeterX(3780)
        canvas.setDotsPerMeterY(3780)
    if not canvas.save(buffer, "PNG"):
        raise ValueError("Composition encoding failed")
    output = bytes(buffer.data())
    inspect_png(output)
    return output, {"renderer_version": VERSION, "strategy": strategy, "assumption": assumption,
        "background": background,
        "target_utc": target.isoformat(), "dimensions": list(size),
        "projection_sha256": hashlib.sha256(output).hexdigest(),
        "paint_order": [layer.resource_id for layer in layers], "decisions": list(decisions.values()),
        "status": "MATERIALIZED"}
