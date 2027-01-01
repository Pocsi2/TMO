"""Isolated Phase 12.10 synthetic evidence harness. No network or application changes."""
import argparse
from dataclasses import asdict, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import shutil
import time
import tracemalloc

from PySide6.QtGui import QColor, QImage
from tmo.application.pixel_decomposition import decode, extract_regions, pixel_digest, png_bytes
from tmo.application.pixel_projection import render_pixel_versions
from tmo.application.pixel_temporal_resolver import persist_version, resolve_versions
from tmo.domain.pixel_regions import RegionSpec
from tmo.domain.pixel_versions import PixelRegionVersion

def at(h, m, s=0):
    return datetime(2026, 12, 28, h, m, s, tzinfo=timezone.utc)

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, default=lambda v: v.isoformat()), encoding="utf-8")

def fixture(name):
    im = QImage(64, 32, QImage.Format_RGBA8888)
    for y in range(32):
        for x in range(64):
            if name == "A":
                c = "#ff0000" if x < 32 else "#0000ff"
            elif name == "B":
                c = "#00ff00" if x < 32 else "#ffff00"
            else:
                c = "#000000" if x < 12 or (y < 8 and x < 48) else "#ffffff"
            im.setPixelColor(x, y, QColor(c))
    return png_bytes(im)

def difference(a, b):
    ia, ib = decode(a), decode(b)
    assert ia.size() == ib.size()
    out = QImage(ia.width(), ia.height(), QImage.Format_RGBA8888)
    count = 0
    for y in range(ia.height()):
        for x in range(ia.width()):
            changed = ia.pixelColor(x, y) != ib.pixelColor(x, y)
            count += changed
            out.setPixelColor(x, y, QColor("#ff00ff") if changed else QColor("#202020"))
    return count, png_bytes(out)

def main(root):
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    tracemalloc.start()
    assets = root / "assets"
    assets.mkdir()
    frames = {n: fixture(n) for n in "ABC"}
    for n, data in frames.items():
        (root / ("fixture_" + n + ".png")).write_bytes(data)

    def version(name, observed, recorded, start, end=None):
        data = frames[name]
        region = extract_regions(assets, "synthetic:scene", data, observed,
            [RegionSpec(0, 0, 64, 32, 0)], hashlib.sha256(data).hexdigest())[0]
        v = PixelRegionVersion.create(region, start, end, recorded, "SYNTHETIC_DECLARED_VALIDITY")
        persist_version(assets, v)
        return v

    a = version("A", at(10,0), at(10,0), at(10,0))
    b = version("B", at(10,2), at(10,10), at(10,8))
    known_b = version("B", at(10,0), at(10,0), at(10,8))
    expired = version("A", at(10,0), at(10,0), at(9,0), at(10,10))
    late = version("C", at(10,2), at(10,12), at(10,0))
    edge_start = version("C", at(10,0), at(10,5), at(10,15))
    edge_end = version("B", at(10,0), at(10,5), at(10,0), at(10,15))
    interior = version("A", at(10,0), at(10,5), at(10,10), at(10,20))
    frame_by_id = {v.version_id: n for v, n in [(a,"A"),(b,"B"),(known_b,"B"),
        (expired,"A"),(late,"C"),(edge_start,"C"),(edge_end,"B"),(interior,"A")]}
    rid = a.region.region_id
    T, K = at(10,15), at(10,5)
    cases = [
        ("A_future_recorded", [a,b], a, "A"),
        ("B_known_future_valid", [known_b], known_b, "B"),
        ("C_expired", [expired], None, None),
        ("D_late_arrival", [late], None, None),
        ("E_start_equals_T_recorded_equals_K", [edge_start], edge_start, "C"),
        ("E_end_equals_T", [edge_end], None, None),
        ("E_interior", [interior], interior, "A"),
        ("E_recorded_after_K", [b], None, None),
    ]
    results = {}
    for name, versions, expected, frame in cases:
        dest = root / name
        dest.mkdir()
        ids = [v.version_id for v in versions]
        resolution = resolve_versions(versions, T, K, [rid])
        assert [v.version_id for v in resolution.selected] == ([expected.version_id] if expected else [])
        assert resolution.status == ("RESOLVED" if expected else "UNKNOWN")
        source = frames[frame_by_id[versions[0].version_id]]
        (dest / "source.png").write_bytes(source)
        trace = [asdict(d) for d in resolution.decisions]
        write_json(dest / "resolver_decision_trace.json", trace)
        info = {"target": T, "knowledge": K, "status": resolution.status,
                "selected": [v.version_id for v in resolution.selected], "trace": trace}
        if expected:
            expected_bytes = frames[frame]
            output, manifest = render_pixel_versions(assets, ids, [rid], T, K, (64,32))
            mismatch, diff = difference(expected_bytes, output)
            assert mismatch == 0
            (dest / "expected.png").write_bytes(expected_bytes)
            (dest / "resolver_output.png").write_bytes(output)
            (dest / "difference.png").write_bytes(diff)
            info.update(mismatch_pixels=mismatch, expected_rgba_sha256=pixel_digest(decode(expected_bytes)),
                        output_rgba_sha256=pixel_digest(decode(output)), production_manifest=manifest)
        else:
            try:
                render_pixel_versions(assets, ids, [rid], T, K, (64,32))
            except ValueError as error:
                info["render_blocked"] = str(error)
            else:
                raise AssertionError("Unknown evidence rendered")
            info["image_outputs"] = "NOT_APPLICABLE_NO_ELIGIBLE_EVIDENCE"
        write_json(dest / "simulation_manifest.json", info)
        results[name] = {"status": resolution.status, "selected": info["selected"]}

    # Wrong K is an injected caller fault, not a defect in the resolver.
    bad, bad_manifest = render_pixel_versions(assets, [a.version_id,b.version_id], [rid], T, T, (64,32))
    count, diff = difference(frames["A"], bad)
    assert count == 2048 and bad_manifest["selected_versions"] == [b.version_id]
    (root / "negative_control_wrong_K.png").write_bytes(bad)
    (root / "negative_control_difference.png").write_bytes(diff)
    results["wrong_K_negative_control_mismatches"] = count

    one, one_manifest = render_pixel_versions(assets, [a.version_id], [rid], T, K, (64,32))
    two, two_manifest = render_pixel_versions(assets, [a.version_id,b.version_id], [rid], T, K, (64,32))
    reverse, reverse_manifest = render_pixel_versions(assets, [b.version_id,a.version_id], [rid], T, K, (64,32))
    assert pixel_digest(decode(one)) == pixel_digest(decode(two)) == pixel_digest(decode(reverse))
    assert two_manifest["selected_versions"] == reverse_manifest["selected_versions"]
    assert two_manifest["decisions"] == reverse_manifest["decisions"]
    assert one_manifest["regions"] != two_manifest["regions"]
    results["post_K_metadata_in_manifest"] = True
    results["manifest_input_order_sensitive"] = two_manifest["regions"] != reverse_manifest["regions"]
    duplicate = resolve_versions([a,a], T, K, [rid])
    assert duplicate.selected == (a,)
    conflict = version("C", at(10,0), at(10,0), at(10,0))
    ambiguous = resolve_versions([a,conflict], T, K, [rid])
    assert ambiguous.status == "UNKNOWN" and ambiguous.decisions[0].reason == "AMBIGUOUS_VERSIONS"
    results["duplicate_and_conflict"] = "PASS"

    # Corrupt only a private copy. The original evidence remains intact.
    damaged = root / "damaged_assets"
    shutil.copytree(assets, damaged)
    (damaged / b.region.artifact_path).write_bytes(b"corrupt")
    try:
        render_pixel_versions(damaged, [a.version_id,b.version_id], [rid], T, K, (64,32))
    except (ValueError, OSError) as error:
        results["post_K_corrupt_asset_blocks_render"] = str(error)
    else:
        raise AssertionError("Expected all-candidate validation to reject corrupt asset")
    shutil.rmtree(damaged)
    # A still renders when the post-K asset is absent from the input set.
    write_json(root / "noninterference_evidence.json", {
        "one_candidate": one_manifest, "with_post_K": two_manifest,
        "reversed": reverse_manifest, "pixel_equal": True})
    elapsed = time.perf_counter() - started
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    write_json(root / "results.json", {"results": results, "elapsed_seconds": elapsed,
        "python_tracemalloc_peak_bytes": peak, "scope": "synthetic production resolver and compositor"})
    print(json.dumps(results, sort_keys=True))

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    main(parser.parse_args().output)
