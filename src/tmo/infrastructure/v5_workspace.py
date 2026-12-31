"""Workspace metadata publication and bounded verified image reading."""
import json
import os
from pathlib import Path
import tempfile
import time


def publish_metadata(path, document):
    path = Path(path)
    fd, temporary = tempfile.mkstemp(prefix=".metadata-", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(document, stream, indent=2, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        # Windows scanners can briefly hold the freshly closed temporary file.
        for attempt in range(6):
            try:
                os.replace(temporary, path)
                break
            except OSError as error:
                if getattr(error, "winerror", None) not in (32, 33) or attempt == 5:
                    raise
                time.sleep(0.02 * (2 ** attempt))
    finally:
        try:
            os.unlink(temporary)
        except OSError:
            # Preserve the publication error if cleanup is also blocked.
            pass


def workspace_root():
    configured = os.environ.get("TMO_WORKSPACE")
    return Path(configured).expanduser().resolve() if configured else (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "TMO").resolve()

def storage_view(pipeline, capture_id):
    """Read-only paths and integrity from the capture's persisted storage."""
    from datetime import datetime
    import hashlib
    import json
    from tmo.infrastructure.v5_snapshots import safe_path, read_bounded

    events = pipeline.events(capture_id)
    if not events or events[0].event_type != "V5CaptureRequested":
        raise ValueError("Unknown capture")
    folder = pipeline.folder(capture_id, datetime.fromisoformat(events[0].payload["requested_at_utc"])).resolve()
    manifest = safe_path(folder, "manifest.json")
    document = json.loads(manifest.read_text(encoding="utf-8")) if manifest.is_file() else {}
    if document and document.get("capture_id") != str(capture_id):
        raise ValueError("Manifest capture identity mismatch")
    committed = {e.payload["filename"]: e.payload for e in events
                 if e.event_type in {"V5ArtifactVerified", "V5ObservedArtifactVerified", "V5ReconciledArtifactVerified"}}
    artifacts = []
    for name, entry in document.get("artifacts", {}).items():
        if name not in committed or committed[name].get("sha256") != entry.get("sha256"):
            continue
        path = safe_path(folder, name).resolve()
        exists = path.is_file()
        status = "MISSING"
        if exists:
            try:
                digest = hashlib.sha256(read_bounded(path)).hexdigest()
                status = "VERIFIED" if digest == entry.get("sha256") else "INVALID"
            except (OSError, ValueError):
                status = "INVALID"
        artifacts.append({"name": name, "path": path if exists else None,
                          "sha256": entry.get("sha256"), "status": status})
    return {"root": pipeline.root.resolve(), "capture_id": str(capture_id), "folder": folder,
            "hierarchy": folder.parent.relative_to(pipeline.root.resolve() / "captures"),
            "manifest": manifest if manifest.is_file() else None, "artifacts": artifacts}
