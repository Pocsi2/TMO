"""Physical observations and immutable reconciliation for v5."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
import time
from uuid import uuid4

from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType
from tmo.domain.source_policy import source_origin
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.v5_snapshots import inspect_png, publish_once, read_bounded, safe_path


class ObservationService:
    def __init__(self, pipeline, capture_factory=None):
        self.pipeline = pipeline
        self.capture_factory = capture_factory or self.browser

    def request(self, cid):
        return next(e for e in self.pipeline.events(cid) if e.event_type == "V5CaptureRequested")

    def folder(self, cid):
        return self.pipeline.folder(cid, datetime.fromisoformat(self.request(cid).payload["requested_at_utc"]))

    def event(self, cid, kind, payload, cause, key):
        return EventEnvelope(uuid4(), kind, cid, 1, self.pipeline.clock.now_utc(), payload, cid,
                             cause.event_id, key)

    def append(self, cid, kind, payload, cause, key):
        event = self.event(cid, kind, payload, cause, key)
        self.pipeline.store.append(event)
        self.pipeline.materialize(cid)
        return event

    def history(self, cid):
        return self.pipeline.events(cid)

    def latest(self, cid, *kinds):
        return next((e for e in reversed(self.history(cid)) if e.event_type in kinds), None)

    def browser(self, cid, request):
        from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture
        from tmo.infrastructure.media_store import MediaStore
        origin = source_origin(request["url"])
        def authorize(url, kind):
            if kind == ObservationType.BROWSER_SCREENSHOT and source_origin(url) == origin:
                return AuthorizationCheck(AuthorizationState.VERIFIED, "v5-request-opt-in:"+cid)
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        return ScopedPlaywrightCapture(MediaStore(self.pipeline.root/"media"), authorize,
                                       clock=self.pipeline.clock)

    def dispatch(self, cid):
        request_event = self.request(cid)
        p = request_event.payload
        claim = self.latest(cid, "V5CaptureClaimed")
        terminal = self.latest(cid, "V5ObservationCompleted", "V5ObservationFailed",
                               "V5ObservationUncertain", "V5ObservationBlocked", "V5CaptureMissed")
        if terminal:
            return
        if claim:
            # A process may have launched Chromium. Never issue another claim.
            try:
                if self.recover_observation(cid, claim):
                    return
            except (ValueError, KeyError, TypeError) as error:
                self.append(cid, "V5ObservationUncertain", {"reason": "Conflicting evidence: "+str(error)},
                            claim, "v5:observation:uncertain")
                return
            self.append(cid, "V5ObservationUncertain", {"reason": "Claim interrupted without verified media"},
                        claim, "v5:observation:uncertain")
            return
        due = self.latest(cid, "V5CaptureDue")
        if not due:
            return
        now = self.pipeline.clock.now_utc()
        target = datetime.fromisoformat(p["target_utc"])
        window = CaptureWindow(datetime.fromisoformat(p["window_start_utc"]),
                               datetime.fromisoformat(p["window_end_utc"]))
        if now < target:
            return
        if not window.contains(now):
            self.append(cid, "V5ObservationFailed", {"reason": "Capture window closed"}, due, "v5:observation:failed")
            return
        if not p.get("observation_authorized", False):
            self.append(cid, "V5ObservationBlocked", {"reason": "Public-origin observation not authorized"},
                        due, "v5:observation:blocked")
            return
        # Unique key is the durable one-shot fence. A conflicting claim cannot launch a browser.
        claim = self.event(cid, "V5CaptureClaimed", {"target_utc": p["target_utc"], "provider": "playwright"},
                           due, "v5:observation:claim")
        self.pipeline.store.append(claim)
        async def started(instant):
            event = self.event(cid, "V5CaptureStarted", {"started_at_utc": instant.isoformat()}, claim,
                               "v5:observation:started")
            self.pipeline.store.append(event)
        try:
            browser = self.capture_factory(cid, p)
            result = asyncio.run(browser.capture(cid, str(uuid4()), p["url"], window, started))
            content = read_bounded(result.media_path)
            dims = inspect_png(content)
            digest = hashlib.sha256(content).hexdigest()
            if digest != result.sha256 or dims != (result.image_width, result.image_height):
                raise ValueError("Browser artifact integrity mismatch")
            manifest = {**result.to_payload(), "capture_id": cid, "filename": "Observed.png",
                        "target_utc": p["target_utc"], "claim_id": str(claim.event_id),
                        "sha256": digest, "provider": "playwright"}
            folder = self.folder(cid)
            publish_once(safe_path(self.pipeline.root, (folder/"Observed.png").relative_to(self.pipeline.root)), content)
            publish_once(safe_path(self.pipeline.root, (folder/"observation.json").relative_to(self.pipeline.root)),
                         json.dumps(manifest, sort_keys=True).encode())
            self.verify_observation(cid, claim, manifest)
            self.commit_observation(cid, claim, manifest)
        except Exception as error:
            # Once started, failures may leave physical evidence. Recover only a verified pair.
            try:
                if self.recover_observation(cid, claim):
                    return
            except (ValueError, KeyError, OSError):
                pass
            started_event = self.latest(cid, "V5CaptureStarted")
            from tmo.infrastructure.access_resilience import AccessFailure
            uncertain = started_event is not None and not isinstance(error, AccessFailure)
            kind = "V5ObservationUncertain" if uncertain else "V5ObservationFailed"
            self.append(cid, kind, {"reason": type(error).__name__},
                        started_event or claim, "v5:observation:uncertain" if uncertain else "v5:observation:failed")

    def verify_observation(self, cid, claim, manifest):
        p = self.request(cid).payload
        if (manifest.get("capture_id") != cid or manifest.get("claim_id") != str(claim.event_id)
                or manifest.get("target_utc") != p["target_utc"] or manifest.get("original_url") != p["url"]
                or manifest.get("filename") != "Observed.png" or manifest.get("provider") != "playwright"):
            raise ValueError("Observation binding mismatch")
        stamp = datetime.fromisoformat(manifest["captured_at_utc"])
        window = CaptureWindow(datetime.fromisoformat(p["window_start_utc"]), datetime.fromisoformat(p["window_end_utc"]))
        if not window.contains(stamp):
            raise ValueError("Observation outside frozen window")
        path = safe_path(self.pipeline.root, (self.folder(cid)/"Observed.png").relative_to(self.pipeline.root))
        content = read_bounded(path)
        if (hashlib.sha256(content).hexdigest() != manifest["sha256"] or len(content) != manifest["byte_size"]
                or inspect_png(content) != (manifest["image_width"], manifest["image_height"])):
            raise ValueError("Observation integrity mismatch")

    def commit_observation(self, cid, claim, manifest):
        cause = self.latest(cid, "V5CaptureStarted") or claim
        verified = self.event(cid, "V5ObservedArtifactVerified", manifest, cause, "v5:observation:verified")
        completed = self.event(cid, "V5ObservationCompleted", {"observation_id": manifest["observation_id"]},
                               verified, "v5:observation:completed")
        self.pipeline.store.append_many((EventWrite(verified), EventWrite(completed)))
        self.pipeline.materialize(cid)

    def recover_observation(self, cid, claim):
        folder = self.folder(cid)
        meta = safe_path(self.pipeline.root, (folder/"observation.json").relative_to(self.pipeline.root))
        image = safe_path(self.pipeline.root, (folder/"Observed.png").relative_to(self.pipeline.root))
        if not meta.exists() or not image.exists():
            return False
        manifest = json.loads(meta.read_text(encoding="utf-8"))
        self.verify_observation(cid, claim, manifest)
        self.commit_observation(cid, claim, manifest)
        return True

    def reconcile(self, cid):
        observed = self.latest(cid, "V5ObservedArtifactVerified")
        reconstruction = self.latest(cid, "V5ArtifactVerified")
        if not observed:
            return
        state = self.pipeline.state(cid)
        if state in {"REQUESTED", "RESOLVING", "RENDERING", "VERIFYING", "RETRY_WAIT"}:
            return
        if not reconstruction:
            if not self.latest(cid, "V5ObservedOnly"):
                self.append(cid, "V5ObservedOnly", {"reason": "No verified reconstructed counterpart"},
                            observed, "v5:reconciliation:observed-only")
            return
        generation = reconstruction.payload["generation"]
        key = f"v5:reconciliation:{generation}"
        if self.latest(cid, "V5Reconciled"):
            return
        folder = self.folder(cid)
        def read_artifact(name, expected):
            content = read_bounded(safe_path(self.pipeline.root, (folder/name).relative_to(self.pipeline.root)))
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError("Reconciliation artifact hash mismatch")
            inspect_png(content)
            return content
        try:
            original = read_artifact("Reconstructed.png", reconstruction.payload["sha256"])
            factual = read_artifact("Observed.png", observed.payload["sha256"])
            from PySide6.QtGui import QImage
            first = QImage.fromData(original, "PNG").convertToFormat(QImage.Format_RGBA8888)
            second = QImage.fromData(factual, "PNG").convertToFormat(QImage.Format_RGBA8888)
            comparison = ("DIFFERENT_DIMENSIONS" if first.size() != second.size()
                          else "PIXEL_EQUAL" if first == second else "PIXEL_DIFFERENT")
            manifest = {"capture_id": cid, "version": 2, "filename": "reconciled/v0002.png",
                        "target_utc": self.request(cid).payload["target_utc"], "generation": generation,
                        "reconstruction_sha256": reconstruction.payload["sha256"],
                        "observation_sha256": observed.payload["sha256"],
                        "observation_id": observed.payload["observation_id"], "comparison": comparison,
                        "sha256": hashlib.sha256(factual).hexdigest(),
                        "reconciled_at_utc": self.pipeline.clock.now_utc().isoformat()}
            dest = safe_path(self.pipeline.root, (folder/"reconciled"/"v0002.png").relative_to(self.pipeline.root))
            meta = safe_path(self.pipeline.root, (folder/"reconciled"/"v0002.json").relative_to(self.pipeline.root))
            if meta.exists() and dest.exists():
                saved = json.loads(meta.read_text(encoding="utf-8"))
                for field in ("capture_id", "version", "filename", "target_utc", "generation", "reconstruction_sha256",
                              "observation_sha256", "observation_id", "comparison", "sha256"):
                    if saved.get(field) != manifest[field]:
                        raise ValueError("Reconciliation manifest conflict")
                if read_bounded(dest) != factual:
                    raise ValueError("Reconciliation image conflict")
                manifest = saved
            else:
                if dest.exists():
                    if read_bounded(dest) != factual:
                        raise ValueError("Reconciliation image conflict")
                else:
                    publish_once(dest, factual)
                if meta.exists():
                    raise ValueError("Unbound reconciliation manifest")
                publish_once(meta, json.dumps(manifest, sort_keys=True).encode())
            verified = self.event(cid, "V5ReconciledArtifactVerified", manifest, observed, key+":artifact")
            event = self.event(cid, "V5Reconciled", {"version": 2, "comparison": comparison,
                               "generation": generation}, verified, key+":completed")
            self.pipeline.store.append_many((EventWrite(verified, (reconstruction.event_id,)), EventWrite(event)))
            self.pipeline.materialize(cid)
        except (ValueError, KeyError, OSError) as error:
            self.append(cid, "V5ReconciliationFailed", {"reason": str(error)}, observed, key+":failed")


class ObservationWorker:
    """One browser/reconciliation task at a time; physical claims are never retried."""
    def __init__(self, pipeline, service=None):
        self.pipeline = pipeline
        self.service = service or ObservationService(pipeline)
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-observation")
        self.future = None
        self.current = None
        self.errors = []
        self.backoff = {}
        self.closed = False

    def retry_storage(self):
        self.backoff.clear()
        self.errors.clear()

    def poll(self):
        if self.closed:
            return
        if self.future:
            if not self.future.done():
                return
            try:
                self.future.result()
                self.backoff.pop(self.current, None)
            except Exception as error:
                self.errors = (self.errors + [type(error).__name__])[-10:]
                count = self.backoff.get(self.current, (0, 0))[0]+1
                delay = (1, 4)[count-1] if count < 3 else float("inf")
                self.backoff[self.current] = (count, time.monotonic()+delay)
                if count >= 3:
                    self.errors = (self.errors + ["Observation recovery paused; use Retry storage"])[-10:]
            self.future = None
            self.current = None
        for event in self.pipeline.events():
            if event.event_type != "V5CaptureRequested":
                continue
            cid = event.aggregate_id
            if time.monotonic() < self.backoff.get(cid, (0, 0))[1]:
                continue
            history = self.pipeline.events(cid)
            kinds = {e.event_type for e in history}
            terminal = kinds & {"V5ObservationCompleted", "V5ObservationFailed", "V5ObservationUncertain",
                                "V5ObservationBlocked", "V5CaptureMissed"}
            if not terminal and ("V5CaptureClaimed" in kinds or "V5CaptureDue" in kinds):
                self.current = cid
                self.future = self.pool.submit(self.service.dispatch, cid)
                return
            if ("V5ObservationCompleted" in kinds and "V5Reconciled" not in kinds
                    and "V5ReconciliationFailed" not in kinds):
                state = self.pipeline.state(cid)
                if state in {"RECONSTRUCTED", "BLOCKED", "FAILED"} and (
                        "V5ObservedOnly" not in kinds or state == "RECONSTRUCTED"):
                    self.current = cid
                    self.future = self.pool.submit(self.service.reconcile, cid)
                    return

    def close(self):
        self.closed = True
        self.pool.shutdown(wait=False, cancel_futures=True)
