"""Desktop dispatch with durable outcomes and a single fenced browser worker."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
import time
from pathlib import Path
from uuid import uuid4
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType, ProviderRequest
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.capture_fence import CaptureFence
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.browser import BrowserObservationProvider
from tmo.application.reconciliation import ReconciliationService
from tmo.domain.source_policy import source_origin

class DesktopDispatcher:
    def __init__(self, store, root):
        self.store = store
        self.clock = SystemPhysicalClock()
        self.root = Path(root)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-capture")
        self.jobs = {}
        self.closed = False
        self.next_poll = 0

    def outcome(self, cid, projection, disposition):
        key = "desktop-outcome:" + disposition
        if any(e.envelope.aggregate_id == cid and e.envelope.idempotency_key == key
               for e in self.store.list_events()):
            return
        self.store.append(EventEnvelope(uuid4(), "DesktopDispatchOutcome", cid, 1, self.clock.now_utc(),
            {"disposition": disposition, "target_utc": projection.target_utc.isoformat(),
             "window_end_utc": projection.window_end_utc.isoformat()}, cid, idempotency_key=key))

    def poll(self):
        if self.closed: return
        for cid, (job, projection) in list(self.jobs.items()):
            if job.done():
                try:
                    result = job.result()
                    if result.outcome not in {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"}:
                        self.outcome(cid, projection, "RECONCILIATION_UNRESOLVED")
                except Exception: self.outcome(cid, projection, "DISPATCH_FAILED")
                del self.jobs[cid]
        if self.jobs or time.monotonic() < self.next_poll: return
        self.next_poll = time.monotonic() + 5
        now = self.clock.now_utc()
        events = self.store.list_events()
        terminal = {e.envelope.aggregate_id for e in events if e.envelope.event_type == "DesktopDispatchOutcome"}
        for stored in events:
            event = stored.envelope
            if event.event_type != "ProjectionGenerated" or event.aggregate_id in terminal: continue
            p = self.store.get_projection_for_request(event.aggregate_id)
            if not p or "desktop:physical-capture-opt-in" not in p.evidence_references: continue
            cid = event.aggregate_id
            if "tmc:required" in p.evidence_references:
                # A crash may occur after projection commit and before composition save.
                # Never dispatch until the durable composition has been recovered.
                import sqlite3
                from tmo.application.composition_service import CompositionService
                from tmo.infrastructure.sqlite_composition_store import SQLiteCompositionStore
                try:
                    CompositionService(SQLiteCompositionStore(self.store, self.clock)).recover_projection(p)
                except (ValueError, OSError, sqlite3.Error):
                    continue
            state = CaptureFence(self.store, self.clock).inspect(cid)["state"]
            if state != "UNCLAIMED": continue
            window = CaptureWindow(p.window_start_utc, p.window_end_utc)
            if now > window.end_utc:
                self.outcome(cid, p, "WINDOW_MISSED")
            elif window.contains(now):
                self.jobs[cid] = (self.pool.submit(self.capture, cid, p), p)
                break

    def capture(self, cid, projection, *, recovery_event_id=None):
        origin = source_origin(projection.original_url)
        def authorize(url, kind):
            if kind == ObservationType.BROWSER_SCREENSHOT and source_origin(url) == origin:
                return AuthorizationCheck(AuthorizationState.VERIFIED, "desktop-opt-in:"+cid)
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        artifacts = ProviderArtifactStore(self.root/"artifacts")
        provider = BrowserObservationProvider(self.store, MediaStore(self.root/"media"), authorize, artifacts, clock=self.clock)
        asyncio.run(provider.observe(ProviderRequest(cid, projection.original_url, projection.target_utc,
                                                   ObservationType.BROWSER_SCREENSHOT),
                                     recovery_event_id=recovery_event_id))
        return ReconciliationService(self.store, clock=self.clock, artifact_store=artifacts).reconcile(
            cid, required_type=ObservationType.BROWSER_SCREENSHOT)

    def authorize_recovery(self, cid, reference):
        """Record an operator decision for a failed, still-open browser capture."""
        from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow
        from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture
        if self.closed or cid in self.jobs:
            raise ValueError("Dispatcher unavailable")
        p = self.store.get_projection_for_request(cid)
        if not p or "desktop:physical-capture-opt-in" not in p.evidence_references:
            raise ValueError("No opted-in desktop request")
        window = CaptureWindow(p.window_start_utc, p.window_end_utc)
        if not window.contains(self.clock.now_utc()) or CaptureFence(self.store, self.clock).inspect(cid)["state"] != "FAILED":
            raise ValueError("Recovery requires a classified failure within the original window")
        origin = source_origin(p.original_url)
        def authorize(url, kind):
            if kind == ObservationType.BROWSER_SCREENSHOT and source_origin(url) == origin:
                return AuthorizationCheck(AuthorizationState.VERIFIED, "desktop-opt-in:"+cid)
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        workflow = FactualCaptureWorkflow(CaptureWorker(ScopedPlaywrightCapture(
            MediaStore(self.root/"media"), authorize, clock=self.clock)), self.store, self.clock)
        authorization_id = workflow.authorize_access_recovery(cid, reference)
        def execute():
            return self.capture(cid, p, recovery_event_id=authorization_id)
        self.jobs[cid] = (self.pool.submit(execute), p)

    def close(self):
        self.closed = True
        for cid, (job, projection) in list(self.jobs.items()):
            if job.cancel(): self.outcome(cid, projection, "SHUTDOWN_UNSTARTED")
            elif job.done():
                try:
                    result = job.result()
                    if result.outcome not in {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"}:
                        self.outcome(cid, projection, "RECONCILIATION_UNRESOLVED")
                except Exception: self.outcome(cid, projection, "DISPATCH_FAILED")
        self.pool.shutdown(wait=False, cancel_futures=True)
