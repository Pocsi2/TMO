"""Target-bound snapshot registration and immutable PNG publication for v5."""
from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import zlib
from urllib.parse import urlsplit
from uuid import uuid4

from tmo.domain.events import EventEnvelope

MAX_BYTES = 32 * 1024 * 1024
RENDERER = "verified-snapshot-copy/1"


def safe_path(root, relative):
    root = Path(root).resolve()
    relative = Path(relative)
    if relative.is_absolute() or ".." in relative.parts:
        raise ValueError("Unsafe artifact path")
    path = root / relative
    current = root
    for part in relative.parts:
        current = current / part
        if current.is_symlink() or getattr(current, "is_junction", lambda: False)():
            raise ValueError("Linked artifact path")
    if not path.resolve().is_relative_to(root):
        raise ValueError("Artifact escapes workspace")
    return path


def read_bounded(path):
    with Path(path).open("rb") as stream:
        content = stream.read(MAX_BYTES+1)
    if len(content) > MAX_BYTES:
        raise ValueError("PNG exceeds byte limit")
    return content


def inspect_png(content):
    """Validate chunk integrity and bounds before asking Qt to decode pixels."""
    if len(content) > MAX_BYTES or content[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("Invalid or oversized PNG")
    pos, dimensions, ended, has_data = 8, None, False, False
    while pos + 12 <= len(content):
        size = struct.unpack_from(">I", content, pos)[0]
        end = pos+12+size
        if end > len(content):
            raise ValueError("Truncated PNG")
        tag = content[pos+4:pos+8]
        data = memoryview(content)[pos+8:pos+8+size]
        crc = zlib.crc32(data, zlib.crc32(tag)) & 0xffffffff
        if crc != struct.unpack_from(">I", content, pos+8+size)[0]:
            raise ValueError("PNG checksum mismatch")
        if tag == b"IHDR":
            if pos != 8 or size != 13:
                raise ValueError("Invalid PNG header")
            width, height = struct.unpack_from(">II", data)
            if not 0 < width <= 8192 or not 0 < height <= 8192 or width*height > 16_000_000:
                raise ValueError("PNG dimensions exceed limits")
            dimensions = width, height
        elif tag == b"acTL":
            raise ValueError("Animated PNG is unsupported")
        elif tag == b"IDAT":
            has_data = True
        elif tag == b"IEND":
            ended = size == 0 and end == len(content)
            break
        pos = end
    if not dimensions or not ended or not has_data:
        raise ValueError("Incomplete PNG")
    from PySide6.QtGui import QImage
    image = QImage.fromData(content, "PNG")
    if image.isNull() or (image.width(), image.height()) != dimensions:
        raise ValueError("PNG decode failed")
    return dimensions


def publish_once(path, content):
    """Durable same-volume publication without replacing existing bytes."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix="."+path.name+"-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if Path(name).read_bytes() != content:
            raise OSError("Staging readback mismatch")
        os.link(name, path)
        if path.read_bytes() != content:
            raise OSError("Published readback mismatch")
    finally:
        if os.path.exists(name):
            os.unlink(name)


def canonical_target(text):
    from tmo.domain.temporal import require_aware_utc
    return require_aware_utc(datetime.fromisoformat(text), "target").isoformat()


@dataclass(frozen=True)
class BlockedReason:
    reason: str
    reason_code: str | None = None
    missing_inputs: tuple = ()
    semantic_diagnostic: dict | None = None


@dataclass(frozen=True)
class ResolvedRenderInputs:
    snapshot_id: str
    manifest: dict
    content: bytes


class SnapshotRegistry:
    """Only the explicit local operator registration command writes trusted entries."""
    def __init__(self, store, root, clock):
        self.store, self.root, self.clock = store, Path(root).resolve(), clock

    def register(self, *, url, target, png, expected_sha256, version, operator, provenance, viewport):
        config = safe_path(self.root, "trusted_operators.json")
        try:
            operators = json.loads(config.read_text(encoding="utf-8"))
        except (OSError, ValueError) as error:
            raise ValueError("Configure trusted_operators.json before registration") from error
        if not isinstance(operators, list) or operator not in operators:
            raise ValueError("Operator is not registered in trusted_operators.json")
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or not parts.hostname or parts.username
                or parts.password or parts.query or parts.fragment):
            raise ValueError("Invalid source URL")
        if not all(isinstance(x, str) and x.strip() for x in (version, operator, provenance)):
            raise ValueError("Version, operator and provenance are required")
        if (len(viewport) != 2 or any(type(n) is not int or not 0 < n <= 8192 for n in viewport)):
            raise ValueError("Invalid viewport")
        target = canonical_target(target)
        if any(e.envelope.event_type == "V5SnapshotRegistered"
               and e.envelope.payload.get("url") == url
               and e.envelope.payload.get("target_utc") == target for e in self.store.list_events()):
            raise ValueError("A snapshot is already registered for this URL and target")
        content = read_bounded(png)
        digest = hashlib.sha256(content).hexdigest()
        if digest != expected_sha256:
            raise ValueError("Operator supplied SHA-256 does not match")
        width, height = inspect_png(content)
        sid = str(uuid4())
        relative = "snapshots/"+sid+".png"
        publish_once(safe_path(self.root, relative), content)
        manifest = dict(snapshot_id=sid, url=url, target_utc=target, version=version,
                        operator=operator, provenance=provenance, viewport=list(viewport),
                        sha256=digest, width=width, height=height, byte_size=len(content),
                        path=relative, renderer_version=RENDERER)
        event = EventEnvelope(uuid4(), "V5SnapshotRegistered", "snapshot:"+sid, 1,
                              self.clock.now_utc(), manifest, "snapshot:"+sid,
                              idempotency_key="v5:snapshot:registered")
        self.store.append(event)
        return sid

    def resolve(self, url, target):
        matches = [e.envelope for e in self.store.list_events()
                   if e.envelope.event_type == "V5SnapshotRegistered"
                   and e.envelope.payload["url"] == url and e.envelope.payload["target_utc"] == target]
        if not matches:
            return BlockedReason("No trusted snapshot registered for this URL and exact target")
        if len(matches) != 1:
            return BlockedReason("Multiple registered snapshots match; source selection is ambiguous")
        m = dict(matches[0].payload)
        try:
            content = read_bounded(safe_path(self.root, m["path"]))
            if len(content) != m["byte_size"] or hashlib.sha256(content).hexdigest() != m["sha256"]:
                return BlockedReason("Registered snapshot hash or size mismatch")
            if inspect_png(content) != (m["width"], m["height"]):
                return BlockedReason("Registered snapshot dimensions mismatch")
            if m["renderer_version"] != RENDERER:
                return BlockedReason("Unsupported renderer version")
        except ValueError as error:
            return BlockedReason(str(error))
        except FileNotFoundError:
            return BlockedReason("Registered snapshot file is missing")
        return ResolvedRenderInputs(m["snapshot_id"], m, content)
