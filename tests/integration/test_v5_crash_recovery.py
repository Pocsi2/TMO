"""Real process interruption tests confined to temporary workspaces."""
from datetime import datetime, timedelta, timezone
import hashlib
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PySide6.QtGui import QImage, QColor
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.application.v5_worker import ReconstructionWorker
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


CHILD = """
import os, sys
from pathlib import Path
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_reconstruction import SnapshotReconstruction
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
import tmo.application.v5_reconstruction as module
root, cid, boundary = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
pipeline = CapturePipeline(SQLiteEventStore(root/'tmo.sqlite3'), root)
service = SnapshotReconstruction(pipeline)
if boundary == 'published':
    pipeline.complete = lambda *args: os._exit(23)
else:
    publish = module.publish_once
    def stop_after_png(path, content):
        publish(path, content)
        if path.name == 'Reconstructed.png':
            os._exit(23)
    module.publish_once = stop_after_png
pipeline.transition(cid, 'Resolving')
service.perform(cid)
"""


class ProcessRecoveryTests(unittest.TestCase):
    def test_process_exit_at_publication_boundaries(self):
        for boundary in ("image-only", "published"):
            with self.subTest(boundary=boundary), TemporaryDirectory() as tmp:
                root = Path(tmp)
                (root/"trusted_operators.json").write_text('["fixture"]')
                image = QImage(32, 24, QImage.Format_RGB32)
                image.fill(QColor("teal"))
                source = root/"fixture.png"
                image.save(str(source), "PNG")
                pipeline = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
                service = SnapshotReconstruction(pipeline)
                target = datetime.now(timezone.utc)+timedelta(days=1)
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
                service.registry.register(url="https://example.org/", target=target.isoformat(), png=source,
                    expected_sha256=digest, version="v1", operator="fixture",
                    provenance="Process recovery fixture", viewport=(32, 24))
                cid = pipeline.submit("https://example.org/", target)
                child = subprocess.run([sys.executable, "-c", CHILD, str(root), cid, boundary],
                                       env=os.environ.copy(), timeout=30)
                self.assertEqual(child.returncode, 23)
                restored = CapturePipeline(SQLiteEventStore(root/"tmo.sqlite3"), root)
                recovery = SnapshotReconstruction(restored)
                worker = ReconstructionWorker(restored, reconstruction=recovery)
                try:
                    worker.start_recovery()
                    worker.poll()
                    worker.pending[cid].result(timeout=10)
                    worker.poll()
                    if boundary == "published":
                        self.assertEqual(restored.state(cid), "RECONSTRUCTED")
                        self.assertEqual(sum(e.event_type == "V5ArtifactVerified"
                            for e in restored.events(cid)), 1)
                    else:
                        self.assertEqual(restored.state(cid), "RETRY_WAIT")
                        self.assertTrue(list(recovery.folder(cid).glob(".quarantine-*")))
                        self.assertFalse((recovery.folder(cid)/"Reconstructed.png").exists())
                finally:
                    worker.close(wait=True)


if __name__ == "__main__":
    unittest.main()
