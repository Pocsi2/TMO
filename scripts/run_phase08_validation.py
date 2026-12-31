"""Execute a single Phase 8 short-horizon validation into a new local evidence directory."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from uuid import uuid4
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tmo.integration.phase08_validation import plan_short_validation, TARGET_URL
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.provider_contracts import AuthorizationCheck, AuthorizationState, ProviderRequest, ObservationType
from tmo.domain.events import EventEnvelope
from tmo.application.projection_service import ProjectionService
from tmo.application.reconciliation import ReconciliationService
from tmo.application.history_reader import HistoryReader
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.browser import BrowserObservationProvider

def project_policy(url, kind):
    # Project Owner's ordinary-public-capture policy, scoped to this run.
    if kind == ObservationType.BROWSER_SCREENSHOT and url in {TARGET_URL, "https://httpbin.org/"}:
        return AuthorizationCheck(AuthorizationState.VERIFIED, "project-owner:ordinary-public-capture")
    return AuthorizationCheck(AuthorizationState.UNKNOWN)

async def run(directory):
    directory.mkdir(parents=True, exist_ok=False)
    clock = SystemPhysicalClock()
    store = SQLiteEventStore(directory / "tmo.sqlite3", clock=clock)
    artifacts = ProviderArtifactStore(directory / "artifacts")
    provider = BrowserObservationProvider(store, MediaStore(directory / "media"), project_policy, artifacts, clock=clock)
    requests = plan_short_validation(clock)
    group = str(uuid4())
    projections = [ProjectionService(store, clock=clock).commit_request(r, evidence_references=("phase08:"+group,)) for r in requests]
    report = {"group_id": group, "anchor_utc": requests[0].accepted_at_utc.isoformat(),
              "captures": [{"capture_id": str(r.request_id), "target_utc": r.target_utc.isoformat(),
                            "projection_id": str(p.projection.projection_id), "projection_digest": p.projection.logical_digest}
                           for r,p in zip(requests, projections)]}
    def save():
        temp = directory / "report.tmp"
        temp.write_text(json.dumps(report, indent=2), encoding="utf-8")
        temp.replace(directory / "report.json")
    save()
    async def capture(r, item):
        while (remaining := (r.target_utc-clock.now_utc()).total_seconds()) > 0:
            await asyncio.sleep(min(remaining, 1))
        try:
            evidence = await provider.observe(ProviderRequest(str(r.request_id), r.original_url, r.target_utc,
                                                              ObservationType.BROWSER_SCREENSHOT))
            item.update(status="PASS", observed_at_utc=evidence.observed_at_utc.isoformat(),
                        sha256=evidence.artifact_sha256, provenance_reference=evidence.provenance_reference,
                        artifact_reference=evidence.artifact_reference)
        except Exception as error:
            item.update(status="FAIL", error=type(error).__name__, detail=str(error)[:500])
        save()
    await asyncio.gather(*(capture(r,item) for r,item in zip(requests, report["captures"])))
    for r,item in zip(requests, report["captures"]):
        if item["status"] == "PASS":
            result = ReconciliationService(store, clock=clock, artifact_store=artifacts).reconcile(
                str(r.request_id), required_type=ObservationType.BROWSER_SCREENSHOT)
            item["reconciliation"] = result.outcome
    reopened = SQLiteEventStore(directory / "tmo.sqlite3", clock=clock)
    for r,item in zip(requests, report["captures"]):
        item["replay_event_count"] = len(HistoryReader(reopened).replay(str(r.request_id)))
        item["target_preserved"] = reopened.get_projection_for_request(str(r.request_id)).target_utc == r.target_utc
    save()
    print(json.dumps(report, indent=2), flush=True)
    return 0 if all(i["status"] == "PASS" and i.get("reconciliation") in {"RECONCILED","RECONCILED_WITH_DIFFERENCES"} for i in report["captures"]) else 1

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--execute", action="store_true", required=True)
    args = parser.parse_args()
    raise SystemExit(asyncio.run(run(args.output)))
