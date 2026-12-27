"""Desktop dispatch for explicitly opted-in requests, using the shared capture fence."""
from concurrent.futures import ThreadPoolExecutor
import asyncio
from pathlib import Path
from tmo.domain.clocks import SystemPhysicalClock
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
        self.errors = {}
    def poll(self):
        for cid, job in list(self.jobs.items()):
            if job.done():
                try: job.result()
                except Exception as error: self.errors[cid] = type(error).__name__
                del self.jobs[cid]
        if self.jobs: return
        now = self.clock.now_utc()
        for stored in self.store.list_events():
            event = stored.envelope
            if event.event_type != "ProjectionGenerated": continue
            p = self.store.get_projection_for_request(event.aggregate_id)
            if not p or "desktop:physical-capture-opt-in" not in p.evidence_references: continue
            window = CaptureWindow(p.window_start_utc, p.window_end_utc)
            cid = event.aggregate_id
            if not window.contains(now) or CaptureFence(self.store, self.clock).inspect(cid)["state"] != "UNCLAIMED":
                continue
            if cid in self.errors: continue
            self.jobs[cid] = self.pool.submit(self.capture, cid, p)
            break
    def capture(self, cid, projection):
        origin = source_origin(projection.original_url)
        def authorize(url, kind):
            if kind == ObservationType.BROWSER_SCREENSHOT and source_origin(url) == origin:
                return AuthorizationCheck(AuthorizationState.VERIFIED, "desktop-opt-in:"+cid)
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        artifacts = ProviderArtifactStore(self.root/"artifacts")
        provider = BrowserObservationProvider(self.store, MediaStore(self.root/"media"), authorize, artifacts, clock=self.clock)
        asyncio.run(provider.observe(ProviderRequest(cid, projection.original_url, projection.target_utc,
                                                   ObservationType.BROWSER_SCREENSHOT)))
        return ReconciliationService(self.store, clock=self.clock, artifact_store=artifacts).reconcile(
            cid, required_type=ObservationType.BROWSER_SCREENSHOT)
    def close(self):
        self.pool.shutdown(wait=False, cancel_futures=True)
