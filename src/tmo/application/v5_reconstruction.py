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
        inputs = self.registry.resolve(request["url"], request["target_utc"])
        self.deadline(start)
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
        publish_once(safe_path(self.pipeline.root, (folder/"Reconstructed.png").relative_to(self.pipeline.root)), content)
        self.deadline(start)
        publish_once(safe_path(self.pipeline.root, (folder/"reconstruction.json").relative_to(self.pipeline.root)),
                     json.dumps(manifest, sort_keys=True, ensure_ascii=False).encode("utf-8"))
        self.deadline(start)
        self.verify_published(cid, manifest)
        self.deadline(start)
        self.pipeline.complete(cid, manifest)
        return None

    def verify_published(self, cid, manifest):
        if not self.pipeline.reconstruction_requested(cid):
            raise ValueError("Reconstruction was not requested")
        request = self.request(cid)
        source = self.registry.resolve(request["url"], request["target_utc"])
        if isinstance(source, BlockedReason):
            raise ValueError("Published source is no longer verifiable")
        if (manifest.get("capture_id") != cid or manifest.get("generation") != self.pipeline.generation(cid)
                or manifest.get("attempt") != self.attempt(cid) or manifest.get("source") != source.manifest
                or manifest.get("url") != request["url"] or manifest.get("target_utc") != request["target_utc"]
                or manifest.get("renderer_version") != RENDERER or manifest.get("filename") != "Reconstructed.png"
                or manifest.get("path") != "Reconstructed.png"):
            raise ValueError("Published manifest binding mismatch")
        stamp = datetime.fromisoformat(manifest["reconstructed_at_utc"])
        if stamp.tzinfo is None or stamp.utcoffset() is None:
            raise ValueError("Invalid reconstruction timestamp")
        path = safe_path(self.pipeline.root, (self.folder(cid)/"Reconstructed.png").relative_to(self.pipeline.root))
        content = read_bounded(path)
        if (len(content) != manifest["byte_size"] or hashlib.sha256(content).hexdigest() != manifest["sha256"]
                or manifest["sha256"] != source.manifest["sha256"]
                or inspect_png(content) != (manifest["width"], manifest["height"])
                or (manifest["width"], manifest["height"]) != (source.manifest["width"], source.manifest["height"])):
            raise ValueError("Published PNG integrity mismatch")

    def recover_one(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            return False
        folder = self.folder(cid)
        relative = folder.relative_to(self.pipeline.root)
        image = safe_path(self.pipeline.root, relative/"Reconstructed.png")
        metadata = safe_path(self.pipeline.root, relative/"reconstruction.json")
        if image.exists() and metadata.exists():
            manifest = json.loads(metadata.read_text(encoding="utf-8"))
            self.verify_published(cid, manifest)
            self.pipeline.complete(cid, manifest)
            return True
        if metadata.exists():
            raise ValueError("Published manifest has no image")
        # An unbound image or temporary file cannot establish success.
        candidates = [image] if image.exists() else []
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
