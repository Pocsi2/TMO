"""Reproducible local pixel checks through the production projection pipeline."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
from pathlib import Path

from PySide6.QtGui import QColor, QImage

from tmo.application.pixel_decomposition import decode, pixel_digest, png_bytes
from tmo.application.pixel_projection import create_pixel_projection, replay_pixel_projection
from tmo.application.temporal_models import PRESERVATION, SWAP, TRANSFORMATION, TemporalModelError


def canonical_png_hash(image):
    normalized = image.convertToFormat(QImage.Format_RGBA8888)
    normalized.setDotsPerMeterX(3780)
    normalized.setDotsPerMeterY(3780)
    return hashlib.sha256(png_bytes(normalized)).hexdigest()


def verify(output_dir):
    root = Path(output_dir)
    root.mkdir(parents=True, exist_ok=True)
    if any(root.iterdir()):
        raise ValueError("Evidence directory must be empty")
    now = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    effective = now + timedelta(hours=2)
    image = QImage(64, 64, QImage.Format_RGBA8888)
    colors = [QColor("red"), QColor("blue"), QColor("green"), QColor("yellow")]
    for y in range(64):
        for x in range(64):
            image.setPixelColor(x, y, colors[(y // 32)*2 + x // 32])
    image.setPixelColor(2, 3, QColor("white"))
    source = png_bytes(image)
    (root / "source.png").write_bytes(source)

    def rule(model):
        return {"model_id": model, "version": "1", "rule_reference": "fixture:declared-rule",
                "rule_recorded_at_utc": now.isoformat(), "effective_at_utc": effective.isoformat()}

    cases = [
        ("preservation", PRESERVATION, effective, "identity"),
        ("swap_before", SWAP, effective-timedelta(microseconds=1), "identity"),
        ("swap_at", SWAP, effective, "swap"),
        ("swap_after", SWAP, effective+timedelta(seconds=1), "swap"),
        ("reflect_at", TRANSFORMATION, effective, "reflect"),
    ]
    report = {"source_sha256": hashlib.sha256(source).hexdigest(), "cases": [], "rejections": []}
    for name, model, target, operation in cases:
        spec = {"model_id": PRESERVATION, "version": "1"} if model == PRESERVATION else rule(model)
        target_text = target.isoformat()
        output, evidence = create_pixel_projection(root / "store", "fixture", "source",
            target_text, source, now, now, spec)
        replay, replay_evidence = replay_pixel_projection(root / "store", "fixture", "source",
            target_text, source, now.isoformat(), evidence, spec)
        model_evidence = evidence["temporal_model"]
        expected_op = {"identity": "REUSE", "swap": "PLACE_REGION", "reflect": "REFLECT_X"}[operation]
        if (model_evidence["effective"]["model_id"] != model or model_evidence["execution"] != "EXECUTED"
                or model_evidence["target_utc"] != target_text
                or any(op["operation"] != expected_op for op in model_evidence["operations"])
                or len(model_evidence["operations"]) != 2):
            raise AssertionError(f"{name}: model provenance mismatch")
        expected = QImage(64, 64, QImage.Format_RGBA8888)
        for y in range(64):
            for x in range(64):
                sx = 63-x if operation == "reflect" else x
                sy = (y+32) % 64 if operation == "swap" else y
                expected.setPixelColor(x, y, image.pixelColor(sx, sy))
        actual = decode(output)
        mismatches = sum(actual.pixelColor(x, y) != expected.pixelColor(x, y)
                         for y in range(64) for x in range(64))
        if mismatches or output != replay or evidence != replay_evidence:
            raise AssertionError(f"{name}: pixel or replay mismatch")
        if canonical_png_hash(actual) != canonical_png_hash(expected):
            raise AssertionError(f"{name}: canonical PNG mismatch")
        if (canonical_png_hash(actual) == canonical_png_hash(image)) != (operation == "identity"):
            raise AssertionError(f"{name}: unexpected source equivalence")
        if (root / "source.png").read_bytes() != source:
            raise AssertionError("Source changed")
        expected_bytes = png_bytes(expected)
        (root / f"{name}.expected.png").write_bytes(expected_bytes)
        (root / f"{name}.actual.png").write_bytes(output)
        (root / f"{name}.manifest.json").write_text(json.dumps(evidence, indent=2), encoding="utf-8")
        report["cases"].append({"case": name, "model": model, "target_utc": target_text,
            "expected_operation": operation, "pixel_mismatches": mismatches,
            "source_pixels_equal": pixel_digest(actual) == pixel_digest(image),
            "actual_sha256": hashlib.sha256(output).hexdigest(),
            "expected_sha256": hashlib.sha256(expected_bytes).hexdigest(),
            "canonical_sha256": canonical_png_hash(actual),
            "source_canonical_sha256": canonical_png_hash(image),
            "region_mismatches": [sum(actual.pixelColor(x, y) != expected.pixelColor(x, y)
                for y in range(top, top+32) for x in range(left, left+32))
                for top in (0, 32) for left in (0, 32)],
            "pixel_sha256": pixel_digest(actual), "replay_identical": True,
            "pixel_state": evidence["temporal_model"]["pixel_state"],
            "region_states": evidence["temporal_model"]["region_states"]})
    for name, spec in [("unsupported", {"model_id": "UNKNOWN", "version": "1"}),
                       ("missing_model_id", {"version": "1"})]:
        try:
            create_pixel_projection(root / "store", "fixture", "source", effective.isoformat(),
                                    source, now, now, spec)
        except TemporalModelError as error:
            report["rejections"].append({"case": name, "state": error.state})
        else:
            raise AssertionError(f"{name}: invalid model accepted")
    (root / "comparison.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, help="Empty local evidence directory")
    args = parser.parse_args()
    result = verify(args.output)
    print(json.dumps({"cases": len(result["cases"]), "rejections": result["rejections"],
                      "status": "PASS", "output": args.output}, indent=2))
