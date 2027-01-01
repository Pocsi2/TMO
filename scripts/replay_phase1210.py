"""Replay persisted Phase 12.10 production manifests in fresh Python processes."""
import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from tmo.application.pixel_decomposition import decode, pixel_digest
from tmo.application.pixel_projection import render_pixel_versions

def normalized(value):
    return json.loads(json.dumps(value))

def replay(root):
    results = {}
    for path in sorted(root.glob("*/simulation_manifest.json")):
        case = json.loads(path.read_text(encoding="utf-8"))
        if "production_manifest" not in case:
            continue
        saved = case["production_manifest"]
        output, manifest = render_pixel_versions(root / "assets", saved["version_ids"],
            saved["region_ids"], datetime.fromisoformat(saved["target_utc"]),
            datetime.fromisoformat(saved["known_at_utc"]), tuple(saved["dimensions"]))
        assert normalized(manifest) == saved, path.parent.name
        assert hashlib.sha256(output).hexdigest() == saved["projection_sha256"]
        assert pixel_digest(decode(output)) == case["output_rgba_sha256"]
        results[path.parent.name] = saved["projection_sha256"]
    assert len(results) == 4
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--child", action="store_true")
    args = parser.parse_args()
    if args.child:
        print(json.dumps(replay(args.root), sort_keys=True))
    else:
        command = [sys.executable, __file__, str(args.root.resolve()), "--child"]
        a = subprocess.check_output(command, text=True).strip()
        b = subprocess.check_output(command, text=True).strip()
        assert a == b
        print(json.dumps({"fresh_process_replays": 2, "equal": True, "outputs": json.loads(a)}, indent=2))
