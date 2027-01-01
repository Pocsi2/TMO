"""Inspect an existing isolated validation without starting workers or navigating."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import sqlite3

from tmo.infrastructure.v5_snapshots import inspect_png


def inspect(root):
    root = Path(root).resolve()
    db = sqlite3.connect((root / "tmo.sqlite3").as_uri() + "?mode=ro", uri=True)
    try:
        db.execute("PRAGMA query_only=ON")
        rows = db.execute("SELECT aggregate_id,event_id,event_type,occurred_at_utc,payload_json "
                          "FROM events ORDER BY append_sequence").fetchall()
    finally:
        db.close()
    requests = [r for r in rows if r[2] == "V5CaptureRequested"]
    if len(requests) != 1:
        raise ValueError("Expected exactly one isolated capture")
    cid = requests[0][0]
    request = json.loads(requests[0][4])
    folder = root / "captures" / datetime.fromisoformat(request["requested_at_utc"]).strftime("%Y/%m/%d") / cid
    manifest = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    composition = json.loads((folder / "composition_manifest.json").read_text(encoding="utf-8"))
    reconciliation = json.loads((folder / "reconciliation/reconciled.json").read_text(encoding="utf-8"))
    expected = {"projection/source.png": composition["source_sha256"],
                **{name: item["sha256"] for name, item in manifest["artifacts"].items()}}
    difference = reconciliation.get("difference_artifact")
    if difference:
        expected[difference["path"]] = difference["sha256"]
    artifacts = []
    for name, digest in expected.items():
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()):
            raise ValueError("Artifact outside capture")
        data = path.read_bytes()
        actual = hashlib.sha256(data).hexdigest()
        if actual != digest:
            raise ValueError("Hash mismatch: " + name)
        artifacts.append({"path": name, "sha256": actual, "dimensions": list(inspect_png(data)),
                          "bytes": len(data), "verified": True})
    model = composition["temporal_model"]
    kinds = {r[2] for r in rows if r[0] == cid}
    required = {"V5ArtifactVerified", "V5CaptureScheduled", "V5ObservedArtifactVerified",
                "V5ObservationCompleted", "V5Reconciled"}
    return {"capture_id": cid, "capture_folder": str(folder), "request": request,
            "source_observed_at_utc": composition["source_observed_at_utc"],
            "known_at_utc": composition["known_at_utc"], "target_utc": composition["target_utc"],
            "projection_created_at_utc": manifest["artifacts"]["projection/projection.png"]["reconstructed_at_utc"],
            "observation": manifest["observation_details"],
            "reconciliation_status": manifest["reconciliation"],
            "pixel_details": reconciliation.get("pixel_details"), "model": model,
            "artifacts": artifacts, "required_events_present": required <= kinds,
            "events": [{"id": r[1], "type": r[2], "at": r[3]} for r in rows if r[0] == cid]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    report = inspect(args.workspace)
    destination = args.workspace / "inspection.json"
    destination.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({"report": str(destination.resolve()), "required_events_present": report["required_events_present"],
                      "artifacts_verified": len(report["artifacts"])}, indent=2))
