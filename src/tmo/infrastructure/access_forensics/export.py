"""Sanitized derived exports. Immutable event history is never pruned."""
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import re
from uuid import UUID, uuid4

from .privacy import STAGES, ERRORS, origin_only, clean_evidence, clean_duration


def identifier(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def utc_text(value):
    try:
        parsed = datetime.fromisoformat(value)
        return parsed.astimezone(timezone.utc).isoformat() if parsed.utcoffset() is not None else None
    except (ValueError, TypeError, AttributeError):
        return None


def forensic_document(events, capture_id, session_id):
    capture_id, session_id = identifier(capture_id), identifier(session_id)
    if not capture_id or not session_id:
        raise ValueError("valid capture and diagnostic session IDs required")
    timeline = []
    truncated = False
    def member(value, choices, fallback=None):
        return value if isinstance(value, str) and value in choices else fallback
    for item in events:
        e = item.envelope
        p = e.payload
        if e.aggregate_id != capture_id or p.get("diagnostic_session_id") != session_id:
            continue
        if len(timeline) >= 1024:
            truncated = True
            break
        row = {"event_id": identifier(e.event_id), "timestamp_utc": utc_text(e.occurred_at_utc.isoformat())}
        if e.event_type == "DiagnosticEvidenceRecorded":
            row.update(stage=member(p.get("stage"), STAGES, "unknown"),
                       outcome=member(p.get("outcome"), {"SUCCESS", "FAILURE", "TIMEOUT", "PARTIAL", "NOT_OBSERVED", "NOT_SUPPORTED", "NOT_APPLICABLE"}, "NOT_OBSERVED"),
                       started_at_utc=utc_text(p.get("started_at_utc")), finished_at_utc=utc_text(p.get("finished_at_utc")),
                       duration_ms=clean_duration(p.get("duration_ms")),
                       error_class=member(p.get("error_class"), ERRORS),
                       evidence=clean_evidence(p.get("evidence") if isinstance(p.get("evidence"), dict) else {}))
        elif e.event_type == "AccessFailureFingerprintGenerated":
            digest = p.get("fingerprint")
            row["fingerprint"] = digest if isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest) else None
        elif e.event_type == "RootCauseAssessmentRecorded":
            row["confidence"] = member(p.get("confidence"), {"CONFIRMED", "INFERRED", "OBSERVED", "UNKNOWN", "NOT_OBSERVED"}, "UNKNOWN")
        elif e.event_type not in {"ForensicSessionStarted", "ForensicSessionCompleted"}:
            continue
        row["event_type"] = e.event_type
        timeline.append(row)
    return {"schema": "tmo.forensics.export.v1", "capture_id": capture_id, "diagnostic_session_id": session_id,
            "timeline": timeline, "truncated": truncated}


@dataclass(frozen=True)
class ExportRetention:
    max_age_days: int = 30
    max_exports: int = 100

    def __post_init__(self):
        if not 1 <= self.max_age_days <= 3650 or not 1 <= self.max_exports <= 10000:
            raise ValueError("invalid export retention bounds")


class ForensicExports:
    """Use a dedicated, operator-controlled local directory. Pruning is explicit."""
    def __init__(self, root, retention=ExportRetention()):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.retention = retention

    def export(self, events, capture_id, session_id, now):
        document = forensic_document(events, capture_id, session_id)
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("aware export timestamp required")
        export_id = str(uuid4())
        document.update(export_id=export_id, generated_at_utc=now.astimezone(timezone.utc).isoformat())
        data = json.dumps(document, indent=2, sort_keys=True, allow_nan=False)
        paths = [self.root / f"forensic-{export_id}.{ext}" for ext in ("json", "md")]
        contents = [data + "\n", "# TMO forensic report\n\n```json\n" + data + "\n```\n"]
        created = []
        try:
            for path, content in zip(paths, contents):
                with path.open("x", encoding="utf-8") as stream:
                    created.append(path)
                    stream.write(content)
        except Exception:
            for path in created:
                path.unlink(missing_ok=True)
            raise
        return tuple(paths)

    def prune(self, now):
        """Remove only recognized derived export pairs in the dedicated directory."""
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("aware retention timestamp required")
        candidates = []
        for path in self.root.glob("forensic-*.json"):
            match = re.fullmatch(r"forensic-([0-9a-f-]{36})\.json", path.name)
            if not match or path.is_symlink() or not path.is_file():
                continue
            sibling = path.with_suffix(".md")
            if sibling.is_symlink() or not sibling.is_file():
                continue
            try:
                if path.stat().st_size > 2 * 1024 * 1024:
                    continue
                doc = json.loads(path.read_text(encoding="utf-8"))
                stamp = datetime.fromisoformat(doc["generated_at_utc"])
                if (doc.get("schema") != "tmo.forensics.export.v1" or doc.get("export_id") != match[1]
                        or identifier(match[1]) != match[1] or stamp.utcoffset() is None):
                    continue
                if sibling.stat().st_size > 2 * 1024 * 1024 or not sibling.read_text(encoding="utf-8").startswith("# TMO forensic report\n"):
                    continue
                candidates.append((stamp, path, sibling))
            except (ValueError, KeyError, OSError, TypeError):
                continue
        candidates.sort(key=lambda item: item[0], reverse=True)
        removed = 0
        for index, (stamp, path, sibling) in enumerate(candidates):
            if index >= self.retention.max_exports or now - stamp > timedelta(days=self.retention.max_age_days):
                path.unlink()
                sibling.unlink()
                removed += 1
        return removed
