"""Packaged, offline recovery probe using controlled document evidence."""
import hashlib
import json
from datetime import timedelta
from pathlib import Path
from uuid import UUID


def run(directory, output):
    from tmo.domain.clocks import SystemPhysicalClock
    from tmo.domain.temporal import CaptureRequest, CaptureWindow
    from tmo.domain.provider_contracts import ObservationType
    from tmo.application.projection_service import ProjectionService
    from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
    from tmo.infrastructure.capture_fence import CaptureFence, FenceConflict
    from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore

    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    clock = SystemPhysicalClock()
    store = SQLiteEventStore(root / "probe.sqlite3")
    artifacts = ProviderArtifactStore(root / "artifacts")
    rid = UUID("452b6afb-60c2-4b12-9885-ef410214d92f")
    fence = CaptureFence(store, clock)
    projection = store.get_projection_for_request(str(rid))
    if projection is None:
        now = clock.now_utc()
        request = CaptureRequest.create("https://example.org/", now - timedelta(days=1), now, request_id=rid)
        projection = ProjectionService(store, clock=clock).commit_request(request).projection
        token = fence.claim(str(rid), "http", request.window)
        content = b"Controlled recovery fixture, not external observation"
        kind = ObservationType.HTTP_DOCUMENT
        provenance = artifacts.put_manifest({"capture_id": str(rid), "observation_type": kind.value,
            "artifact_sha256": hashlib.sha256(content).hexdigest(), "origin": "local test fixture"})
        manifest = artifacts.stage_evidence(str(rid), "fixture", kind, content, provenance)
        fence.stage(token, {"media_manifest": manifest})
        phase = "STAGED"
    else:
        manifest = fence.recover_media(str(rid), artifacts)
        window = CaptureWindow(projection.window_start_utc, projection.window_end_utc)
        try:
            fence.claim(str(rid), "http", window)
        except FenceConflict:
            pass
        else:
            raise AssertionError("duplicate execution allowed")
        assert fence.inspect(str(rid))["state"] == "EXECUTION_UNCERTAIN"
        phase = "RECOVERED_WITHOUT_REEXECUTION"
    Path(output).write_text(json.dumps({"status": "PASS", "phase": phase,
        "projection_digest": projection.logical_digest, "target_utc": projection.target_utc.isoformat(),
        "artifact_sha256": manifest["artifact_sha256"], "fence": fence.inspect(str(rid))["state"],
        "scope": "controlled staged document; no external capture"}, indent=2), encoding="utf-8")
