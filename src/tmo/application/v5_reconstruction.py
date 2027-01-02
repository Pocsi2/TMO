"""Verified snapshot reconstruction and crash-safe publication."""
from datetime import datetime
import hashlib
import json
import os
import sqlite3
from pathlib import Path
import time
from uuid import uuid4

from tmo.infrastructure.v5_snapshots import (BlockedReason, SnapshotRegistry, inspect_png,
    publish_once, read_bounded, safe_path, RENDERER)


class SnapshotReconstruction:
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.registry = SnapshotRegistry(pipeline.store, pipeline.root, pipeline.clock)

    def request(self, cid):
        event = next(e for e in self.pipeline.events(cid) if e.event_type == "V5CaptureRequested")
        return event.payload

    def folder(self, cid):
        return self.pipeline.folder(cid, datetime.fromisoformat(self.request(cid)["requested_at_utc"]))

    def attempt(self, cid):
        return sum(e.event_type == "V5ReconstructionResolving" for e in self.pipeline.job_events(cid))

    @staticmethod
    def deadline(start):
        if time.monotonic()-start > 60:
            raise TimeoutError("Reconstruction deadline exceeded")

    def perform(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            raise ValueError("Reconstruction was not requested")
        start = time.monotonic()
        request = self.request(cid)
        if request.get("projection_strategy") == "CARRY_FORWARD_LAST_OBSERVATION":
            return self.carry_forward(cid, request, start)
        inputs = self.registry.resolve(request["url"], request["target_utc"])
        self.deadline(start)
        if not isinstance(inputs, BlockedReason) and request.get("capture_mode", "VIEWPORT") != "VIEWPORT":
            return BlockedReason("Registered snapshot does not verify the requested document region",
                                 "SNAPSHOT_MODE_UNVERIFIED")
        if isinstance(inputs, BlockedReason):
            return inputs
        self.pipeline.transition(cid, "Rendering")
        # The supported renderer preserves the complete registered PNG bytes.
        content = inputs.content
        self.deadline(start)
        self.pipeline.transition(cid, "Verifying")
        dimensions = inspect_png(content)
        digest = hashlib.sha256(content).hexdigest()
        if digest != inputs.manifest["sha256"] or dimensions != (inputs.manifest["width"], inputs.manifest["height"]):
            raise ValueError("Rendered snapshot integrity mismatch")
        self.deadline(start)
        folder = self.folder(cid)
        manifest = dict(capture_id=cid, filename="Reconstructed.png", path="Reconstructed.png",
                        generation=self.pipeline.generation(cid), attempt=self.attempt(cid),
                        target_utc=request["target_utc"], url=request["url"], sha256=digest,
                        byte_size=len(content), width=dimensions[0], height=dimensions[1],
                        renderer_version=RENDERER, source=inputs.manifest,
                        reconstructed_at_utc=self.pipeline.clock.now_utc().isoformat())
        if request.get("projection_strategy"):
            manifest.update(filename="projection/projection.png", path="projection/projection.png",
                artifact_id=str(uuid4()), source_operation_id=inputs.snapshot_id,
                source={**inputs.manifest, "strategy": "TARGET_SPECIFIC_SNAPSHOT"})
        publish_once(safe_path(self.pipeline.root, (folder/manifest["filename"]).relative_to(self.pipeline.root)), content)
        self.deadline(start)
        publish_once(safe_path(self.pipeline.root, (folder/"reconstruction.json").relative_to(self.pipeline.root)),
                     json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        self.deadline(start)
        self.verify_published(cid, manifest)
        self.deadline(start)
        self.pipeline.complete(cid, manifest)
        return None

    def source_event(self, cid, kind, payload, cause=None):
        from tmo.domain.events import EventEnvelope
        previous = self.pipeline.job_events(cid)[-1]
        event = EventEnvelope(uuid4(), "V5Reconstruction"+kind, cid, 1,
            self.pipeline.clock.now_utc(), payload, cid, (cause or previous).event_id,
            f"v5:projection:{self.pipeline.generation(cid)}:{self.attempt(cid)}:{kind}")
        self.pipeline.store.append(event)
        return event

    def carry_forward(self, cid, request, start):
        import asyncio
        from datetime import timedelta
        from tmo.application.browser_execution import browser_execution_lock
        from tmo.application.v5_observation import ObservationService
        from tmo.domain.temporal import CaptureWindow
        from tmo.domain.source_policy import source_origin
        if not request.get("source_observation_authorized") or not self.pipeline.observation_authorized(cid):
            return BlockedReason("Current-page capture is not authorized", "SOURCE_NOT_AUTHORIZED")
        operation = str(uuid4())
        clock = self.pipeline.clock
        target = datetime.fromisoformat(request["target_utc"])
        if clock.now_utc() >= target:
            return BlockedReason("Target has arrived; a pre-target source observation is unavailable",
                                 "PROJECTION_SOURCE_AFTER_TARGET")
        deadline = clock.now_utc()+timedelta(seconds=45)
        resources = []
        overflow = [False]
        def resource(item):
            if len(resources) < 2049:
                resources.append(item)
            else:
                overflow[0] = True
        service = ObservationService(self.pipeline)
        endpoint = source_origin(request["url"])
        try:
            reservation, delay = service.admission.reserve(cid, operation, endpoint, deadline)
        except (PermissionError, TimeoutError):
            return BlockedReason("Source host admission denied; review access recovery", "SOURCE_ACCESS_DENIED")
        if reservation is None:
            return BlockedReason("Source host is busy; retry projection after the rate limit", "SOURCE_HOST_BUSY")
        try:
            if not browser_execution_lock.acquire(timeout=15):
                return BlockedReason("Browser worker busy; retry projection", "BROWSER_BUSY")
            try:
                from tmo.infrastructure.browser_guard import browser_guard
                with browser_guard(self.pipeline.root, timeout=15):
                    if clock.now_utc() >= target:
                        return BlockedReason("Target arrived while waiting for the browser",
                                             "PROJECTION_SOURCE_AFTER_TARGET")
                    with self.pipeline.metadata_lock:
                        if not self.pipeline.observation_authorized(cid):
                            return BlockedReason("Source authorization was cancelled", "SOURCE_NOT_AUTHORIZED")
                        self.source_event(cid, "SourceStarted", {"source_operation_id": operation,
                            "url": request["url"], "target_utc": request["target_utc"],
                            "generation": self.pipeline.generation(cid), "attempt": self.attempt(cid),
                            "strategy": request["projection_strategy"], "authorized": True})
                    browser = service.browser(cid, request)
                    browser.resource_observer = resource
                    browser.capture_mode = request.get("capture_mode", "VIEWPORT")
                    browser.extended_height = request.get("extended_height", 2400)
                    async def started(instant):
                        with self.pipeline.metadata_lock:
                            if not self.pipeline.observation_authorized(cid):
                                raise PermissionError("Source authorization cancelled")
                    try:
                        result = asyncio.run(browser.capture(cid, operation, request["url"],
                            CaptureWindow(clock.now_utc(), deadline), started))
                    except Exception as error:
                        from tmo.infrastructure.access_resilience import AccessFailure
                        detail = {"source_operation_id": operation, "error_class": type(error).__name__}
                        if isinstance(error, AccessFailure):
                            detail.update(http_status=error.status, scope=error.scope)
                        self.source_event(cid, "SourceStopped", detail)
                        if isinstance(error, ValueError) and browser.capture_mode != "VIEWPORT":
                            return BlockedReason(str(error), "CAPTURE_REGION_UNAVAILABLE")
                        if isinstance(error, AccessFailure):
                            return BlockedReason("Source navigation returned HTTP "+str(error.status),
                                                 "SOURCE_ACCESS_DENIED" if error.status in (401, 403) else "SOURCE_HTTP_ERROR")
                        return BlockedReason("Current page navigation failed: "+type(error).__name__,
                                             "SOURCE_NAVIGATION_FAILED")
            except TimeoutError:
                return BlockedReason("Shared browser worker busy; retry projection", "BROWSER_BUSY")
            finally:
                browser_execution_lock.release()
        finally:
            service.admission.release(cid, operation, endpoint, reservation)
        completed = self.source_event(cid, "SourceCompleted", {"source_operation_id": operation,
            "captured_at_utc": result.captured_at_utc.isoformat(), "sha256": result.sha256,
            "resources": resources, "resource_overflow": overflow[0],
            "composition_layout_sha256": None})
        if not self.pipeline.observation_authorized(cid):
            return BlockedReason("Source authorization was cancelled", "SOURCE_NOT_AUTHORIZED")
        if result.captured_at_utc >= target:
            return BlockedReason("Source screenshot completed at or after the target",
                                 "PROJECTION_SOURCE_AFTER_TARGET")
        content = read_bounded(result.media_path)
        dimensions = inspect_png(content)
        digest = hashlib.sha256(content).hexdigest()
        if digest != result.sha256 or dimensions != (result.image_width, result.image_height):
            raise ValueError("Source screenshot integrity mismatch")
        from tmo.application.pixel_projection import create_pixel_projection
        from tmo.application.temporal_compositor import CompositionBlocked
        from tmo.application.temporal_models import TemporalModelError
        self.pipeline.transition(cid, "Rendering")
        try:
            known_at = clock.now_utc()
            model_spec = request.get("temporal_model") or {}
            scene_args = ({"scene_authority": self.pipeline.scene_authority(cid),
                "scene_records": self.pipeline.scene_rules(model_spec["scene_id"], known_at)
                    if model_spec.get("rule_refs") else ()}
                if model_spec.get("model_id") == "CAUSAL_SCENE_MODEL" else {})
            output, composition = create_pixel_projection(self.pipeline.root, cid, operation,
                request["target_utc"], content, result.captured_at_utc, known_at,
                request.get("temporal_model"), **scene_args)
        except TemporalModelError as error:
            return BlockedReason(error.reason, "MODEL_" + error.state)
        except (CompositionBlocked, OSError, ValueError, KeyError) as error:
            diagnostic = None
            if isinstance(error, CompositionBlocked) and model_spec.get("model_id") == "CAUSAL_SCENE_MODEL":
                from tmo.application.semantic_evolution import diagnose_scene
                diagnostic = diagnose_scene([], None, requested_model=model_spec, effective_model=None,
                                            blocked_reason=str(error), carry_forward_assumed=False)
            return BlockedReason(str(error), "COMPOSITION_BLOCKED", semantic_diagnostic=diagnostic)
        source = {"source_operation_id": operation, "source_url": request["url"],
            "final_url": result.final_url.split("?")[0].split("#")[0],
            "viewport": [result.viewport_width, result.viewport_height],
            "browser": "chromium", "browser_version": result.browser_version,
            "rendering": {"full_page": browser.capture_mode == "FULL_PAGE", "format": "PNG",
                          "service_workers": "blocked", **(browser.last_render_metadata or {})},
            "source_observed_at_utc": result.captured_at_utc.isoformat(),
            "sha256": digest, "path": "projection/source.png", "strategy": request["projection_strategy"],
            "assumptions": [composition["assumption"]],
            "resolved_resources": resources, "resource_diagnostics_truncated": overflow[0],
            "pixel_region_ids": composition["region_ids"]}
        width, height = inspect_png(output)
        artifact_id = str(uuid4())
        created_at = clock.now_utc().isoformat()
        manifest = {"capture_id": cid, "filename": "projection/projection.png",
            "path": "projection/projection.png", "artifact_id": artifact_id,
            "source_operation_id": operation, "generation": self.pipeline.generation(cid),
            "attempt": self.attempt(cid), "target_utc": request["target_utc"], "url": request["url"],
            "sha256": hashlib.sha256(output).hexdigest(), "byte_size": len(output),
            "width": width, "height": height, "format": "PNG",
            "renderer_version": composition["renderer_version"], "source": source,
            "reconstructed_at_utc": created_at}
        composition.update(projection_dimensions=[width, height], source_dimensions=list(dimensions))
        from tmo.application.pixel_projection import describe_pixel_artifacts
        describe_pixel_artifacts(composition, content, output, request.get("local_target"))
        if composition.get("manifest_schema"):
            composition.update(projection_artifact_id=artifact_id, source_artifact_id=operation + ":source",
                source_path="projection/source.png", projection_path="projection/projection.png",
                source_created_at_utc=result.captured_at_utc.isoformat(), projection_created_at_utc=created_at,
                source_format="PNG", projection_format="PNG")
        self.source_event(cid, "InputsResolved", {"source": source, "target_utc": request["target_utc"],
            "composition": composition, "generation": manifest["generation"], "attempt": manifest["attempt"]}, cause=completed)
        folder = self.folder(cid)
        for name, data in (("projection/source.png", content), ("projection/projection.png", output),
                ("composition_manifest.json", json.dumps(composition, sort_keys=True).encode()),
                ("reconstruction.json", json.dumps(manifest, sort_keys=True).encode())):
            publish_once(safe_path(self.pipeline.root, (folder/name).relative_to(self.pipeline.root)), data)
        self.pipeline.transition(cid, "Verifying")
        self.verify_published(cid, manifest)
        self.pipeline.complete(cid, manifest)
        return None

    def verify_carry_forward(self, cid, manifest, request):
        if (manifest.get("capture_id") != cid or manifest.get("generation") != self.pipeline.generation(cid)
                or manifest.get("attempt") != self.attempt(cid) or manifest.get("url") != request["url"]
                or manifest.get("target_utc") != request["target_utc"]
                or manifest.get("filename") != "projection/projection.png"
                or manifest.get("path") != "projection/projection.png"):
            raise ValueError("Projection binding mismatch")
        source = manifest["source"]
        event = next((e for e in reversed(self.pipeline.job_events(cid))
                      if e.event_type == "V5ReconstructionSourceCompleted"), None)
        started = next((e for e in self.pipeline.job_events(cid)
                        if e.event_type == "V5ReconstructionSourceStarted" and event
                        and e.event_id == event.causation_id), None)
        resolved = next((e for e in self.pipeline.job_events(cid)
                         if e.event_type == "V5ReconstructionInputsResolved" and event
                         and e.causation_id == event.event_id), None)
        captured = datetime.fromisoformat(source["source_observed_at_utc"])
        if (not request.get("source_observation_authorized") or not started or not resolved
                or not started.payload.get("authorized")
                or started.payload.get("url") != request["url"]
                or started.payload.get("target_utc") != request["target_utc"]
                or started.payload.get("strategy") != request["projection_strategy"]
                or started.payload.get("generation") != manifest["generation"]
                or started.payload.get("attempt") != manifest["attempt"]
                or started.payload.get("source_operation_id") != source["source_operation_id"]
                or resolved.payload.get("source") != source
                or resolved.payload.get("target_utc") != request["target_utc"]
                or not started.occurred_at_utc <= captured < datetime.fromisoformat(request["target_utc"])):
            raise ValueError("Projection source causal or temporal binding mismatch")
        if (not event or source["source_operation_id"] != event.payload["source_operation_id"]
                or source["sha256"] != event.payload["sha256"]
                or source["source_observed_at_utc"] != event.payload["captured_at_utc"]
                or source["path"] != "projection/source.png"
                or source["strategy"] != request["projection_strategy"]
                or source["resolved_resources"] != event.payload["resources"]):
            raise ValueError("Projection source binding mismatch")
        folder = self.folder(cid)
        for name in ("projection/source.png", "projection/projection.png"):
            content = read_bounded(safe_path(self.pipeline.root, (folder/name).relative_to(self.pipeline.root)))
            if (hashlib.sha256(content).hexdigest() != manifest["sha256"] or source["sha256"] != manifest["sha256"]
                    or len(content) != manifest["byte_size"]
                    or inspect_png(content) != (manifest["width"], manifest["height"])):
                raise ValueError("Projection PNG integrity mismatch")

    def verify_published(self, cid, manifest):
        if not self.pipeline.reconstruction_requested(cid):
            raise ValueError("Reconstruction was not requested")
        request = self.request(cid)
        if manifest.get("renderer_version") in ("temporal-raster-layers/1", "pixel-temporal/1"):
            return self.verify_composition(cid, manifest, request)
        if manifest.get("renderer_version") == "carry-forward/1":
            return self.verify_carry_forward(cid, manifest, request)
        source = self.registry.resolve(request["url"], request["target_utc"])
        if isinstance(source, BlockedReason):
            raise ValueError("Published source is no longer verifiable")
        if (manifest.get("capture_id") != cid or manifest.get("generation") != self.pipeline.generation(cid)
                or manifest.get("attempt") != self.attempt(cid) or
                manifest.get("source") != ({**source.manifest, "strategy": "TARGET_SPECIFIC_SNAPSHOT"}
                    if request.get("projection_strategy") else source.manifest)
                or manifest.get("url") != request["url"] or manifest.get("target_utc") != request["target_utc"]
                or manifest.get("renderer_version") != RENDERER
                or manifest.get("filename") != ("projection/projection.png" if request.get("projection_strategy") else "Reconstructed.png")
                or manifest.get("path") != manifest.get("filename")):
            raise ValueError("Published manifest binding mismatch")
        stamp = datetime.fromisoformat(manifest["reconstructed_at_utc"])
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("Invalid reconstruction timestamp")
        path = safe_path(self.pipeline.root, (self.folder(cid)/manifest["filename"]).relative_to(self.pipeline.root))
        content = read_bounded(path)
        if (len(content) != manifest["byte_size"] or hashlib.sha256(content).hexdigest() != manifest["sha256"]
                or manifest["sha256"] != source.manifest["sha256"]
                or inspect_png(content) != (manifest["width"], manifest["height"])
                or (manifest["width"], manifest["height"]) != (source.manifest["width"], source.manifest["height"])):
            raise ValueError("Published PNG integrity mismatch")

    def verify_composition(self, cid, manifest, request):
        from tmo.application.composition_layout import render_layout
        folder = self.folder(cid)
        source = manifest["source"]
        events = self.pipeline.job_events(cid)
        completed = next((e for e in events if e.event_type == "V5ReconstructionSourceCompleted"
                          and e.payload["source_operation_id"] == source["source_operation_id"]), None)
        started = next((e for e in events if e.event_type == "V5ReconstructionSourceStarted"
                        and completed and e.event_id == completed.causation_id), None)
        resolved = next((e for e in events if e.event_type == "V5ReconstructionInputsResolved"
                         and e.payload.get("source") == source), None)
        if (not started or not started.payload.get("authorized") or not request.get("source_observation_authorized")
                or not completed or not resolved or resolved.causation_id != completed.event_id
                or started.payload.get("source_operation_id") != source["source_operation_id"]
                or manifest.get("source_operation_id") != source["source_operation_id"]
                or started.payload.get("url") != request["url"]
                or started.payload.get("target_utc") != request["target_utc"]
                or started.payload.get("generation") != manifest["generation"]
                or started.payload.get("attempt") != manifest["attempt"]
                or not started.occurred_at_utc <= datetime.fromisoformat(source["source_observed_at_utc"]) < datetime.fromisoformat(request["target_utc"])
                or completed.payload["sha256"] != source["sha256"]
                or completed.payload["captured_at_utc"] != source["source_observed_at_utc"]
                or manifest["capture_id"] != cid or manifest["target_utc"] != request["target_utc"]
                or manifest["url"] != request["url"] or manifest["generation"] != self.pipeline.generation(cid)
                or manifest["attempt"] != self.attempt(cid) or manifest["filename"] != "projection/projection.png"
                or manifest["path"] != manifest["filename"] or manifest.get("format") != "PNG"
                or source["path"] != "projection/source.png"):
            raise ValueError("Composition binding mismatch")
        original = read_bounded(safe_path(folder, source["path"]))
        if hashlib.sha256(original).hexdigest() != source["sha256"]:
            raise ValueError("Source integrity mismatch")
        if manifest.get("renderer_version") == "pixel-temporal/1":
            from tmo.application.pixel_projection import replay_pixel_projection
            saved_pixel = json.loads(safe_path(folder, "composition_manifest.json").read_text(encoding="utf-8"))
            known = datetime.fromisoformat(saved_pixel["known_at_utc"])
            if not datetime.fromisoformat(source["source_observed_at_utc"]) <= known <= datetime.fromisoformat(manifest["reconstructed_at_utc"]):
                raise ValueError("Pixel knowledge time mismatch")
            model_spec = request.get("temporal_model") or {}
            scene_args = ({"scene_authority": self.pipeline.scene_authority(cid),
                "scene_records": self.pipeline.scene_rules(model_spec["scene_id"], known)
                    if model_spec.get("rule_refs") else ()}
                if model_spec.get("model_id") == "CAUSAL_SCENE_MODEL" else {})
            expected, evidence = replay_pixel_projection(self.pipeline.root, cid, source["source_operation_id"],
                request["target_utc"], original, source["source_observed_at_utc"], saved_pixel,
                request.get("temporal_model"), **scene_args)
            if source.get("pixel_region_ids") != evidence["region_ids"]:
                raise ValueError("Pixel region binding mismatch")
        else:
            expected, evidence = render_layout(self.pipeline.root, cid, request["target_utc"], source["sha256"],
                                              source["source_observed_at_utc"], original,
                                              completed.payload.get("composition_layout_sha256"))
        actual = read_bounded(safe_path(folder, manifest["filename"]))
        saved = json.loads(safe_path(folder, "composition_manifest.json").read_text(encoding="utf-8"))
        evidence.update(projection_dimensions=list(inspect_png(expected)), source_dimensions=list(inspect_png(original)))
        recorded = resolved.payload.get("composition", {})
        if evidence.get("manifest_schema") == "pixel-composition/1":
            from tmo.application.pixel_projection import describe_pixel_artifacts
            describe_pixel_artifacts(evidence, original, expected, request.get("local_target"))
            evidence.update(projection_artifact_id=manifest["artifact_id"],
                source_artifact_id=source["source_operation_id"] + ":source",
                source_path="projection/source.png", projection_path="projection/projection.png",
                source_created_at_utc=source["source_observed_at_utc"],
                projection_created_at_utc=manifest["reconstructed_at_utc"], source_format="PNG", projection_format="PNG")
            if recorded != evidence:
                raise ValueError("Pixel composition event binding mismatch")
        elif evidence.get("manifest_schema"):
            context = evidence["layout"].get("context", {})
            if (evidence["manifest_schema"] != "temporal-composition/1"
                    or manifest.get("format") != "PNG"
                    or context.get("source_operation_id") != source["source_operation_id"]
                    or context.get("source_url") != request["url"]
                    or context.get("target_local") != request.get("local_target")
                    or context.get("capture_mode") != request.get("capture_mode", "VIEWPORT")
                    or not manifest.get("artifact_id")):
                raise ValueError("Composition provenance binding mismatch")
            evidence.update(projection_artifact_id=manifest["artifact_id"],
                source_artifact_id=source["source_operation_id"] + ":source",
                source_path="projection/source.png", projection_path="projection/projection.png",
                source_created_at_utc=source["source_observed_at_utc"],
                projection_created_at_utc=manifest["reconstructed_at_utc"], source_format="PNG", projection_format="PNG")
            if recorded != evidence:
                raise ValueError("Complete composition event binding mismatch")
        if any(recorded.get(key) != evidence.get(key) for key in
               ("layout_sha256", "source_sha256", "projection_sha256", "renderer_version")):
            raise ValueError("Composition event binding mismatch")
        if (actual != expected or hashlib.sha256(actual).hexdigest() != manifest["sha256"]
                or list(inspect_png(actual)) != [manifest["width"], manifest["height"]]
                or len(actual) != manifest["byte_size"] or saved != evidence):
            raise ValueError("Composition integrity or replay mismatch")

    def recover_one(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            return False
        folder = self.folder(cid)
        relative = folder.relative_to(self.pipeline.root)
        image_name = ("projection/projection.png" if self.request(cid).get("projection_strategy")
                      and (folder/"projection/projection.png").exists() else "Reconstructed.png")
        image = safe_path(self.pipeline.root, relative/image_name)
        metadata = safe_path(self.pipeline.root, relative/"reconstruction.json")
        if image.exists() and metadata.exists():
            manifest = json.loads(metadata.read_text(encoding="utf-8"))
            self.verify_published(cid, manifest)
            if self.pipeline.state(cid) == "RESOLVING":
                self.pipeline.transition(cid, "Rendering")
            if self.pipeline.state(cid) == "RENDERING":
                self.pipeline.transition(cid, "Verifying")
            self.pipeline.complete(cid, manifest)
            return True
        if metadata.exists():
            raise ValueError("Published manifest has no image")
        # An unbound image or temporary file cannot establish success.
        candidates = [image] if image.exists() else []
        source_image = safe_path(self.pipeline.root, relative/"projection/source.png")
        if source_image.exists():
            candidates.append(source_image)
        candidates.extend((folder/"projection").glob(".*.tmp"))
        candidates.extend(folder.glob(".Reconstructed.png-*.tmp"))
        candidates.extend(folder.glob(".reconstruction.json-*.tmp"))
        for path in candidates:
            path = safe_path(self.pipeline.root, path.relative_to(self.pipeline.root))
            quarantine = folder / (".quarantine-"+str(uuid4())+"-"+path.name)
            os.link(path, quarantine)
            path.unlink()
        return False

    def recover(self):
        deferred = set()
        for event in self.pipeline.events():
            if event.event_type != "V5CaptureRequested":
                continue
            cid = event.aggregate_id
            if self.pipeline.state(cid) not in {"RESOLVING", "RENDERING", "VERIFYING"}:
                continue
            try:
                if not self.recover_one(cid):
                    self.pipeline.retry_or_fail(cid, "Interrupted reconstruction")
            except (OSError, sqlite3.Error):
                deferred.add(cid)
            except (ValueError, KeyError, TypeError) as error:
                try:
                    self.pipeline.transition(cid, "Failed", {"reason": str(error)})
                except (OSError, sqlite3.Error):
                    deferred.add(cid)
        return deferred
