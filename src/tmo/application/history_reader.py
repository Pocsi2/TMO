"""Read-only event history views. No observation providers are invoked."""
from tmo.domain.temporal import require_aware_utc


class HistoryReader:
    def __init__(self, store):
        self.store = store

    def replay(self, capture_id):
        return tuple(event for event in self.store.list_events()
                     if event.envelope.aggregate_id == capture_id)

    def seek(self, capture_id, recorded_at_utc):
        cutoff = require_aware_utc(recorded_at_utc, "recorded_at_utc")
        return tuple(event for event in self.replay(capture_id) if event.recorded_at_utc <= cutoff)
