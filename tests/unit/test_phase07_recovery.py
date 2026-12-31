from datetime import datetime, timezone, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import unittest
import sys

# The test runner exposes src and tests, while the CLI lives at repository root.
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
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
        self.path = root / "tmo.sqlite3"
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
    def write_plan(self):
        import json
        root = self.path.parent
        captures = []
        for r in self.requests:
            p = self.store.get_projection_for_request(str(r.request_id))
            captures.append({"capture_id": str(r.request_id), "projection_id": str(p.projection_id),
                "projection_digest": p.logical_digest, "target_utc": r.target_utc.isoformat()})
        (root / "report.json").write_text(json.dumps({"anchor_utc": self.requests[0].accepted_at_utc.isoformat(),
            "captures": captures}), encoding="utf-8")
        return root

    def test_resume_records_uncertain_and_missed_without_browser(self):
        import asyncio
        from scripts.resume_phase07_dual import resume
        from unittest.mock import Mock
        a,b = self.requests
        self.clock.now = a.target_utc
        CaptureFence(self.store, self.clock).claim(str(a.request_id), "browser", a.window)
        self.clock.now = b.window.end_utc + timedelta(seconds=1)
        provider = Mock()
        factory = Mock(return_value=provider)
        root = self.write_plan()
        results = asyncio.run(resume(root, clock=self.clock, provider_factory=factory))
        self.assertEqual([r["disposition"] for r in results], ["EXECUTION_UNCERTAIN", "MISSED"])
        provider.observe.assert_not_called()
        asyncio.run(resume(root, clock=self.clock, provider_factory=factory))
        events = [e for e in self.reopen().list_events() if e.envelope.event_type == "DualCaptureRecoveryUnresolved"]
        self.assertEqual(len(events), 2)

    def test_resume_reconciliation_failure_is_unresolved(self):
        import asyncio
        from scripts.resume_phase07_dual import resume
        from unittest.mock import Mock, patch
        a,b = self.requests
        self.clock.now = a.target_utc
        fence = CaptureFence(self.store, self.clock)
        token = fence.claim(str(a.request_id), "browser", a.window)
        fence.finish(token, "COMPLETED")
        self.clock.now = b.window.end_utc + timedelta(seconds=1)
        with patch("scripts.resume_phase07_dual.ReconciliationService") as service:
            service.return_value.reconcile.return_value = Mock(outcome="INTEGRITY_FAILURE")
            results = asyncio.run(resume(self.write_plan(), clock=self.clock, provider_factory=Mock()))
        self.assertEqual(results[0]["disposition"], "RECONCILIATION_UNRESOLVED")
        self.assertEqual(results[1]["disposition"], "MISSED")
