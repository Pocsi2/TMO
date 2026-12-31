"""Opt-in real-clock timing probe using an isolated loopback browser fixture."""
from datetime import datetime, timedelta
import json
import sys
import time
from pathlib import Path

from tests.integration.test_temporal_projection import TemporalProjectionTests
from tmo.application.v5_pipeline import CapturePipeline
from tmo.application.v5_observation import ObservationService
from tmo.domain.clocks import SystemPhysicalClock


def main(output):
    fixture = TemporalProjectionTests("test_reconcile_compares_real_browser_resource_versions")
    fixture.setUp()
    try:
        clock = SystemPhysicalClock()
        pipeline = CapturePipeline(fixture.pipeline.store, fixture.root, clock)
        target = clock.now_utc() + timedelta(seconds=20)
        cid = pipeline.submit(fixture.url, target, authorize_observation=True,
                              request_reconstruction=False)
        service = ObservationService(pipeline)
        deadline = time.monotonic() + 50
        while time.monotonic() < deadline:
            pipeline.poll_schedule()
            if service.latest(cid, "V5CaptureDue"):
                service.dispatch(cid)
                break
            time.sleep(.1)
        events = pipeline.events(cid)
        completed = service.latest(cid, "V5ObservationCompleted")
        if not completed:
            raise RuntimeError("Observation not completed: " + str([e.event_type for e in events]))
        request = events[0].payload
        observation = service.latest(cid, "V5ObservedArtifactVerified").payload
        actual = datetime.fromisoformat(observation["captured_at_utc"])
        filename = observation["filename"]
        image = (pipeline.folder(cid, datetime.fromisoformat(request["requested_at_utc"])) / filename).read_bytes()
        import hashlib
        from tmo.infrastructure.v5_snapshots import inspect_png
        assert hashlib.sha256(image).hexdigest() == observation["sha256"]
        start = datetime.fromisoformat(request["window_start_utc"])
        end = datetime.fromisoformat(request["window_end_utc"])
        assert start <= actual <= end, (start, actual, end)
        result = {"status": "PASS", "clock": "SystemPhysicalClock", "source": "isolated loopback fixture",
                  "capture_id": cid, "target_utc": target.isoformat(),
                  "window_start_utc": start.isoformat(), "window_end_utc": end.isoformat(),
                  "captured_at_utc": actual.isoformat(), "deviation_seconds": (actual-target).total_seconds(),
                  "sha256": observation["sha256"], "dimensions": inspect_png(image),
                  "events": [e.event_type for e in events]}
        Path(output).write_text(json.dumps(result, indent=2), encoding="utf-8")
        print(json.dumps(result))
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    main(sys.argv[1])
