"""One-shot, isolated real-clock validation against the public httpbin test endpoint."""
import argparse
from datetime import timedelta
import hashlib
import json
from pathlib import Path
import time

from PySide6.QtCore import QCoreApplication
from tmo.application.observation_supervisor import ensure_supervisor, request_supervisor_stop
from tmo.application.temporal_models import TRANSFORMATION
from tmo.application.v5_pipeline import CapturePipeline
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.v5_snapshots import inspect_png


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument("--reuse-empty-workspace", action="store_true",
                        help="Reuse an isolated workspace with no capture events after startup recovery")
    args = parser.parse_args()
    root = args.workspace.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()) and not args.reuse_empty_workspace:
        raise ValueError("Use a new empty isolated workspace")
    app = QCoreApplication.instance() or QCoreApplication([])
    pipeline = CapturePipeline(SQLiteEventStore(root / "tmo.sqlite3"), root)
    if pipeline.events():
        raise ValueError("Workspace already contains capture events")
    try:
        ready = ensure_supervisor(root)
        now = pipeline.clock.now_utc()
        target = now + timedelta(seconds=150)
        spec = {"model_id": TRANSFORMATION, "version": "1",
                "rule_reference": "phase1293:explicit-horizontal-reflection",
                "rule_recorded_at_utc": now.isoformat(), "effective_at_utc": target.isoformat()}
        cid = pipeline.submit("https://httpbin.org/html", target, authorize_observation=True,
            request_reconstruction=True, projection_strategy="CARRY_FORWARD_LAST_OBSERVATION",
            temporal_model=spec)
        request = pipeline.events(cid)[0].payload
        folder = pipeline.folder(cid, now)
        print("Capture", cid, "target", target.isoformat(), flush=True)
        deadline = time.monotonic() + 240
        while time.monotonic() < deadline:
            kinds = {e.event_type for e in pipeline.events(cid)}
            if kinds & {"V5Reconciled", "V5ReconciliationFailed", "V5ObservationFailed",
                        "V5ObservationBlocked", "V5ObservationUncertain", "V5CaptureMissed"}:
                break
            if "V5ReconstructionBlocked" in kinds or "V5ReconstructionFailed" in kinds:
                # The independently scheduled observation still runs at the original target.
                if "V5ObservationCompleted" in kinds:
                    break
            time.sleep(1)
        events = pipeline.events(cid)
        kinds = {e.event_type for e in events}
        manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
        artifacts = []
        for path in sorted(folder.rglob("*.png")):
            data = path.read_bytes()
            artifacts.append({"path": str(path.relative_to(folder)), "sha256": hashlib.sha256(data).hexdigest(),
                              "dimensions": list(inspect_png(data)), "bytes": len(data)})
        composition_path = folder / "composition_manifest.json"
        composition = json.loads(composition_path.read_text(encoding="utf-8")) if composition_path.exists() else {}
        result = {"capture_id": cid, "request": request, "supervisor_ready": ready,
            "workspace": str(root), "capture_folder": str(folder), "finished_at_utc": pipeline.clock.now_utc().isoformat(),
            "projection_status": manifest.get("projection", {}).get("status"),
            "observation_status": manifest.get("observation"), "reconciliation_status": manifest.get("reconciliation"),
            "model": composition.get("temporal_model"), "source_observed_at_utc": composition.get("source_observed_at_utc"),
            "known_at_utc": composition.get("known_at_utc"), "target_utc": composition.get("target_utc"),
            "events": [{"type": e.event_type, "id": str(e.event_id), "at": e.occurred_at_utc.isoformat()}
                       for e in events], "artifacts": artifacts,
            "verified": {"projection": "V5ArtifactVerified" in kinds,
                         "observation": "V5ObservedArtifactVerified" in kinds,
                         "reconciliation": "V5Reconciled" in kinds}}
        (root / "validation.json").write_text(json.dumps(result, indent=2, default=dict), encoding="utf-8")
        success = all(result["verified"].values())
        print(json.dumps({"workspace": str(root), "capture_id": cid, "verified": result["verified"],
                          "projection": result["projection_status"], "observation": result["observation_status"],
                          "reconciliation": result["reconciliation_status"]}, indent=2), flush=True)
        return 0 if success else 1
    finally:
        if not args.reuse_empty_workspace:
            request_supervisor_stop(root)
        del app


if __name__ == "__main__":
    raise SystemExit(main())
