"""Explicit live Time.is integration run; intentionally excluded from fast tests/CI."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import platform
import re
import sqlite3
import sys
import time
from unittest.mock import patch
from pathlib import Path
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from tmo.application.capture import CaptureWorker, FactualCaptureWorkflow, PlaywrightCapture
from tmo.application.projection_service import ProjectionService
from tmo.application.reconciliation import ReconciliationService
from tmo.domain.clocks import PhysicalClock, SystemPhysicalClock
from tmo.domain.temporal import CaptureWindow, require_aware_utc
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore


TARGET_URL = "https://time.is/es/"
REPORT_DIR = ROOT / "docs" / "phase-gates"


@dataclass(frozen=True)
class LiveIntegrationRequest:
    """Coordinates for the two explicitly specified live test captures."""
    request_id: UUID
    original_url: str
    accepted_at_utc: datetime
    target_utc: datetime
    window: CaptureWindow


def _live_request(t0: datetime, target: datetime) -> LiveIntegrationRequest:
    t0 = require_aware_utc(t0, "t0")
    target = require_aware_utc(target, "target")
    if target - t0 not in (timedelta(seconds=150), timedelta(seconds=210)):
        raise ValueError("unsupported live integration target")
    return LiveIntegrationRequest(uuid4(), TARGET_URL, t0, target,
                                  CaptureWindow(target - timedelta(seconds=10), target + timedelta(seconds=30)))


def _wait_until(target: datetime, clock: PhysicalClock) -> None:
    while True:
        remaining = (target - clock.now_utc()).total_seconds()
        if remaining <= 0:
            return
        time.sleep(min(1.0, remaining))


def _time_candidates(text: str) -> list[str]:
    return list(dict.fromkeys(re.findall(r"(?<!\d)(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?(?!\d)", text)))


async def _run() -> dict[str, object]:
    raise RuntimeError("Time.is live integration is retired. See ADR_PHASE_07_TIME_REFERENCE.md.")
    run_id = str(uuid4())
    run_root = ROOT / "work" / f"time-is-live-{run_id}"
    run_root.mkdir(parents=True, exist_ok=False)
    database_path = run_root / "tmo.sqlite3"
    media_root = run_root / "media"
    clock = SystemPhysicalClock()
    t0 = clock.now_utc()
    targets = (t0 + timedelta(seconds=150), t0 + timedelta(seconds=210))
    store = SQLiteEventStore(database_path, clock=clock)
    projections: list[dict[str, str]] = []
    requests: list[LiveIntegrationRequest] = []
    visible_observations: dict[str, dict[str, object]] = {}
    errors: list[dict[str, str]] = []
    captures: list[dict[str, object]] = []
    reconciliations: list[dict[str, object]] = []
    browser_launches: list[str] = []
    projection_launch_attempts: list[str] = []

    async def forbidden_projection_launch(*args, **kwargs):
        projection_launch_attempts.append("launch attempted")
        raise RuntimeError("browser launch during projection is forbidden")

    projection_service = ProjectionService(store, clock=clock)
    for index, target in enumerate(targets, start=1):
        request = _live_request(t0, target)
        with patch("playwright.async_api.BrowserType.launch", new=forbidden_projection_launch):
            result = projection_service.commit_request(request)
        requests.append(request)
        projections.append({
            "label": f"capture_{index}",
            "request_id": str(request.request_id),
            "projection_id": str(result.projection.projection_id),
            "target_utc": target.isoformat(),
            "window_start_utc": request.window.start_utc.isoformat(),
            "window_end_utc": request.window.end_utc.isoformat(),
            "state": "PROJECTED",
        })

    events_after_projection = store.list_events()
    projection_events = [event for event in events_after_projection if event.envelope.event_type == "ProjectionGenerated"]
    pre_capture_started = [event for event in events_after_projection if event.envelope.event_type == "CaptureStarted"]
    no_browser_during_projection = (len(projection_events) == 2 and len(pre_capture_started) == 0
                                    and not projection_launch_attempts)

    def observe_visible_page(url: str, text: str, observed_at: datetime) -> None:
        visible_observations[active_request_id[0]] = {
            "observed_at_utc": observed_at.isoformat(),
            "final_url": url,
            "displayed_time_candidates": _time_candidates(text),
            "source": "visible body text; separate from local capture timestamp",
        }

    active_request_id = [""]
    capture_service = PlaywrightCapture(
        MediaStore(media_root), timeout_ms=20_000, visible_page_observer=observe_visible_page,
        browser_launched=lambda instant: browser_launches.append(instant.isoformat()),
    )
    workflow = FactualCaptureWorkflow(CaptureWorker(capture_service), store, clock=clock)

    for index, request in enumerate(requests, start=1):
        attempt_id = str(uuid4())
        active_request_id[0] = str(request.request_id)
        _wait_until(request.target_utc, clock)
        try:
            observation = await workflow.capture_when_due(str(request.request_id), attempt_id)
            if observation is None:
                raise RuntimeError("capture window was missed; no factual observation was produced")
            artifact_path = Path(observation.media_path)
            actual_hash = hashlib.sha256(artifact_path.read_bytes()).hexdigest()
            captures.append({
                "label": f"capture_{index}",
                "request_id": str(request.request_id),
                "attempt_id": attempt_id,
                "browser_outcome": "PASS",
                "actual_capture_utc": observation.captured_at_utc.isoformat(),
                "temporal_deviation_seconds": (observation.captured_at_utc - request.target_utc).total_seconds(),
                "original_url": observation.original_url,
                "final_url": observation.final_url,
                "browser_version": observation.browser_version,
                "screenshot_path": str(artifact_path),
                "screenshot_bytes": observation.byte_size,
                "sha256": observation.sha256,
                "sha256_readback": actual_hash,
                "storage_verified": observation.byte_size == artifact_path.stat().st_size and actual_hash == observation.sha256,
                "visible_page_time": visible_observations.get(str(request.request_id), {
                    "source": "visible page text unavailable",
                    "displayed_time_candidates": [],
                }),
            })
        except Exception as error:  # evidence must preserve an actual external failure
            errors.append({"request_id": str(request.request_id), "error_type": type(error).__name__, "message": str(error)})
            captures.append({
                "label": f"capture_{index}",
                "request_id": str(request.request_id),
                "attempt_id": attempt_id,
                "browser_outcome": "FAIL",
                "error_type": type(error).__name__,
                "error_message": str(error),
            })

    for request in requests:
        try:
            result = ReconciliationService(store, clock=clock).reconcile(str(request.request_id))
            reconciliations.append({
                "request_id": str(request.request_id),
                "reconciliation_id": str(result.reconciliation_id),
                "outcome": result.outcome,
                "temporal_deviation_seconds": result.temporal_deviation_seconds,
                "findings": list(result.findings),
            })
        except Exception as error:
            errors.append({"request_id": str(request.request_id), "error_type": type(error).__name__, "message": str(error)})

    store = SQLiteEventStore(database_path, clock=clock)
    recovery = {
        "database_reopened": True,
        "projection_count": sum(store.get_projection_for_request(str(request.request_id)) is not None for request in requests),
        "observation_count": sum(store.get_observation(str(item.get("request_id")), str(item.get("attempt_id"))) is not None
                                  for item in captures if item.get("browser_outcome") == "PASS"),
        "reconciliation_count": sum(bool(store.list_reconciliations(str(request.request_id))) for request in requests),
        "duplicate_capture_count": sum(
            max(0, sum(1 for event in store.list_events()
                       if event.envelope.aggregate_id == str(request.request_id)
                       and event.envelope.event_type == "CaptureCompleted") - 1)
            for request in requests
        ),
    }
    launch_count_before_recovery = len(browser_launches)
    recovered_ids = []
    recovered_workflow = FactualCaptureWorkflow(CaptureWorker(capture_service), store, clock=clock)
    for item in captures:
        if item.get("browser_outcome") == "PASS":
            recovered = await recovered_workflow.capture_when_due(str(item["request_id"]), str(uuid4()))
            recovered_ids.append(str(recovered.observation_id) if recovered else None)
    recovery["recovered_observation_ids"] = recovered_ids
    recovery["additional_browser_launches"] = len(browser_launches) - launch_count_before_recovery
    recovery["status"] = "PASS" if recovery["projection_count"] == 2 and recovery["observation_count"] == 2 and recovery["reconciliation_count"] == 2 and recovery["duplicate_capture_count"] == 0 and len(recovered_ids) == 2 and recovery["additional_browser_launches"] == 0 else "FAIL"
    captures_ok = len(captures) == 2 and all(item.get("browser_outcome") == "PASS" and item.get("storage_verified") is True for item in captures)
    recon_ok = len(reconciliations) == 2 and all(item.get("outcome") in {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"} for item in reconciliations)
    status = "PASS" if no_browser_during_projection and captures_ok and recon_ok and recovery["status"] == "PASS" and not errors else ("BLOCKED" if errors and any("browser" in item["message"].lower() or "network" in item["message"].lower() or "dns" in item["message"].lower() for item in errors) else "FAIL")
    return {
        "run_id": "TIME_IS_RECONCILIATION_E2E",
        "execution_id": run_id,
        "status": status,
        "started_at_utc": t0.isoformat(),
        "finished_at_utc": clock.now_utc().isoformat(),
        "command": "python scripts/run_time_is_reconciliation_e2e.py",
        "kind": "explicit live external website integration; excluded from normal unit/integration suite and CI",
        "target_url": TARGET_URL,
        "t0_utc": t0.isoformat(),
        "anchors_are_same_physical_t0": True,
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "sqlite_version": sqlite3.sqlite_version,
        "database_path": str(database_path),
        "projections": projections,
        "no_browser_during_projection": no_browser_during_projection,
        "projection_launch_attempts": projection_launch_attempts,
        "browser_launch_utc": browser_launches,
        "captures": captures,
        "reconciliations": reconciliations,
        "restart_recovery": recovery,
        "errors": errors,
        "external_network": "USED — explicit request to https://time.is/es/",
        "screenshots_are_local_uncommitted_artifacts": True,
    }


def main() -> int:
    report = asyncio.run(_run())
    report_path = REPORT_DIR / f"PHASE_07_TIME_IS_LIVE_{report['execution_id']}.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
