"""Physical observations and immutable reconciliation for v5."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import hashlib
import json
import time
from uuid import UUID, uuid4

from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ObservationType
from tmo.domain.source_policy import source_origin
from tmo.domain.temporal import CaptureWindow
from tmo.infrastructure.capture_fence import CaptureFence, FenceToken
from tmo.infrastructure.access_resilience.admission import HostAdmission
from tmo.infrastructure.v5_snapshots import inspect_png, publish_once, read_bounded, safe_path


class ObservationService:
    def __init__(self, pipeline, capture_factory=None):
        self.pipeline = pipeline
        self.capture_factory = capture_factory or self.browser
        self.fence = CaptureFence(pipeline.store, pipeline.clock)
        self.admission = HostAdmission(pipeline.store, pipeline.clock)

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

    def observation_filename(self, cid):
        return "observation/observed.png" if self.request(cid).payload.get("projection_strategy") else "Observed.png"

    def browser(self, cid, request):
        from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture
        from tmo.infrastructure.media_store import MediaStore
        origin = source_origin(request["url"])
        def authorize(url, kind):
            # Resource queries do not change the authorized origin. Keep credentials
            # forbidden and retain the exact origin check for every request.
            from urllib.parse import urlsplit, urlunsplit
            try:
                parts = urlsplit(url)
                resource_origin = source_origin(urlunsplit((parts.scheme, parts.netloc, "/", "", "")))
            except (ValueError, TypeError):
                return AuthorizationCheck(AuthorizationState.UNKNOWN)
            if kind == ObservationType.BROWSER_SCREENSHOT and resource_origin == origin:
                return AuthorizationCheck(AuthorizationState.VERIFIED, "v5-request-opt-in:"+cid)
            return AuthorizationCheck(AuthorizationState.UNKNOWN)
        return ScopedPlaywrightCapture(MediaStore(self.pipeline.root/"media"), authorize,
                                       clock=self.pipeline.clock)

    def dispatch(self, cid, *, recover=False):
        # A process-local set cannot distinguish a crashed owner from a
        # different live process. Hold an OS-backed lock through physical
        # execution and recovery; SQLite remains the durable claim authority.
        from PySide6.QtCore import QLockFile
        from uuid import UUID
        lock_dir = self.pipeline.root / "observation-locks"
        lock_dir.mkdir(parents=True, exist_ok=True)
        lock = QLockFile(str(lock_dir / (str(UUID(str(cid))) + ".lock")))
        lock.setStaleLockTime(0)
        if not lock.tryLock(0):
            if lock.error() != QLockFile.LockError.LockFailedError:
                raise OSError("Observation ownership lock unavailable")
            return
        try:
            self._dispatch(cid, recover=recover)
        finally:
            lock.unlock()

    def _dispatch(self, cid, *, recover=False):
        request_event = self.request(cid)
        p = request_event.payload
        if not self.pipeline.observation_authorized(cid) or not self.pipeline.registered_job(cid):
            return
        claim = self.latest(cid, "V5CaptureClaimed")
        terminal = self.latest(cid, "V5ObservationCompleted", "V5ObservationFailed",
                               "V5ObservationUncertain", "V5ObservationBlocked", "V5CaptureMissed")
        if terminal:
            return
        if claim:
            if not recover:
                return
            # A process may have launched Chromium. Never issue another claim.
            try:
                if self.recover_observation(cid, claim):
                    return
            except (ValueError, KeyError, TypeError) as error:
                if "fence_claim_id" in claim.payload:
                    token = FenceToken(cid, claim.payload["owner_id"], UUID(claim.payload["fence_claim_id"]), "browser")
                    if self.fence.owns(token):
                        self.fence.finish(token, "UNCERTAIN")
                self.append(cid, "V5ObservationUncertain", {"reason": "Conflicting evidence: "+str(error)},
                            claim, "v5:observation:uncertain")
                return
            if "fence_claim_id" in claim.payload:
                token = FenceToken(cid, claim.payload["owner_id"], UUID(claim.payload["fence_claim_id"]), "browser")
                if self.fence.owns(token):
                    self.fence.finish(token, "UNCERTAIN")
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
        fence_state = self.fence.inspect(cid)["state"]
        if fence_state != "UNCLAIMED":
            if not recover:
                return
            if fence_state == "EXECUTION_UNCERTAIN":
                event = next(e.envelope for e in reversed(self.pipeline.store.list_events())
                             if e.envelope.aggregate_id == cid and e.envelope.event_type == "FactualCaptureFenceClaimed")
                token = FenceToken(cid, event.payload["owner_id"], event.event_id, event.payload["provider_id"])
                if self.fence.owns(token):
                    self.fence.finish(token, "UNCERTAIN")
            self.append(cid, "V5ObservationUncertain", {"reason": "Interrupted capture fence"},
                        due, "v5:observation:uncertain")
            return
        attempt = str(uuid4())
        endpoint = source_origin(p["url"])
        try:
            reservation, delay = self.admission.reserve(cid, attempt, endpoint, window.end_utc)
        except PermissionError:
            self.append(cid, "V5ObservationBlocked", {"reason": "Host access recovery required"},
                        due, "v5:observation:blocked")
            return
        except TimeoutError:
            return
        if reservation is None:
            return
        try:
            with self.pipeline.metadata_lock:
                if not self.pipeline.observation_authorized(cid) or not self.pipeline.registered_job(cid):
                    self.admission.release(cid, attempt, endpoint, reservation)
                    return
                token = self.fence.claim(cid, "browser", window, cause=due.event_id, v5_attempt_id=attempt)
        except Exception:
            self.admission.release(cid, attempt, endpoint, reservation)
            raise
        try:
            claim = self.pipeline.store.get(token.v5_claim_id).envelope
            self.pipeline.materialize(cid)
        except Exception:
            self.admission.release(cid, attempt, endpoint, reservation)
            raise
        async def started(instant):
            event = self.event(cid, "V5CaptureStarted", {"started_at_utc": instant.isoformat()}, claim,
                               "v5:observation:started")
            self.pipeline.store.append(event)
            self.pipeline.materialize(cid)
        try:
            browser = self.capture_factory(cid, p)
            adapter = None
            from tmo.infrastructure.observation_providers.browser import ScopedPlaywrightCapture
            if p.get("projection_strategy") and isinstance(browser, ScopedPlaywrightCapture):
                from tmo.infrastructure.browser_layer_adapter import BrowserLayerAdapter
                adapter = BrowserLayerAdapter(self.pipeline.root, cid, p["target_utc"], {
                    "observation_attempt_id": attempt, "purpose": "FACTUAL_OBSERVATION"})
                browser.composition_adapter = adapter
            from tmo.application.browser_execution import browser_execution_lock
            remaining = max(0.0, (window.end_utc-self.pipeline.clock.now_utc()).total_seconds())
            if not browser_execution_lock.acquire(timeout=min(remaining, 30)):
                raise TimeoutError("Browser worker unavailable within capture window")
            try:
                from tmo.infrastructure.browser_guard import browser_guard
                with browser_guard(self.pipeline.root, timeout=min(remaining, 30)):
                    if not self.pipeline.observation_authorized(cid):
                        raise PermissionError("Observation authorization revoked")
                    with self.fence.activate(token):
                        result = asyncio.run(browser.capture(cid, attempt, p["url"], window, started))
            finally:
                browser_execution_lock.release()
            content = read_bounded(result.media_path)
            dims = inspect_png(content)
            digest = hashlib.sha256(content).hexdigest()
            if digest != result.sha256 or dims != (result.image_width, result.image_height):
                raise ValueError("Browser artifact integrity mismatch")
            manifest = {**result.to_payload(), "capture_id": cid, "filename": self.observation_filename(cid),
                        "artifact_id": str(result.observation_id),
                        "target_utc": p["target_utc"], "claim_id": str(claim.event_id),
                        "sha256": digest, "provider": "playwright"}
            if adapter and adapter.layout_sha256:
                started_event = self.latest(cid, "V5CaptureStarted")
                inventory = self.event(cid, "V5ObservationInventoryCaptured", {
                    "attempt_id": attempt, "source_sha256": digest, "layout_sha256": adapter.layout_sha256},
                    started_event, "v5:observation:inventory")
                self.pipeline.store.append(inventory)
                manifest["inventory_layout_sha256"] = adapter.layout_sha256
            folder = self.folder(cid)
            publish_once(safe_path(self.pipeline.root, (folder/self.observation_filename(cid)).relative_to(self.pipeline.root)), content)
            publish_once(safe_path(self.pipeline.root, (folder/"observation.json").relative_to(self.pipeline.root)),
                         json.dumps(manifest, sort_keys=True).encode())
            self.verify_observation(cid, claim, manifest)
            self.commit_observation(cid, claim, manifest)
        except Exception as error:
            if self.latest(cid, "V5ObservationCompleted"):
                raise  # A metadata publication failure cannot undo a committed observation.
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
            if self.fence.owns(token):
                self.fence.finish(token, "UNCERTAIN" if uncertain else "FAILED")
            if isinstance(error, AccessFailure) and error.status in {401, 403}:
                self.append(cid, "AccessRecoveryRequired", {"endpoint": endpoint, "status": error.status,
                            "scope": error.scope}, claim, "v5:access:recovery-required")
            self.append(cid, kind, {"reason": type(error).__name__},
                        started_event or claim, "v5:observation:uncertain" if uncertain else "v5:observation:failed")
        finally:
            self.admission.release(cid, attempt, endpoint, reservation)

    def verify_observation(self, cid, claim, manifest):
        from tmo.domain.observation import ObservationArtifact
        started = next((e for e in reversed(self.history(cid)) if e.event_type == "V5CaptureStarted"
                        and e.causation_id == claim.event_id), None)
        if not started or not claim.payload.get("attempt_id") or manifest.get("attempt_id") != claim.payload["attempt_id"]:
            raise ValueError("Missing causal physical capture start")
        if manifest.get("attempt_started_at_utc") != started.payload.get("started_at_utc"):
            raise ValueError("Physical capture start timestamp mismatch")
        ObservationArtifact(
            UUID(manifest["observation_id"]), manifest["request_id"], manifest["attempt_id"],
            manifest["original_url"], manifest["final_url"],
            datetime.fromisoformat(manifest["attempt_started_at_utc"]),
            datetime.fromisoformat(manifest["captured_at_utc"]),
            datetime.fromisoformat(manifest["capture_finished_at_utc"]),
            manifest["browser_version"], manifest["viewport_width"], manifest["viewport_height"],
            manifest["image_width"], manifest["image_height"], manifest["image_format"],
            manifest["byte_size"], manifest["sha256"], manifest["media_path"])
        if manifest["request_id"] != cid or manifest.get("status") != "OBSERVED":
            raise ValueError("Physical observation identity mismatch")
        p = self.request(cid).payload
        if (manifest.get("capture_id") != cid or manifest.get("claim_id") != str(claim.event_id)
                or manifest.get("target_utc") != p["target_utc"] or manifest.get("original_url") != p["url"]
                or manifest.get("filename") != self.observation_filename(cid) or manifest.get("provider") != "playwright"):
            raise ValueError("Observation binding mismatch")
        stamp = datetime.fromisoformat(manifest["captured_at_utc"])
        window = CaptureWindow(datetime.fromisoformat(p["window_start_utc"]), datetime.fromisoformat(p["window_end_utc"]))
        if not window.contains(stamp):
            raise ValueError("Observation outside frozen window")
        path = safe_path(self.pipeline.root, (self.folder(cid)/self.observation_filename(cid)).relative_to(self.pipeline.root))
        content = read_bounded(path)
        if (hashlib.sha256(content).hexdigest() != manifest["sha256"] or len(content) != manifest["byte_size"]
                or inspect_png(content) != (manifest["image_width"], manifest["image_height"])):
            raise ValueError("Observation integrity mismatch")
        inventory_event = self.latest(cid, "V5ObservationInventoryCaptured")
        if inventory_event or manifest.get("inventory_layout_sha256"):
            from tmo.application.temporal_comparison import load_inventory
            event = inventory_event
            if (not event or event.causation_id != started.event_id
                    or event.payload.get("attempt_id") != manifest["attempt_id"]
                    or event.payload.get("source_sha256") != manifest["sha256"]
                    or event.payload.get("layout_sha256") != manifest["inventory_layout_sha256"]):
                raise ValueError("Observation inventory event binding mismatch")
            load_inventory(self.pipeline.root, cid, manifest["inventory_layout_sha256"], manifest["sha256"])

    def commit_observation(self, cid, claim, manifest):
        if "fence_claim_id" in claim.payload:
            token = FenceToken(cid, claim.payload["owner_id"], UUID(claim.payload["fence_claim_id"]), "browser")
            if self.fence.owns(token):
                self.fence.finish(token, "COMPLETED")
            elif self.fence.inspect(cid)["state"] != "COMPLETED":
                raise ValueError("Observation fence is not completed")
        cause = self.latest(cid, "V5CaptureStarted") or claim
        verified = self.event(cid, "V5ObservedArtifactVerified", manifest, cause, "v5:observation:verified")
        completed = self.event(cid, "V5ObservationCompleted", {"observation_id": manifest["observation_id"]},
                               verified, "v5:observation:completed")
        self.pipeline.store.append_many((EventWrite(verified), EventWrite(completed)))
        self.pipeline.materialize(cid)

    def recover_observation(self, cid, claim):
        folder = self.folder(cid)
        meta = safe_path(self.pipeline.root, (folder/"observation.json").relative_to(self.pipeline.root))
        image = safe_path(self.pipeline.root, (folder/self.observation_filename(cid)).relative_to(self.pipeline.root))
        if not meta.exists() or not image.exists():
            return False
        manifest = json.loads(meta.read_text(encoding="utf-8"))
        self.verify_observation(cid, claim, manifest)
        self.commit_observation(cid, claim, manifest)
        return True

    def reconcile(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            return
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
            verified = self.latest(cid, "V5ReconciledArtifactVerified")
            if verified and verified.payload.get("comparison_schema") == "temporal-reconciliation/1":
                self.verify_reconciliation(cid, verified.payload, reconstruction.payload, observed.payload)
            return
        if not self.latest(cid, "V5ReconciliationStarted"):
            started = self.event(cid, "V5ReconciliationStarted", {"generation": generation}, observed, key+":started")
            self.pipeline.store.append_many((EventWrite(started, (reconstruction.event_id,)),))
            self.pipeline.materialize(cid)
        folder = self.folder(cid)
        def read_artifact(name, expected):
            content = read_bounded(safe_path(self.pipeline.root, (folder/name).relative_to(self.pipeline.root)))
            if hashlib.sha256(content).hexdigest() != expected:
                raise ValueError("Reconciliation artifact hash mismatch")
            inspect_png(content)
            return content
        try:
            original = read_artifact(reconstruction.payload["filename"], reconstruction.payload["sha256"])
            factual = read_artifact(observed.payload["filename"], observed.payload["sha256"])
            from PySide6.QtGui import QImage
            first = QImage.fromData(original, "PNG").convertToFormat(QImage.Format_RGBA8888)
            second = QImage.fromData(factual, "PNG").convertToFormat(QImage.Format_RGBA8888)
            comparison = ("DIFFERENT_DIMENSIONS" if first.size() != second.size()
                          else "PIXEL_EQUAL" if first == second else "PIXEL_DIFFERENT")
            new_projection = bool(self.request(cid).payload.get("projection_strategy"))
            output = "reconciliation/reconciled.png" if new_projection else "reconciled/v0002.png"
            manifest = {"capture_id": cid, "version": 2, "filename": output,
                        "target_utc": self.request(cid).payload["target_utc"], "generation": generation,
                        "reconstruction_sha256": reconstruction.payload["sha256"],
                        "observation_sha256": observed.payload["sha256"],
                        "observation_id": observed.payload["observation_id"], "comparison": comparison,
                        "sha256": hashlib.sha256(factual).hexdigest(),
                        "artifact_id": str(uuid4()), "source_operation_id": str(observed.event_id),
                        "width": second.width(), "height": second.height(), "format": "PNG",
                        "reconciled_at_utc": self.pipeline.clock.now_utc().isoformat()}
            difference = None
            if new_projection:
                from tmo.application.temporal_comparison import (load_inventory, compare_resources, compare_pixels,
                                                                  layout_matches_image)
                from tmo.application.v5_reconstruction import SnapshotReconstruction
                SnapshotReconstruction(self.pipeline).verify_published(cid, reconstruction.payload)
                claim = self.latest(cid, "V5CaptureClaimed")
                if not claim:
                    raise ValueError("Missing observation claim")
                self.verify_observation(cid, claim, observed.payload)
                resolved = self.latest(cid, "V5ReconstructionInputsResolved")
                layout_hash = (resolved.payload.get("composition", {}).get("layout_sha256") if resolved else None)
                projected_layout = load_inventory(self.pipeline.root, cid, layout_hash, reconstruction.payload["source"]["sha256"])
                observed_layout = load_inventory(self.pipeline.root, cid, observed.payload.get("inventory_layout_sha256"), observed.payload["sha256"])
                pixel_projection = reconstruction.payload.get("renderer_version") == "pixel-temporal/1"
                pixels, difference = compare_pixels(original, factual, stable_encoding=pixel_projection)
                faithful = layout_matches_image(self.pipeline.root, observed_layout, factual)
                resources = compare_resources(projected_layout, observed_layout if faithful else None)
                if observed_layout and not faithful:
                    resources["reason"] = "Factual layout does not reproduce observed pixels"
                rendering = {"status": "UNKNOWN"}
                if projected_layout and observed_layout:
                    keys = ("viewport", "device_scale_factor", "browser_version", "size")
                    rendering = {"status": "COMPARED", "differences": {
                        k: {"projected": projected_layout.get(k), "observed": observed_layout.get(k)}
                        for k in keys if projected_layout.get(k) != observed_layout.get(k)}}
                if pixel_projection:
                    from tmo.application.pixel_reconciliation import observed_versions, compare_versions
                    if not resolved:
                        raise ValueError("Missing pixel composition event")
                    composition = resolved.payload["composition"]
                    observed_ids = observed_versions(self.pipeline.root, cid, factual,
                        datetime.fromisoformat(observed.payload["captured_at_utc"]),
                        observed.occurred_at_utc, observed.payload["observation_id"])
                    region_comparison = compare_versions(self.pipeline.root, cid, original, factual,
                        composition["selected_versions"], observed_ids, observed.payload["captured_at_utc"],
                        observed.payload["observation_id"], composition.get("temporal_model"))
                    manifest["pixel_region_comparison"] = region_comparison
                    projected_view = reconstruction.payload["source"].get("viewport")
                    observed_view = [observed.payload.get("viewport_width"), observed.payload.get("viewport_height")]
                    rendering = {"status": "COMPARED", "differences": {}}
                    for key, left, right in (
                        ("viewport", projected_view, observed_view),
                        ("size", region_comparison["projected_dimensions"], region_comparison["observed_dimensions"]),
                        ("browser_version", reconstruction.payload["source"].get("browser_version"),
                         observed.payload.get("browser_version"))):
                        if left is not None and right is not None and left != right:
                            rendering["differences"][key] = {"projected": left, "observed": right}
                manifest.update(comparison_schema="temporal-reconciliation/1", pixel_details=pixels,
                    resource_comparison=resources, rendering_comparison=rendering,
                    output_policy="OBSERVED_IMAGE_VERBATIM", difference_artifact=None)
                if difference is not None:
                    manifest["difference_artifact"] = {"path": "reconciliation/difference.png",
                        "sha256": hashlib.sha256(difference).hexdigest(), "width": first.width(), "height": first.height(),
                        "method": "CHANGED_PIXELS_RED_UNCHANGED_TRANSPARENT"}
            dest = safe_path(self.pipeline.root, (folder/output).relative_to(self.pipeline.root))
            meta = safe_path(self.pipeline.root, (folder/("reconciliation/reconciled.json" if new_projection else "reconciled/v0002.json")).relative_to(self.pipeline.root))
            if meta.exists() and dest.exists():
                saved = json.loads(meta.read_text(encoding="utf-8"))
                for field in ("capture_id", "version", "filename", "target_utc", "generation", "reconstruction_sha256",
                              "observation_sha256", "observation_id", "comparison", "sha256"):
                    if saved.get(field) != manifest[field]:
                        raise ValueError("Reconciliation manifest conflict")
                if new_projection:
                    for field in ("comparison_schema", "pixel_details", "resource_comparison", "rendering_comparison",
                                  "output_policy", "difference_artifact", "pixel_region_comparison"):
                        if saved.get(field) != manifest.get(field):
                            raise ValueError("Reconciliation comparison conflict")
                    if difference is not None and read_bounded(safe_path(self.pipeline.root,
                            (folder/"reconciliation/difference.png").relative_to(self.pipeline.root))) != difference:
                        raise ValueError("Reconciliation difference conflict")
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
                if difference is not None:
                    diff_path = safe_path(self.pipeline.root, (folder/"reconciliation/difference.png").relative_to(self.pipeline.root))
                    if diff_path.exists():
                        if read_bounded(diff_path) != difference:
                            raise ValueError("Reconciliation difference conflict")
                    else:
                        publish_once(diff_path, difference)
                publish_once(meta, json.dumps(manifest, sort_keys=True).encode())
            verified = self.event(cid, "V5ReconciledArtifactVerified", manifest, observed, key+":artifact")
            event = self.event(cid, "V5Reconciled", {"version": 2, "comparison": comparison,
                               "generation": generation}, verified, key+":completed")
            self.pipeline.store.append_many((EventWrite(verified, (reconstruction.event_id,)), EventWrite(event)))
            self.pipeline.materialize(cid)
        except (ValueError, KeyError, OSError) as error:
            self.append(cid, "V5ReconciliationFailed", {"reason": str(error)}, observed, key+":failed")

    def verify_reconciliation(self, cid, manifest, projection, observation):
        folder = self.folder(cid)
        if (manifest.get("capture_id") != cid or manifest.get("filename") != "reconciliation/reconciled.png"
                or manifest.get("format") != "PNG" or manifest.get("reconstruction_sha256") != projection["sha256"]
                or manifest.get("observation_sha256") != observation["sha256"]
                or manifest.get("sha256") != observation["sha256"]
                or manifest.get("target_utc") != observation["target_utc"]
                or manifest.get("observation_id") != observation["observation_id"]):
            raise ValueError("Reconciliation binding mismatch")
        meta = safe_path(self.pipeline.root, (folder/"reconciliation/reconciled.json").relative_to(self.pipeline.root))
        if json.loads(meta.read_text(encoding="utf-8")) != manifest:
            raise ValueError("Reconciliation manifest integrity mismatch")
        def check(name, digest, dimensions=None):
            content = read_bounded(safe_path(self.pipeline.root, (folder/name).relative_to(self.pipeline.root)))
            if hashlib.sha256(content).hexdigest() != digest:
                raise ValueError("Reconciliation artifact integrity mismatch")
            size = inspect_png(content)
            if dimensions and size != dimensions:
                raise ValueError("Reconciliation dimensions mismatch")
        check(projection["filename"], projection["sha256"])
        check(observation["filename"], observation["sha256"])
        check(manifest["filename"], manifest["sha256"], (manifest["width"], manifest["height"]))
        diff = manifest.get("difference_artifact")
        if diff:
            if diff["path"] != "reconciliation/difference.png":
                raise ValueError("Invalid difference artifact path")
            check(diff["path"], diff["sha256"], (diff["width"], diff["height"]))
        if projection.get("renderer_version") == "pixel-temporal/1":
            from tmo.application.pixel_reconciliation import compare_versions
            from tmo.application.temporal_comparison import compare_pixels
            resolved = self.latest(cid, "V5ReconstructionInputsResolved")
            comparison = manifest.get("pixel_region_comparison")
            if not resolved or not comparison or comparison.get("projected_versions") != resolved.payload["composition"]["selected_versions"]:
                raise ValueError("Pixel reconciliation version binding mismatch")
            projected = read_bounded(safe_path(folder, projection["filename"]))
            factual = read_bounded(safe_path(folder, observation["filename"]))
            recomputed = compare_versions(self.pipeline.root, cid, projected, factual,
                comparison["projected_versions"], comparison["observed_versions"],
                observation["captured_at_utc"], observation["observation_id"],
                resolved.payload["composition"].get("temporal_model"))
            pixels, difference = compare_pixels(projected, factual, stable_encoding=True)
            if recomputed != comparison or pixels != manifest.get("pixel_details"):
                raise ValueError("Pixel reconciliation replay mismatch")
            if difference is None and diff:
                raise ValueError("Unexpected pixel difference artifact")
            if difference is not None and (not diff or read_bounded(safe_path(folder, diff["path"])) != difference):
                raise ValueError("Pixel difference replay mismatch")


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
        self.recoverable = set()
        self.repairs = set()
        self.repairing = False
        self.closed = False

    def start_recovery(self):
        # Call only after obtaining the exclusive workspace lock.
        self.recoverable.update(e.aggregate_id for e in self.pipeline.events()
                                if e.event_type == "V5CaptureRequested")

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
                self.recoverable.discard(self.current)
                if self.repairing:
                    self.repairs.discard(self.current)
            except Exception as error:
                if not self.repairing:
                    self.recoverable.add(self.current)
                    try:
                        if self.service.latest(self.current, "V5ObservationCompleted", "V5ObservationFailed",
                                "V5ObservationUncertain", "V5ObservationBlocked", "V5Reconciled"):
                            self.repairs.add(self.current)
                    except (OSError, __import__("sqlite3").Error):
                        pass
                self.errors = (self.errors + [type(error).__name__])[-10:]
                count = self.backoff.get(self.current, (0, 0))[0]+1
                delay = (1, 4)[count-1] if count < 3 else float("inf")
                self.backoff[self.current] = (count, time.monotonic()+delay)
                if count >= 3:
                    self.errors = (self.errors + ["Observation recovery paused; use Retry storage"])[-10:]
            self.future = None
            self.current = None
            self.repairing = False
        for cid in sorted(self.repairs):
            if time.monotonic() >= self.backoff.get(cid, (0, 0))[1]:
                self.current = cid
                self.repairing = True
                self.future = self.pool.submit(self.pipeline.materialize, cid)
                return
        for event in self.pipeline.events():
            if event.event_type != "V5CaptureRequested":
                continue
            cid = event.aggregate_id
            if time.monotonic() < self.backoff.get(cid, (0, 0))[1]:
                continue
            if not self.pipeline.observation_authorized(cid) or not self.pipeline.registered_job(cid):
                continue
            history = self.pipeline.events(cid)
            kinds = {e.event_type for e in history}
            terminal = kinds & {"V5ObservationCompleted", "V5ObservationFailed", "V5ObservationUncertain",
                                "V5ObservationBlocked", "V5CaptureMissed"}
            if not terminal and ("V5CaptureClaimed" in kinds or "V5CaptureDue" in kinds):
                self.current = cid
                self.future = self.pool.submit(self.service.dispatch, cid, recover=cid in self.recoverable)
                return
            if ("V5ObservationCompleted" in kinds and "V5Reconciled" not in kinds
                    and "V5ReconciliationFailed" not in kinds):
                state = self.pipeline.state(cid)
                if state in {"RECONSTRUCTED", "BLOCKED", "FAILED"} and (
                        "V5ObservedOnly" not in kinds or state == "RECONSTRUCTED"):
                    self.current = cid
                    self.future = self.pool.submit(self.service.reconcile, cid)
                    return

    def close(self, *, wait=False):
        self.closed = True
        self.pool.shutdown(wait=wait, cancel_futures=True)
