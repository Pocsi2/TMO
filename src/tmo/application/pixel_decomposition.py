"""Bounded pixel extraction and source reconstruction. No web semantics required."""
import hashlib
from uuid import NAMESPACE_URL, uuid5

from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage, QPainter

from tmo.domain.pixel_regions import PixelRegion, PixelRegionKind, RegionSpec
from tmo.domain.temporal import require_aware_utc
from tmo.infrastructure.v5_snapshots import inspect_png, publish_once, read_bounded, safe_path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def png_bytes(image):
    buffer = QBuffer()
    buffer.open(QIODevice.WriteOnly)
    if image.isNull() or not image.save(buffer, "PNG"):
        raise ValueError("PNG encoding failed")
    data = bytes(buffer.data())
    inspect_png(data)
    return data


def pixel_digest(image):
    normalized = image.convertToFormat(QImage.Format_RGBA8888)
    return digest(bytes(normalized.constBits()))


def decode(data):
    inspect_png(data)
    image = QImage.fromData(data, "PNG")
    if image.isNull():
        raise ValueError("Invalid PNG")
    return image


def publish_asset(root, data):
    sha = digest(data)
    relative = f"pixel_regions/{sha}.png"
    path = safe_path(root, relative)
    try:
        publish_once(path, data)
    except FileExistsError:
        if read_bounded(path) != data:
            raise ValueError("Pixel asset conflict")
    return relative, sha


def split_horizontal(width, height):
    """Deterministic two-strip partition, or one region for a one-row image."""
    if height < 2:
        return (RegionSpec(0, 0, width, height, 0),)
    half = height // 2
    return (RegionSpec(0, 0, width, half, 0), RegionSpec(0, half, width, height-half, 1))


def extract_regions(root, parent_image_id, source_png, observed_at_utc, specs, expected_sha256):
    observed_at_utc = require_aware_utc(observed_at_utc, "observed_at_utc")
    if not parent_image_id or digest(source_png) != expected_sha256:
        raise ValueError("Source identity or digest mismatch")
    image = decode(source_png)
    specs = tuple(specs)
    if not 1 <= len(specs) <= 256 or len({s.layer_order for s in specs}) != len(specs):
        raise ValueError("Invalid region count or layer order")
    if len({(s.x, s.y, s.width, s.height) for s in specs}) != len(specs):
        raise ValueError("Duplicate region geometry")
    # Validate every geometry and mask before publishing any assets.
    for s in specs:
        if (any(type(n) is not int for n in (s.x, s.y, s.width, s.height, s.layer_order))
                or min(s.x, s.y) < 0 or min(s.width, s.height) <= 0
                or s.x+s.width > image.width() or s.y+s.height > image.height()):
            raise ValueError("Region outside source")
        if s.mask_png is not None:
            mask = decode(s.mask_png)
            if (mask.width(), mask.height()) != (s.width, s.height) or not mask.hasAlphaChannel():
                raise ValueError("Mask must be an equally sized PNG with an alpha channel")
    if sum(s.width*s.height for s in specs) > 16_000_000:
        raise ValueError("Aggregate region pixel limit exceeded")
    regions = []
    for s in sorted(specs, key=lambda item: item.layer_order):
        crop = image.copy(s.x, s.y, s.width, s.height)
        data = png_bytes(crop)
        path, sha = publish_asset(root, data)
        mask_path, mask_sha = publish_asset(root, s.mask_png) if s.mask_png is not None else (None, None)
        rid = str(uuid5(NAMESPACE_URL, f"tmo:pixel-region:{parent_image_id}:{s.x}:{s.y}:{s.width}:{s.height}"))
        regions.append(PixelRegion(rid, parent_image_id, s.x, s.y, s.width, s.height,
            s.layer_order, observed_at_utc.isoformat(), PixelRegionKind.OBSERVED,
            pixel_digest(crop), sha, path, mask_sha, mask_path,
            f"RECTANGULAR_CROP_OF_SHA256:{expected_sha256}"))
    return tuple(regions)


def load_region(root, region):
    data = read_bounded(safe_path(root, region.artifact_path))
    if digest(data) != region.artifact_sha256:
        raise ValueError("Region artifact digest mismatch")
    image = decode(data)
    if (image.width(), image.height()) != (region.width, region.height) or pixel_digest(image) != region.pixel_sha256:
        raise ValueError("Region pixel digest or dimensions mismatch")
    return image


def reconstruct_regions(root, regions, size):
    """Reassemble observed crops in layer order; masks use source-over alpha."""
    width, height = size
    if min(size) <= 0 or max(size) > 8192 or width*height > 16_000_000:
        raise ValueError("Invalid canvas")
    regions = tuple(regions)
    if not 1 <= len(regions) <= 256 or len({r.layer_order for r in regions}) != len(regions):
        raise ValueError("Invalid region count or layer order")
    if sum(r.width*r.height for r in regions) > 16_000_000:
        raise ValueError("Aggregate region pixel limit exceeded")
    canvas = QImage(width, height, QImage.Format_RGBA8888)
    if canvas.isNull():
        raise ValueError("Canvas allocation failed")
    canvas.fill(0)
    for r in sorted(regions, key=lambda item: item.layer_order):
        if min(r.x, r.y) < 0 or r.x+r.width > width or r.y+r.height > height:
            raise ValueError("Region outside canvas")
        image = load_region(root, r)
        if r.mask_path:
            mask_data = read_bounded(safe_path(root, r.mask_path))
            if digest(mask_data) != r.mask_sha256:
                raise ValueError("Mask digest mismatch")
            mask = decode(mask_data)
            if mask.size() != image.size() or not mask.hasAlphaChannel():
                raise ValueError("Invalid mask")
            image = image.convertToFormat(QImage.Format_ARGB32_Premultiplied)
            mp = QPainter(image)
            mp.setCompositionMode(QPainter.CompositionMode_DestinationIn)
            mp.drawImage(0, 0, mask)
            mp.end()
            painter = QPainter(canvas)
            try:
                painter.setCompositionMode(QPainter.CompositionMode_SourceOver)
                painter.drawImage(r.x, r.y, image)
            finally:
                painter.end()
        else:
            # Copy RGBA scanlines directly. QPainter premultiplication can discard
            # RGB values under zero alpha even in Source composition mode.
            image = image.convertToFormat(QImage.Format_RGBA8888)
            src, dst = image.constBits(), canvas.bits()
            for row in range(r.height):
                start = row * image.bytesPerLine()
                dest = (r.y + row) * canvas.bytesPerLine() + r.x * 4
                dst[dest:dest+r.width*4] = src[start:start+r.width*4]
    return png_bytes(canvas)
