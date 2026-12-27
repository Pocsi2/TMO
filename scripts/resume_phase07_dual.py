"""Resume an existing dual plan without repeating any claimed capture."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
from uuid import UUID, uuid4
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope
from tmo.domain.temporal import CaptureWindow
from tmo.integration.phase07_dual import DualCaptureRequest, TARGET_URL
from tmo.integration.phase07_recovery import inspect_dual_recovery
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.infrastructure.media_store import MediaStore
from tmo.infrastructure.observation_providers.artifacts import ProviderArtifactStore
from tmo.infrastructure.observation_providers.browser import BrowserObservationProvider
from tmo.domain.provider_contracts import ProviderRequest, ObservationType
from tmo.application.reconciliation import ReconciliationService
from scripts.run_phase07_dual import project_policy

async def resume(root, *, clock=None, provider_factory=BrowserObservationProvider):
    if not (root / "tmo.sqlite3").is_file():
        raise ValueError("existing database required")
    plan = json.loads((root / "report.json").read_text(encoding="utf-8"))
    clock = clock or SystemPhysicalClock()
    store = SQLiteEventStore(root / "tmo.sqlite3", clock=clock)
    artifacts = ProviderArtifactStore(root / "artifacts")
    requests = []
    for item in plan["captures"]:
        p = store.get_projection_for_request(item["capture_id"])
        if (not p or p.projection_id != UUID(item["projection_id"]) or p.logical_digest != item["projection_digest"]
            or p.temporal_anchor_utc.isoformat() != plan["anchor_utc"]
            or p.target_utc.isoformat() != item["target_utc"] or p.original_url != TARGET_URL):
            raise ValueError("immutable projection mismatch")
        requests.append(DualCaptureRequest(p.request_id, p.original_url, p.temporal_anchor_utc,
            p.target_utc, CaptureWindow(p.window_start_utc, p.window_end_utc)))
    if (len(requests) != 2 or len({r.request_id for r in requests}) != 2
        or [(r.target_utc-r.accepted_at_utc).total_seconds() for r in requests] != [150,210]):
        raise ValueError("invalid dual plan")
    provider = provider_factory(store, MediaStore(root / "media"), project_policy, artifacts, clock=clock)
    def record_unresolved(request, disposition):
        cid = str(request.request_id)
        key = f"phase07-recovery:{disposition}"
        existing = [e.envelope for e in store.list_events() if e.envelope.aggregate_id == cid]
        if not any(e.idempotency_key == key for e in existing):
            store.append(EventEnvelope(uuid4(), "DualCaptureRecoveryUnresolved", cid, 1, clock.now_utc(),
                {"disposition": disposition, "target_utc": request.target_utc.isoformat()}, cid,
                idempotency_key=key))
    results = []
    for request in requests:
        state = inspect_dual_recovery(store, clock, [request], artifacts)[0]
        if state["disposition"] == "UNCLAIMED":
            while (delay := (request.target_utc-clock.now_utc()).total_seconds()) > 0:
                await asyncio.sleep(min(delay, 1))
            if not request.window.contains(clock.now_utc()):
                state["disposition"] = "MISSED"
            else:
                evidence = await provider.observe(ProviderRequest(str(request.request_id), request.original_url,
                    request.target_utc, ObservationType.BROWSER_SCREENSHOT))
                state["disposition"] = "COMPLETED"
                state["sha256"] = evidence.artifact_sha256
        if state["disposition"] == "COMPLETED":
            record = ReconciliationService(store, clock=clock, artifact_store=artifacts).reconcile(
                str(request.request_id), required_type=ObservationType.BROWSER_SCREENSHOT)
            state["reconciliation"] = record.outcome
            if record.outcome not in {"RECONCILED", "RECONCILED_WITH_DIFFERENCES"}:
                state["disposition"] = "RECONCILIATION_UNRESOLVED"
        if state["disposition"] != "COMPLETED":
            record_unresolved(request, state["disposition"])
        results.append(state)
    return results

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    results = asyncio.run(resume(args.directory))
    print(json.dumps(results, indent=2))
    raise SystemExit(0 if all(r["disposition"] == "COMPLETED" for r in results) else 1)
