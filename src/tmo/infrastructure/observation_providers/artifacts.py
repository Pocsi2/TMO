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
        self.staging = self.root / ".staging"
        self.manifests = self.root / "evidence"
        self.staging.mkdir(exist_ok=True)
        self.manifests.mkdir(exist_ok=True)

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

    @staticmethod
    def _identity(value):
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
            raise ValueError("invalid evidence identity")
        return value

    @staticmethod
    def _publish(path, content):
        # Hard-link publication is atomic and refuses to replace existing evidence.
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporary = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as stream:
                stream.write(content)
                stream.flush()
                os.fsync(stream.fileno())
            try:
                os.link(temporary, path)
            except FileExistsError:
                if path.read_bytes() != content:
                    raise ValueError("evidence identity already has different content") from None
        finally:
            os.unlink(temporary)

    def _locations(self, capture_id, observation_id):
        capture = self._identity(capture_id)
        observation = self._identity(observation_id)
        return (self.staging / capture / observation,
                self.manifests / capture / (observation + ".json"))

    def stage_evidence(self, capture_id, observation_id, observation_type, content, provenance_reference):
        from tmo.domain.provider_contracts import ObservationType
        kind = ObservationType(observation_type)
        if kind == ObservationType.UNAVAILABLE:
            raise ValueError("unavailable results cannot stage factual media")
        if not isinstance(content, bytes) or not 0 < len(content) <= self.max_bytes:
            raise ValueError("artifact is empty or exceeds size limit")
        # Only content-addressed references and fixed metadata enter the manifest.
        provenance = self.get_manifest(provenance_reference)
        stage, final = self._locations(capture_id, observation_id)
        digest = hashlib.sha256(content).hexdigest()
        if (provenance.get("capture_id") != capture_id or provenance.get("artifact_sha256") != digest
                or provenance.get("observation_type") != kind.value):
            raise ValueError("staged evidence provenance does not match content")
        manifest = {"capture_id": capture_id, "observation_id": observation_id,
                    "observation_type": kind.value, "artifact_reference": digest,
                    "artifact_sha256": digest, "byte_size": len(content),
                    "provenance_reference": provenance_reference}
        if final.exists():
            existing = self.verify_evidence(capture_id, observation_id)
            if existing != manifest:
                raise ValueError("evidence identity already has different content")
            return existing
        encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self._publish(stage / "intent.json", encoded)
        self._publish(stage / "content.bin", content)
        published = self.recover_evidence(capture_id, observation_id)
        if published != manifest:
            raise ValueError("evidence identity already has different content")
        return published

    def recover_evidence(self, capture_id, observation_id):
        stage, final = self._locations(capture_id, observation_id)
        if final.exists():
            verified = self.verify_evidence(capture_id, observation_id)
            self._clean_stage(stage)
            return verified
        manifest = json.loads((stage / "intent.json").read_bytes())
        if manifest.get("capture_id") != capture_id or manifest.get("observation_id") != observation_id:
            raise IOError("staged evidence identity mismatch")
        if (stage / "content.bin").stat().st_size > self.max_bytes:
            raise IOError("staged evidence exceeds size limit")
        content = (stage / "content.bin").read_bytes()
        if (len(content) != manifest["byte_size"] or len(content) > self.max_bytes
                or hashlib.sha256(content).hexdigest() != manifest["artifact_sha256"]
                or manifest["artifact_reference"] != manifest["artifact_sha256"]):
            raise IOError("staged evidence failed integrity verification")
        provenance = self.get_manifest(manifest["provenance_reference"])
        if (provenance.get("capture_id") != capture_id
                or provenance.get("artifact_sha256") != manifest["artifact_sha256"]
                or provenance.get("observation_type") != manifest["observation_type"]):
            raise IOError("staged evidence provenance mismatch")
        self.put(content)
        encoded = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode("utf-8")
        self._publish(final, encoded)
        verified = self.verify_evidence(capture_id, observation_id)
        self._clean_stage(stage)
        return verified

    @staticmethod
    def _clean_stage(stage):
        # Only remove our known staging files after verifying the published evidence.
        for name in ("content.bin", "intent.json"):
            (stage / name).unlink(missing_ok=True)
        try:
            stage.rmdir()
        except (FileNotFoundError, OSError):
            pass

    def verify_evidence(self, capture_id, observation_id):
        _, final = self._locations(capture_id, observation_id)
        manifest = json.loads(final.read_bytes())
        if manifest.get("capture_id") != capture_id or manifest.get("observation_id") != observation_id:
            raise IOError("stored evidence identity mismatch")
        content = self.get(manifest["artifact_reference"])
        if len(content) != manifest["byte_size"] or hashlib.sha256(content).hexdigest() != manifest["artifact_sha256"]:
            raise IOError("stored evidence failed integrity verification")
        provenance = self.get_manifest(manifest["provenance_reference"])
        if (provenance.get("capture_id") != capture_id
                or provenance.get("artifact_sha256") != manifest["artifact_sha256"]
                or provenance.get("observation_type") != manifest["observation_type"]):
            raise IOError("stored evidence provenance mismatch")
        return manifest
