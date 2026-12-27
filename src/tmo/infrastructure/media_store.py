"""Atomic durable screenshot storage with read-back integrity verification."""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
from pathlib import Path
from tmo.infrastructure.access_forensics import stage


class MediaIntegrityError(IOError):
    pass


class MediaStore:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def store(self, request_id: str, attempt_id: str, content: bytes) -> tuple[Path, int, str]:
        if (re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id) is None
                or re.fullmatch(r"[A-Za-z0-9_-]{1,128}", attempt_id) is None or not content):
            raise ValueError("request, attempt, and screenshot bytes are required")
        target_dir = (self.root / request_id).resolve()
        if self.root not in target_dir.parents:
            raise ValueError("request ID escapes media root")
        target_dir.mkdir(parents=True, exist_ok=True)
        target = target_dir / f"{attempt_id}.png"
        digest = hashlib.sha256(content).hexdigest()
        fd, temporary = tempfile.mkstemp(prefix=f".{attempt_id}.", suffix=".tmp", dir=target_dir)
        try:
            with stage("media_write"):
                with os.fdopen(fd, "wb") as stream:
                    stream.write(content)
                    stream.flush()
                    os.fsync(stream.fileno())
            # Publish without replacing an existing capture on any supported platform.
            os.link(temporary, target)
            with stage("media_hash_verification"):
                actual = target.read_bytes()
                actual_digest = hashlib.sha256(actual).hexdigest()
                if len(actual) != len(content) or actual_digest != digest:
                    raise MediaIntegrityError("stored screenshot failed read-back verification")
            return target, len(actual), actual_digest
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)

    def verify(self, path, expected_size, expected_sha256):
        target = Path(path).resolve()
        if self.root not in target.parents:
            raise ValueError("media path escapes storage root")
        if target.stat().st_size != expected_size:
            raise MediaIntegrityError("stored screenshot size mismatch")
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        if digest != expected_sha256:
            raise MediaIntegrityError("stored screenshot failed SHA-256 verification")
        return target
