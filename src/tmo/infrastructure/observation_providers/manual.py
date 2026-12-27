"""Explicit operator submission of a PNG; never scans files or the clipboard."""
from dataclasses import dataclass
from datetime import datetime, timedelta
import re
import struct
import zlib
from uuid import uuid4

from tmo.domain.provider_contracts import ObservationType as Kind, ProviderCapabilities
from tmo.domain.temporal import require_aware_utc
from tmo.domain.events import EventEnvelope
from .base import AuthorizedProvider


def validate_png(content):
    if not isinstance(content, bytes) or len(content) > 32 * 1024 * 1024 or content[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("a bounded PNG is required")
    pos, compressed, dimensions, ended = 8, bytearray(), None, False
    while pos + 12 <= len(content):
        size = struct.unpack_from(">I", content, pos)[0]
        tag = content[pos+4:pos+8]
        end = pos + 12 + size
        if end > len(content):
            raise ValueError("truncated PNG")
        data = content[pos+8:pos+8+size]
        crc = struct.unpack_from(">I", content, pos+8+size)[0]
        if zlib.crc32(tag + data) & 0xffffffff != crc:
            raise ValueError("invalid PNG checksum")
        if tag == b"IHDR":
            if pos != 8 or size != 13:
                raise ValueError("invalid PNG header")
            width, height, depth, color, compression, filtering, interlace = struct.unpack(">IIBBBBB", data)
            channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(color)
            if not channels or depth != 8 or compression or filtering or interlace or not 0 < width <= 4096 or not 0 < height <= 4096:
                raise ValueError("unsupported PNG format or dimensions")
            dimensions = width, height, channels
        elif tag == b"IDAT":
            compressed.extend(data)
        elif tag == b"IEND":
            if size or end != len(content):
                raise ValueError("invalid PNG end")
            ended = True
            break
        pos = end
    if not dimensions or not ended or not compressed:
        raise ValueError("incomplete PNG")
    width, height, channels = dimensions
    expected = (width * channels + 1) * height
    decoder = zlib.decompressobj()
    try:
        pixels = decoder.decompress(compressed, expected + 1)
    except zlib.error as error:
        raise ValueError("invalid PNG image data") from error
    if (len(pixels) != expected or not decoder.eof or decoder.unused_data
            or any(pixels[i] > 4 for i in range(0, expected, width * channels + 1))):
        raise ValueError("invalid PNG scanlines")
    return width, height


@dataclass(frozen=True)
class ManualSubmission:
    operator_id: str
    authorization_reference: str
    original_url: str
    observed_at_utc: datetime
    png: bytes
    declaration: str
    browser_identification: str | None = None


class ManualVisualObservationProvider(AuthorizedProvider):
    provider_id = "manual-visual"
    capabilities = ProviderCapabilities(frozenset({Kind.MANUAL_SCREENSHOT}),
        ("Requires explicit operator submission; no automated navigation",), True,
        ("Operator and source screenshot authorization",), ("operator_id", "declaration", "sha256"))

    def __init__(self, authorize, artifacts, store, operator_authorize, *, clock=None):
        super().__init__(authorize, artifacts, clock=clock)
        self.store, self.operator_authorize = store, operator_authorize

    async def observe(self, request, submission):
        self.require_type(request)
        reference = self.require_authorized(request.requested_url, Kind.MANUAL_SCREENSHOT)
        if (not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", submission.operator_id)
                or submission.authorization_reference != reference or submission.original_url != request.requested_url
                or not submission.declaration.strip() or len(submission.declaration) > 1024
                or not self.operator_authorize(submission.operator_id, reference)):
            raise PermissionError("operator identity, matching permission and provenance are required")
        observed = require_aware_utc(submission.observed_at_utc, "observed_at_utc")
        if (observed > self.clock.now_utc() or not request.target_utc - timedelta(seconds=10)
                <= observed <= request.target_utc + timedelta(seconds=30)):
            raise ValueError("manual observation timestamp is outside the physical capture window")
        width, height = validate_png(submission.png)
        result = self.record(request, Kind.MANUAL_SCREENSHOT, observed, reference, submission.png,
            {"requested_url": request.requested_url, "operator_id": submission.operator_id,
             "declaration": submission.declaration, "browser_identification": submission.browser_identification,
             "image_dimensions": [width, height], "format": "PNG", "origin": "manual_submission"}, exclusive=True)
        self.store.append(EventEnvelope(uuid4(), "ManualEvidenceImported", request.capture_id, 1,
            self.clock.now_utc(), {"operator_id": submission.operator_id, "authorization_reference": reference,
            "observed_at_utc": observed.isoformat(), "sha256": result.artifact_sha256,
            "provenance_reference": result.provenance_reference}, request.capture_id,
            idempotency_key=f"manual-import:{result.artifact_sha256}"))
        return result
