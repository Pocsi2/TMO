"""Bounded content-addressed storage for provider artifacts and manifests."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile


class ProviderArtifactStore:
    def __init__(self, root, max_bytes=32 * 1024 * 1024):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.max_bytes = max_bytes

    def _path(self, reference):
        if not isinstance(reference, str) or not re.fullmatch(r"[0-9a-f]{64}", reference):
            raise ValueError("invalid content reference")
        return self.root / (reference + ".blob")

    def put(self, content, *, exclusive=False):
        if not isinstance(content, bytes) or not 0 < len(content) <= self.max_bytes:
            raise ValueError("artifact is empty or exceeds size limit")
        digest = hashlib.sha256(content).hexdigest()
        target = self._path(digest)
        fd, temporary = tempfile.mkstemp(dir=self.root, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, target)
            except FileExistsError:
                if exclusive:
                    raise ValueError("artifact already exists") from None
                pass
            if self.get(digest) != content:
                raise IOError("stored artifact differs from supplied bytes")
        finally:
            os.unlink(temporary)
        return digest

    def get(self, reference):
        path = self._path(reference)
        if path.stat().st_size > self.max_bytes:
            raise IOError("stored artifact exceeds size limit")
        content = path.read_bytes()
        if hashlib.sha256(content).hexdigest() != reference:
            raise IOError("stored artifact failed SHA-256 verification")
        return content

    def put_manifest(self, manifest):
        return self.put(json.dumps(manifest, sort_keys=True, separators=(",", ":"), allow_nan=False).encode())

    def get_manifest(self, reference):
        return json.loads(self.get(reference))
