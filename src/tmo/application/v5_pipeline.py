"""Durable v5 capture requests and reconstruction job transitions."""
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID, uuid4
from threading import RLock

from tmo.domain.clocks import SystemPhysicalClock
from tmo.domain.events import EventEnvelope, EventWrite
from tmo.domain.temporal import require_aware_utc, WINDOW_BEFORE, WINDOW_AFTER
from tmo.infrastructure.sqlite_event_store import IdempotencyConflict


class CapturePipeline:
    def __init__(self, store, root, clock=None):
        self.store = store
        self.root = Path(root).resolve()
        self.clock = clock or SystemPhysicalClock()
        self.metadata_lock = RLock()

    def events(self, capture_id=None):
        return tuple(e.envelope for e in self.store.list_events()
                     if e.envelope.event_type.startswith("V5")
                     and (capture_id is None or e.envelope.aggregate_id == str(capture_id)))

    def folder(self, capture_id, requested_at):
        capture_id = UUID(str(capture_id))
        requested_at = require_aware_utc(requested_at, "requested_at")
        from tmo.infrastructure.v5_snapshots import safe_path
        return safe_path(self.root, Path("captures") / requested_at.strftime("%Y/%m/%d") / str(capture_id))

    def submit(self, url, target, capture_id=None, *, authorize_observation=False):
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError("Enter an HTTP(S) URL without credentials, query or fragment")
        cid = str(UUID(str(capture_id))) if capture_id else str(uuid4())
        existing = self.events(cid)
        if existing:
            p = existing[0].payload
            if (p["url"] != url or p["target_utc"] != require_aware_utc(target, "target").isoformat()
                    or p.get("observation_authorized", False) != authorize_observation):
                raise IdempotencyConflict("Capture identity already belongs to a different request")
            self.materialize(cid)
            return cid
        now = require_aware_utc(self.clock.now_utc(), "now")
        utc = require_aware_utc(target, "target")
        if not timedelta(0) <= utc - now <= timedelta(days=7):
            raise ValueError("Target must be between now and seven days from now")
        payload = dict(url=url, requested_at_utc=now.isoformat(), target_utc=utc.isoformat(),
                       submitted_target=target.isoformat(), observation_authorized=bool(authorize_observation),
                       window_start_utc=(utc-WINDOW_BEFORE).isoformat(),
                       window_end_utc=(utc+WINDOW_AFTER).isoformat())
        first = EventEnvelope(uuid4(), "V5CaptureRequested", cid, 1, now, payload, cid,
                              idempotency_key="v5:request")
        second = EventEnvelope(uuid4(), "V5CaptureScheduled", cid, 1, now,
                               {"target_utc": utc.isoformat()}, cid, first.event_id, "v5:scheduled")
        third = EventEnvelope(uuid4(), "V5ReconstructionRequested", cid, 1, now,
                              {"job_key": cid+":reconstruction:1", "attempt": 0}, cid,
                              first.event_id, "v5:reconstruction:1")
        try:
            self.store.append_many(tuple(EventWrite(e) for e in (first, second, third)))
        except IdempotencyConflict:
            # Concurrent submission must match the committed request.
            return self.submit(url, target, cid, authorize_observation=authorize_observation)
        self.materialize(cid)
        return cid

    def materialize(self, cid):
        with self.metadata_lock:
            return self._materialize(cid)

    def _materialize(self, cid):
        events = self.events(cid)
        if not events:
            raise ValueError("Unknown capture")
        p = dict(events[0].payload)
        folder = self.folder(cid, datetime.fromisoformat(p["requested_at_utc"]))
        folder.mkdir(parents=True, exist_ok=True)
        from tmo.infrastructure.v5_workspace import publish_metadata
        publish_metadata(folder / "request.json", {"capture_id": str(cid), **p})
        publish_metadata(folder / "manifest.json", {
            "capture_id": str(cid), "request": p,
            "reconstruction": self.state(cid),
            "artifacts": {e.payload["filename"]: dict(e.payload) for e in events
                          if e.event_type in {"V5ArtifactVerified", "V5ObservedArtifactVerified",
                                              "V5ReconciledArtifactVerified"}},
            "observation": next((e.event_type for e in reversed(events) if e.event_type in {
                "V5CaptureDue", "V5CaptureMissed", "V5CaptureClaimed", "V5CaptureStarted",
                "V5ObservationCompleted", "V5ObservationFailed", "V5ObservationUncertain",
                "V5ObservationBlocked"}), "SCHEDULED"),
            "reconciliation": next((e.event_type for e in reversed(events)
                if e.event_type in {"V5Reconciled", "V5ObservedOnly", "V5ReconciliationFailed"}), "PENDING"),
            "events": [str(e.event_id) for e in events],
        })
        return folder

    def state(self, cid):
        events = self.events(cid)
        states = {"V5ReconstructionRequested": "REQUESTED", "V5ReconstructionResolving": "RESOLVING",
                  "V5ReconstructionBlocked": "BLOCKED", "V5ReconstructionFailed": "FAILED",
                  "V5ReconstructionRetryScheduled": "RETRY_WAIT",
                  "V5ReconstructionRendering": "RENDERING", "V5ReconstructionVerifying": "VERIFYING",
                  "V5ReconstructionCompleted": "RECONSTRUCTED"}
        return next((states[e.event_type] for e in reversed(events) if e.event_type in states), "UNKNOWN")

    def transition(self, cid, kind, payload=None):
        events = self.events(cid)
        if not events:
            raise ValueError("Unknown capture")
        allowed = {"REQUESTED": {"Resolving"}, "RETRY_WAIT": {"Resolving"},
                   "RESOLVING": {"Blocked", "Failed", "RetryScheduled", "Rendering"},
                   "RENDERING": {"Verifying", "Failed", "RetryScheduled"},
                   "VERIFYING": {"Failed", "RetryScheduled"}}
        if kind not in allowed.get(self.state(cid), set()):
            raise ValueError("Invalid reconstruction transition")
        events = self.job_events(cid)
        previous = events[-1]
        generation = self.generation(cid)
        attempts = sum(e.event_type == "V5ReconstructionResolving" for e in events)
        attempt = attempts + (kind == "Resolving")
        if kind == "Resolving":
            if attempt > 3 or not self.ready(cid):
                raise ValueError("Reconstruction attempt is not eligible")
        event = EventEnvelope(uuid4(), "V5Reconstruction"+kind, str(cid), 1,
                              self.clock.now_utc(), {**(payload or {}), "attempt": attempt, "generation": generation}, str(cid), previous.event_id,
                              f"v5:reconstruction:{generation}:{kind}:{attempt}")
        self.store.append(event)
        self.materialize(cid)

    def job_events(self, cid):
        events = self.events(cid)
        start = max(i for i, e in enumerate(events) if e.event_type == "V5ReconstructionRequested")
        return tuple(e for e in events[start:]
                     if e.event_type.startswith(("V5Reconstruction", "V5Artifact")))

    def generation(self, cid):
        return sum(e.event_type == "V5ReconstructionRequested" for e in self.events(cid))

    def revalidate(self, cid):
        if self.state(cid) != "BLOCKED":
            raise ValueError("Only blocked reconstruction can be revalidated")
        events = self.events(cid)
        generation = self.generation(cid) + 1
        event = EventEnvelope(uuid4(), "V5ReconstructionRequested", str(cid), 1, self.clock.now_utc(),
                              {"job_key": f"{cid}:reconstruction:{generation}", "attempt": 0,
                               "generation": generation}, str(cid), self.job_events(cid)[-1].event_id,
                              f"v5:reconstruction:{generation}")
        self.store.append(event)
        self.materialize(cid)

    def complete(self, cid, manifest):
        if self.state(cid) not in {"VERIFYING", "RENDERING", "RESOLVING"}:
            raise ValueError("No active reconstruction claim")
        events = self.events(cid)
        generation = self.generation(cid)
        previous = self.job_events(cid)[-1].event_id
        writes = []
        for kind, payload in (("V5ArtifactWritten", manifest), ("V5ArtifactVerified", manifest),
                              ("V5ReconstructionCompleted", {"reconstructed_at_utc": manifest["reconstructed_at_utc"]})):
            event = EventEnvelope(uuid4(), kind, str(cid), 1, self.clock.now_utc(), payload, str(cid),
                                  previous, f"v5:reconstruction:{generation}:{kind}")
            writes.append(EventWrite(event))
            previous = event.event_id
        self.store.append_many(writes)
        self.materialize(cid)

    def ready(self, cid):
        events = self.events(cid)
        state = self.state(cid)
        if state == "REQUESTED":
            return True
        if state != "RETRY_WAIT":
            return False
        last = next(e for e in reversed(events) if e.event_type == "V5ReconstructionRetryScheduled")
        return self.clock.now_utc() >= datetime.fromisoformat(last.payload["eligible_at_utc"])

    def retry_or_fail(self, cid, reason):
        attempts = sum(e.event_type == "V5ReconstructionResolving" for e in self.job_events(cid))
        if attempts >= 3:
            self.transition(cid, "Failed", {"reason": reason})
        else:
            delay = (1, 4)[max(0, attempts-1)]
            self.transition(cid, "RetryScheduled", {
                "reason": reason, "eligible_at_utc": (self.clock.now_utc()+timedelta(seconds=delay)).isoformat()})

    def recover(self, skip=()):
        ids = [e.aggregate_id for e in self.events() if e.event_type == "V5CaptureRequested"]
        for cid in ids:
            if cid in skip:
                continue
            if self.state(cid) in {"RESOLVING", "RENDERING", "VERIFYING"}:
                self.retry_or_fail(cid, "Interrupted reconstruction")
            self.materialize(cid)
        return ids

    def poll_schedule(self):
        """Persist due/missed decisions; physical dispatch is connected in Phase 4."""
        from types import SimpleNamespace
        from tmo.application.scheduler import TemporalScheduler, ScheduleDecision
        from tmo.domain.temporal import CaptureWindow
        events = self.events()
        for requested in (e for e in events if e.event_type == "V5CaptureRequested"):
            cid = requested.aggregate_id
            history = [e for e in events if e.aggregate_id == cid]
            if any(e.event_type in {"V5CaptureMissed", "V5CaptureClaimed", "V5ObservationBlocked",
                    "V5ObservationCompleted", "V5ObservationFailed", "V5ObservationUncertain"} for e in history):
                continue
            p = requested.payload
            window = CaptureWindow(datetime.fromisoformat(p["window_start_utc"]),
                                   datetime.fromisoformat(p["window_end_utc"]))
            decision = TemporalScheduler(self.clock).evaluate(
                SimpleNamespace(request_id=cid, window=window))
            if decision.decision == ScheduleDecision.WAIT:
                continue
            if decision.decision == ScheduleDecision.DUE and decision.checked_at_utc < datetime.fromisoformat(p["target_utc"]):
                continue
            kind = "V5CaptureDue" if decision.decision == ScheduleDecision.DUE else "V5CaptureMissed"
            if any(e.event_type == kind for e in history):
                continue
            event = EventEnvelope(uuid4(), kind, cid, 1, decision.checked_at_utc,
                                  {"target_utc": p["target_utc"]}, cid,
                                  requested.event_id, "v5:schedule:"+kind)
            self.store.append(event)
            self.materialize(cid)
