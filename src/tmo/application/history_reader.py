"""Read-only event history views. No observation providers are invoked."""
from tmo.domain.temporal import require_aware_utc


class HistoryReader:
    def __init__(self, store):
        self.store = store

    def replay(self, capture_id):
        return self.store.list_events(aggregate_id=capture_id)

    def seek(self, capture_id, recorded_at_utc):
        cutoff = require_aware_utc(recorded_at_utc, "recorded_at_utc")
        return self.store.list_events(aggregate_id=capture_id, recorded_at_cutoff=cutoff)
