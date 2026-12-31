"""Explicit local operator registration of a target-bound complete PNG."""
import argparse
import os
from pathlib import Path

from tmo.domain.clocks import SystemPhysicalClock
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.v5_snapshots import SnapshotRegistry
from tmo.infrastructure.v5_workspace import workspace_root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workspace", type=Path, default=workspace_root())
    for field in ("url", "target", "sha256", "version", "operator", "provenance"):
        parser.add_argument("--"+field, required=True)
    parser.add_argument("--png", type=Path, required=True)
    parser.add_argument("--viewport", required=True, nargs=2, type=int, metavar=("WIDTH", "HEIGHT"))
    args = parser.parse_args()
    root = args.workspace.resolve()
    registry = SnapshotRegistry(SQLiteEventStore(root/"tmo.sqlite3"), root, SystemPhysicalClock())
    try:
        sid = registry.register(url=args.url, target=args.target, png=args.png, expected_sha256=args.sha256,
                                version=args.version, operator=args.operator, provenance=args.provenance,
                                viewport=args.viewport)
    except (ValueError, OSError) as error:
        parser.error(str(error))
    print("Registered snapshot:", sid)


if __name__ == "__main__":
    main()
