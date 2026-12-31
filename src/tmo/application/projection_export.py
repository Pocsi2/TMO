"""Read-only projection export. Observation lifecycle is owned elsewhere."""
from pathlib import Path
import hashlib

from tmo.infrastructure.v5_snapshots import publish_once, read_bounded


def export_projection(timeline, capture_id, version, destination):
    if version.get("role") != "PROJECTED":
        raise ValueError("Only a projected artifact can be exported")
    source, content, _ = timeline.read_version(capture_id, version)
    destination = Path(destination).resolve()
    if destination.is_relative_to(source.parent.parent):
        raise ValueError("Export destination must be outside the capture folder")
    publish_once(destination, content)
    if hashlib.sha256(read_bounded(destination)).hexdigest() != version["sha256"]:
        raise ValueError("Export integrity mismatch")
    return destination
