"""Characterize as-of noninterference on private copies of synthetic evidence."""
from datetime import datetime
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from tmo.application.pixel_projection import render_pixel_versions
from tmo.application.pixel_temporal_resolver import read_version

root = Path("docs/evidence/phase1210/simulation")
case = json.loads((root / "A_future_recorded/simulation_manifest.json").read_text(encoding="utf-8"))
m = case["production_manifest"]
selected, later = m["version_ids"]
t, k = datetime.fromisoformat(m["target_utc"]), datetime.fromisoformat(m["known_at_utc"])
def render(base, ids):
    return render_pixel_versions(base, ids, m["region_ids"], t, k, tuple(m["dimensions"]))
def fails(base, ids):
    try:
        render(base, ids)
    except (ValueError, OSError) as e:
        return type(e).__name__ + ": " + str(e).replace(str(base), "<private>")
    raise AssertionError("Expected artifact validation failure")
with TemporaryDirectory() as temp:
    base = Path(temp) / "assets"
    shutil.copytree(root / "assets", base)
    later_path = base / read_version(base, later).region.artifact_path
    later_path.unlink()
    missing_later = fails(base, [selected, later])
    render(base, [selected])
    selected_path = base / read_version(base, selected).region.artifact_path
    selected_path.write_bytes(b"corrupt")
    corrupt_selected = fails(base, [selected])
    selected_path.unlink()
    missing_selected = fails(base, [selected])
    print(json.dumps({"post_K_missing_asset_blocks_render": missing_later,
        "selected_only_renders": True, "selected_corrupt_blocks": corrupt_selected,
        "selected_missing_blocks": missing_selected}, indent=2))
