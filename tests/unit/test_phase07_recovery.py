from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest
from tmo.integration.phase07_dual import plan_dual
from tmo.integration.phase07_recovery import inspect_dual_recovery
from tmo.application.projection_service import ProjectionService
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.domain.provider_contracts import ObservationType

class Clock:
    def __init__(self):
        self.now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    def now_utc(self):
        return self.now

class DualRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        self.clock = Clock()
        self.path = root / "events.sqlite3"
        self.store = SQLiteEventStore(self.path, clock=self.clock)
        self.artifacts = ProviderArtifactStore(root / "artifacts")
        self.requests = plan_dual(self.clock)
        for r in self.requests:
            ProjectionService(self.store, clock=self.clock).commit_request(r)

    def reopen(self):
        return SQLiteEventStore(self.path, clock=self.clock)

    def test_restart_before_anchor_and_between_captures(self):
        a,b = self.requests
        states = inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)
        self.assertEqual([s["disposition"] for s in states], ["UNCLAIMED", "UNCLAIMED"])
        self.clock.now = a.target_utc
        fence = CaptureFence(self.store, self.clock)
        token = fence.claim(str(a.request_id), "browser", a.window)
        fence.finish(token, "COMPLETED")
        states = inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)
        self.assertEqual([s["disposition"] for s in states], ["COMPLETED", "UNCLAIMED"])
        with self.assertRaises(FenceConflict):
            CaptureFence(self.reopen(), self.clock).claim(str(a.request_id), "browser", a.window)
        self.clock.now = b.target_utc
        second = CaptureFence(self.reopen(), self.clock).claim(str(b.request_id), "browser", b.window)
        self.assertNotEqual(token.claim_id, second.claim_id)

    def test_restart_after_claim_and_staging(self):
        a,_ = self.requests
        self.clock.now = a.target_utc
        fence = CaptureFence(self.store, self.clock)
        token = fence.claim(str(a.request_id), "browser", a.window)
        states = inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)
        self.assertEqual(states[0]["disposition"], "EXECUTION_UNCERTAIN")
        content = b"controlled staging fixture"
        provenance = self.artifacts.put_manifest({"capture_id": str(a.request_id),
            "observation_type": ObservationType.BROWSER_SCREENSHOT.value,
            "artifact_sha256": hashlib.sha256(content).hexdigest()})
        manifest = self.artifacts.stage_evidence(str(a.request_id), "fixture-observation",
            ObservationType.BROWSER_SCREENSHOT, content, provenance)
        fence.stage(token, {"media_manifest": manifest})
        states = inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)
        self.assertEqual(states[0]["verified_manifest"], manifest)
        self.assertEqual(states[0]["disposition"], "EXECUTION_UNCERTAIN")
        with self.assertRaises(FenceConflict):
            CaptureFence(self.reopen(), self.clock).claim(str(a.request_id), "browser", a.window)
        self.artifacts._path(manifest["artifact_reference"]).write_bytes(b"corrupt")
        with self.assertRaises(IOError):
            inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)
    def test_interrupted_persistence_never_reexecutes(self):
        from unittest.mock import patch
        a,_ = self.requests
        self.clock.now = a.target_utc
        fence = CaptureFence(self.store, self.clock)
        token = fence.claim(str(a.request_id), "browser", a.window)
        content = b"fixture"
        provenance = self.artifacts.put_manifest({"capture_id": str(a.request_id),
            "observation_type": ObservationType.BROWSER_SCREENSHOT.value,
            "artifact_sha256": hashlib.sha256(content).hexdigest()})
        publish = self.artifacts._publish
        def interrupted(path, data):
            if path.suffix == ".json" and "evidence" in path.parts:
                raise OSError("interrupted")
            return publish(path, data)
        with patch.object(self.artifacts, "_publish", side_effect=interrupted):
            with self.assertRaises(OSError):
                self.artifacts.stage_evidence(str(a.request_id), "interrupted", ObservationType.BROWSER_SCREENSHOT,
                    content, provenance)
        state = inspect_dual_recovery(self.reopen(), self.clock, self.requests, self.artifacts)[0]
        self.assertEqual(state["disposition"], "EXECUTION_UNCERTAIN")
        with self.assertRaises(FenceConflict):
            CaptureFence(self.reopen(), self.clock).claim(str(a.request_id), "browser", a.window)
