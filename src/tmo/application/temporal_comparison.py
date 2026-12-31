"""Read-only comparison of verified image and resource evidence."""
from collections import Counter, defaultdict
import hashlib
import json

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter

from tmo.infrastructure.v5_snapshots import safe_path, read_bounded, inspect_png


def load_inventory(root, cid, digest, source_sha256):
    """Load only a layout whose digest was bound to a physical capture event."""
    if not digest:
        return None
    import re
    if not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Invalid inventory digest")
    path = safe_path(root, f"composition_inputs/{cid}/{digest}.json")
    with path.open("rb") as stream:
        raw = stream.read(1_000_001)
    if len(raw) > 1_000_000 or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError("Inventory integrity mismatch")
    doc = json.loads(raw)
    if doc.get("capture_id") != cid or doc.get("source_sha256") != source_sha256:
        raise ValueError("Inventory capture binding mismatch")
    if doc.get("manifest_schema") != "temporal-composition/1":
        return None
    verified = set()
    for layer in doc["layers"]:
        key = (layer["path"], layer["sha256"], tuple(layer["dimensions"]))
        if key in verified:
            continue
        asset = read_bounded(safe_path(root, layer["path"]))
        if hashlib.sha256(asset).hexdigest() != layer["sha256"] or list(inspect_png(asset)) != layer["dimensions"]:
            raise ValueError("Inventory resource integrity mismatch")
        verified.add(key)
    return doc


def compare_resources(projected, observed):
    if projected is None or observed is None:
        return {"status": "UNKNOWN", "reason": "Verified resource inventory unavailable"}

    def index(doc):
        result = defaultdict(list)
        for layer in doc["layers"]:
            key = (layer.get("resource_type"), layer.get("locator_sha256"))
            if not all(key):
                raise ValueError("Resource identity unavailable")
            result[key].append(layer)
        return result

    a, b = index(projected), index(observed)
    changes = []
    for key in sorted(a.keys() | b.keys()):
        before, after = a.get(key, []), b.get(key, [])
        old = Counter(x["sha256"] for x in before)
        new = Counter(x["sha256"] for x in after)
        if not before:
            kind = "ADDED"
        elif not after:
            kind = "REMOVED"
        elif old != new:
            kind = "CHANGED"
        elif Counter((x["sha256"], x["x"], x["y"]) for x in before) != Counter(
                (x["sha256"], x["x"], x["y"]) for x in after):
            kind = "MOVED"
        else:
            kind = "UNCHANGED"
        changes.append({"resource_type": key[0], "locator_sha256": key[1], "change": kind,
                        "projected_hashes": sorted(old.elements()), "observed_hashes": sorted(new.elements())})
    return {"status": "COMPARED", "scope": "SUPPORTED_STATIC_LAYER_INVENTORY", "resources": changes}


def layout_matches_image(root, doc, content):
    """Check whether the extracted layers actually explain the factual pixels."""
    if doc is None:
        return False
    from tmo.infrastructure.v5_snapshots import inspect_png
    width, height = inspect_png(content)
    if doc.get("size") != [width, height] or doc.get("background") != "white":
        return False
    canvas = QImage(width, height, QImage.Format_ARGB32_Premultiplied)
    if canvas.isNull():
        return False
    canvas.fill(0xffffffff)
    painter = QPainter(canvas)
    images, pixels = {}, 0
    try:
        for layer in doc["layers"]:
            pixels += layer["dimensions"][0] * layer["dimensions"][1]
            if pixels > 16_000_000:
                return False
            key = (layer["path"], layer["sha256"])
            if key not in images:
                data = read_bounded(safe_path(root, layer["path"]))
                if hashlib.sha256(data).hexdigest() != layer["sha256"]:
                    raise ValueError("Inventory resource integrity mismatch")
                image = QImage.fromData(data, "PNG")
                if image.isNull() or [image.width(), image.height()] != layer["dimensions"]:
                    raise ValueError("Inventory resource dimensions mismatch")
                images[key] = image
            image = images[key]
            painter.drawImage(layer["x"], layer["y"], image)
    finally:
        painter.end()
    factual = QImage.fromData(content, "PNG").convertToFormat(QImage.Format_RGBA8888)
    return canvas.convertToFormat(QImage.Format_RGBA8888) == factual


def compare_pixels(projected, observed, *, stable_encoding=False):
    a = QImage.fromData(projected, "PNG").convertToFormat(QImage.Format_RGBA8888)
    b = QImage.fromData(observed, "PNG").convertToFormat(QImage.Format_RGBA8888)
    if a.isNull() or b.isNull():
        raise ValueError("Invalid comparison image")
    if a.size() != b.size():
        return {"status": "DIFFERENT_DIMENSIONS", "projected_dimensions": [a.width(), a.height()],
                "observed_dimensions": [b.width(), b.height()], "changed_pixels": None}, None
    av, bv = a.constBits().cast("I"), b.constBits().cast("I")
    mask = bytearray(a.width() * a.height() * 4)
    # RGBA8888 is byte ordered; write the highlight as bytes independent of host endianness.
    changed = 0
    for i, (x, y) in enumerate(zip(av, bv)):
        if x != y:
            changed += 1
            mask[i*4:i*4+4] = b"\xff\x00\x00\xff"
    image = QImage(mask, a.width(), a.height(), a.width()*4, QImage.Format_RGBA8888).copy()
    if stable_encoding:
        image.setDotsPerMeterX(3780)
        image.setDotsPerMeterY(3780)
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if not image.save(buffer, "PNG"):
        raise ValueError("Difference image encoding failed")
    return {"status": "PIXEL_EQUAL" if not changed else "PIXEL_DIFFERENT", "method": "QT_RGBA8888_EXACT",
            "dimensions": [a.width(), a.height()], "changed_pixels": changed,
            "total_pixels": a.width()*a.height()}, bytes(buffer.data())
