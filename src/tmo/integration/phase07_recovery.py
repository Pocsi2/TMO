"""Inspect a dual run after restart without initiating browser execution."""
from tmo.infrastructure.capture_fence import CaptureFence
from tmo.application.history_reader import HistoryReader

def inspect_dual_recovery(store, clock, requests, artifacts):
    fence = CaptureFence(store, clock)
    result = []
    for request in requests:
        capture_id = str(request.request_id)
        projection = store.get_projection_for_request(capture_id)
        if projection is None or projection.target_utc != request.target_utc:
            raise ValueError("persisted target does not match")
        state = fence.inspect(capture_id)
        item = {"capture_id": capture_id, "target_utc": projection.target_utc.isoformat(),
                "fence": state, "event_count": len(HistoryReader(store).replay(capture_id))}
        if state["staged"]:
            item["verified_manifest"] = fence.recover_media(capture_id, artifacts)
        # An unclaimed future capture can be scheduled by an explicit scheduler.
        # All other states must be handled without repeating physical execution.
        item["disposition"] = "UNCLAIMED" if state["state"] == "UNCLAIMED" else (
            "COMPLETED" if state["state"] == "COMPLETED" else "EXECUTION_UNCERTAIN")
        result.append(item)
    return result
