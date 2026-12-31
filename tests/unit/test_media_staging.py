import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tmo.domain.provider_contracts import ObservationType
from tmo.infrastructure.media_store import MediaIntegrityError, MediaStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore


class MediaStagingTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.store = ProviderArtifactStore(self.root / "artifacts")
        self.content = b"controlled evidence"
        self.kind = ObservationType.HTTP_DOCUMENT
        self.provenance = self.store.put_manifest({"capture_id": "capture", "observation_type": self.kind.value,
            "artifact_sha256": hashlib.sha256(self.content).hexdigest()})

    def test_publish_reopen_verify_and_reject_conflicting_identity(self):
        manifest = self.store.stage_evidence("capture", "observation", self.kind, self.content, self.provenance)
        reopened = ProviderArtifactStore(self.root / "artifacts")
        self.assertEqual(reopened.verify_evidence("capture", "observation"), manifest)
        self.assertEqual(reopened.recover_evidence("capture", "observation"), manifest)
        self.assertEqual(reopened.stage_evidence("capture", "observation", self.kind, self.content, self.provenance), manifest)
        self.assertEqual(set(manifest), {"capture_id", "observation_id", "observation_type", "artifact_reference",
                                        "artifact_sha256", "byte_size", "provenance_reference"})
        other = b"different evidence"
        other_provenance = reopened.put_manifest({"capture_id": "capture", "observation_type": self.kind.value,
            "artifact_sha256": hashlib.sha256(other).hexdigest()})
        with self.assertRaises(ValueError):
            reopened.stage_evidence("capture", "observation", self.kind, other, other_provenance)
        with self.assertRaises(ValueError):
            reopened.stage_evidence("../escape", "observation", self.kind, self.content, self.provenance)

    def test_interrupted_promotion_recovers_only_durable_bytes(self):
        publish = self.store._publish
        def interrupt(path, content):
            if path.suffix == ".json" and "evidence" in path.parts:
                raise OSError("interrupted before publication")
            return publish(path, content)
        with patch.object(self.store, "_publish", side_effect=interrupt):
            with self.assertRaises(OSError):
                self.store.stage_evidence("capture", "observation", self.kind, self.content, self.provenance)
        reopened = ProviderArtifactStore(self.root / "artifacts")
        recovered = reopened.recover_evidence("capture", "observation")
        self.assertEqual(recovered["artifact_sha256"], hashlib.sha256(self.content).hexdigest())
        self.assertEqual(reopened.verify_evidence("capture", "observation"), recovered)

    def test_missing_or_corrupt_staging_cannot_be_recovered(self):
        stage, _ = self.store._locations("capture", "observation")
        stage.mkdir(parents=True)
        (stage / "intent.json").write_text('{"capture_id":"capture","observation_id":"observation"}', encoding="utf-8")
        with self.assertRaises(FileNotFoundError):
            self.store.recover_evidence("capture", "observation")
        (stage / "content.bin").write_bytes(b"broken")
        with self.assertRaises((IOError, KeyError)):
            self.store.recover_evidence("capture", "observation")

    def test_tampering_and_mismatched_provenance_are_rejected(self):
        with self.assertRaises(ValueError):
            self.store.stage_evidence("other", "observation", self.kind, self.content, self.provenance)
        manifest = self.store.stage_evidence("capture", "observation", self.kind, self.content, self.provenance)
        self.store._path(manifest["artifact_reference"]).write_bytes(b"tampered")
        with self.assertRaises(IOError):
            ProviderArtifactStore(self.root / "artifacts").verify_evidence("capture", "observation")

    def test_legacy_media_is_immutable_and_verified_after_reopen(self):
        store = MediaStore(self.root / "media")
        path, size, digest = store.store("capture", "attempt", self.content)
        with self.assertRaises(FileExistsError):
            store.store("capture", "attempt", b"replacement")
        reopened = MediaStore(self.root / "media")
        self.assertEqual(reopened.verify(path, size, digest), path)
        path.write_bytes(b"tampered")
        with self.assertRaises(MediaIntegrityError):
            reopened.verify(path, size, digest)
        with self.assertRaises(ValueError):
            reopened.verify(self.root / "outside", size, digest)
