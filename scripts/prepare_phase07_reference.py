"""Offline Phase 7 preflight and projection planning. No browser or network execution."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tmo.application.projection_service import ProjectionService
from tmo.domain.clocks import SystemPhysicalClock
from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
from tmo.integration.phase07 import plan_requests, preflight


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan-local", type=Path, help="New local directory for projection-only evidence")
    args = parser.parse_args()
    gate = preflight(ROOT / "config/phase07_time_reference.json")
    if args.plan_local is None:
        print(json.dumps(gate, indent=2))
        return 2 if gate["status"] == "BLOCKED" else 0
    # Refuse existing directories so historical evidence cannot be overwritten.
    args.plan_local.mkdir(parents=True, exist_ok=False)
    clock = SystemPhysicalClock()
    requests = plan_requests(clock)
    store = SQLiteEventStore(args.plan_local / "tmo.sqlite3", clock=clock)
    service = ProjectionService(store, clock=clock)
    results = [service.commit_request(request, evidence_references=("phase07:projection-only",))
               for request in requests]
    report = {"kind": "PROJECTION_ONLY", "live_execution": "NOT_RUN", "gate": gate,
              "anchor_utc": requests[0].accepted_at_utc.isoformat(),
              "projections": [{"request_id": str(r.request_id), "projection_id": str(p.projection.projection_id),
                               "target_utc": r.target_utc.isoformat(), "digest": p.projection.logical_digest}
                              for r, p in zip(requests, results)]}
    (args.plan_local / "plan.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
