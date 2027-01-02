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
        records = (self.store.list_events() if capture_id is None else
                   self.store.list_events(aggregate_id=str(capture_id)))
        return tuple(e.envelope for e in records if e.envelope.event_type.startswith("V5"))

    def scene_authority(self, cid):
        """Bind scene rules to the immutable request's actual store recording time."""
        records = self.store.list_events(aggregate_id=str(cid))
        matches = [r for r in records if r.envelope.event_type == "V5CaptureRequested"]
        if len(matches) != 1 or matches[0].envelope.payload.get("temporal_model", {}).get("model_id") != "CAUSAL_SCENE_MODEL":
            raise ValueError("Missing or ambiguous scene request authority")
        return {"event_id": str(matches[0].envelope.event_id),
                "recorded_at_utc": matches[0].recorded_at_utc.isoformat()}

    def register_scene_rule(self, scene_id, rule, revision):
        """Append an explicit rule revision. The store, not the caller, records knowledge time."""
        from tmo.application.scene_evolution import validate_scene_spec, revision_id
        if not isinstance(scene_id, str) or not scene_id.strip() or len(scene_id) > 128:
            raise ValueError("Invalid scene ID")
        if type(revision) is not int or revision < 1:
            raise ValueError("Invalid rule revision")
        if not isinstance(rule, dict) or not isinstance(rule.get("element_id"), str):
            raise ValueError("Invalid rule")
        refs = sorted((set(rule.get("depends_on", [])) | ({rule["trigger"]} if rule.get("trigger") else set()))
                      - {rule.get("id")})
        validate_scene_spec({"model_id": "CAUSAL_SCENE_MODEL", "version": "1", "scene_id": scene_id,
            "elements": [{"id": rule["element_id"], "source_index": 0}], "rules": [rule],
            "rule_refs": refs, "allow_partial": True})
        aggregate = "scene-rules:" + scene_id
        key = "scene-rule:" + revision_id({"id": rule["id"], "revision": revision})
        payload = {"scene_id": scene_id, "revision": revision, "rule": rule}
        event = EventEnvelope(uuid4(), "V5SceneRuleRegistered", aggregate, 1, self.clock.now_utc(),
                              payload, aggregate, idempotency_key=key)
        def existing():
            for stored in self.store.list_events(aggregate_id=aggregate):
                if stored.envelope.idempotency_key == key:
                    if dict(stored.envelope.payload) != payload:
                        raise IdempotencyConflict("Rule revision already has different content")
                    return stored
            return None
        previous = existing()
        if previous:
            return previous
        try:
            return self.store.append(event)
        except IdempotencyConflict:
            previous = existing()
            if previous:
                return previous
            raise

    def scene_rules(self, scene_id, known_at):
        from tmo.application.scene_evolution import RuleRecord
        events = self.store.list_events(aggregate_id="scene-rules:" + scene_id, recorded_at_cutoff=known_at)
        return [RuleRecord(e.envelope.payload["rule"], e.recorded_at_utc, str(e.envelope.event_id),
                           e.envelope.payload["revision"], e.append_sequence)
                for e in events if e.envelope.event_type == "V5SceneRuleRegistered"]

    def folder(self, capture_id, requested_at):
        capture_id = UUID(str(capture_id))
        requested_at = require_aware_utc(requested_at, "requested_at")
        from tmo.infrastructure.v5_snapshots import safe_path
        return safe_path(self.root, Path("captures") / requested_at.strftime("%Y/%m/%d") / str(capture_id))

    def submit(self, url, target, capture_id=None, *, authorize_observation=False, request_reconstruction=True, draft=False, projection_strategy=None, local_target=None, capture_mode=None, extended_height=2400, temporal_model=None):
        from tmo.application.vertical_capture import validate_mode
        from tmo.application.temporal_models import validate_model_spec
        model = validate_model_spec(temporal_model) if temporal_model is not None else None
        if model is not None and not (request_reconstruction and projection_strategy):
            raise ValueError("A temporal model requires a projection strategy")
        validate_mode(capture_mode or "VIEWPORT", extended_height)
        if capture_mode and not request_reconstruction:
            raise ValueError("A projection capture mode requires a projection request")
        if projection_strategy not in (None, "CARRY_FORWARD_LAST_OBSERVATION"):
            raise ValueError("Unknown projection strategy")
        if projection_strategy and (not request_reconstruction or not authorize_observation or draft):
            raise ValueError("Current source capture requires explicit observation authorization")
        if draft and authorize_observation:
            raise ValueError("A draft cannot authorize observation")
        parts = urlsplit(url)
        if (parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username or parts.password or parts.query or parts.fragment):
            raise ValueError("Enter an HTTP(S) URL without credentials, query or fragment")
        cid = str(UUID(str(capture_id))) if capture_id else str(uuid4())
        existing = self.events(cid)
        if existing:
            p = existing[0].payload
            if (p["url"] != url or p["target_utc"] != require_aware_utc(target, "target").isoformat()
                    or p.get("observation_authorized", False) != authorize_observation
                    or p.get("request_reconstruction", True) != request_reconstruction
                    or p.get("draft", False) != draft or p.get("projection_strategy") != projection_strategy
                    or p.get("capture_mode", "VIEWPORT") != (capture_mode or "VIEWPORT")
                    or p.get("extended_height", 2400) != extended_height
                    or p.get("temporal_model") != model):
                raise IdempotencyConflict("Capture identity already belongs to a different request")
            if authorize_observation and not self.registered_job(cid):
                self.register_observation(cid)
            self.materialize(cid)
            return cid
        now = require_aware_utc(self.clock.now_utc(), "now")
        utc = require_aware_utc(target, "target")
        if local_target is not None:
            local_instant = require_aware_utc(datetime.fromisoformat(local_target["local_datetime"]), "local_target")
            if local_instant != utc or local_target.get("target_utc") != utc.isoformat():
                raise ValueError("Local target does not match UTC")
        if not timedelta(0) <= utc - now <= timedelta(days=7):
            raise ValueError("Target must be between now and seven days from now")
        payload = dict(url=url, requested_at_utc=now.isoformat(), target_utc=utc.isoformat(),
                       submitted_target=target.isoformat(), observation_authorized=bool(authorize_observation),
                       request_reconstruction=bool(request_reconstruction), draft=bool(draft),
                       window_start_utc=(utc-WINDOW_BEFORE).isoformat(),
                       window_end_utc=(utc+WINDOW_AFTER).isoformat())
        payload["temporal_interpretation"] = (
            "DRAFT" if draft else projection_strategy or
            ("TARGET_SPECIFIC_SNAPSHOT" if request_reconstruction else "OBSERVE_AT_TARGET"))
        if capture_mode:
            payload.update(capture_mode=capture_mode, extended_height=extended_height)
        if model is not None:
            payload["temporal_model"] = model
        if local_target:
            payload["local_target"] = local_target
        if projection_strategy:
            payload["projection_strategy"] = projection_strategy
            payload["source_observation_authorized"] = True
        first = EventEnvelope(uuid4(), "V5CaptureRequested", cid, 1, now, payload, cid,
                              idempotency_key="v5:request")
        entries = [first]
        if not authorize_observation:
            entries.append(EventEnvelope(uuid4(), "V5ObservationAwaitingAuthorization", cid, 1, now,
                               {"target_utc": utc.isoformat()}, cid, first.event_id, "v5:observation:initial"))
        if request_reconstruction:
            entries.append(EventEnvelope(uuid4(), "V5ReconstructionRequested", cid, 1, now,
                              {"job_key": cid+":reconstruction:1", "attempt": 0}, cid,
                              first.event_id, "v5:reconstruction:1"))
        try:
            self.store.append_many(tuple(EventWrite(e) for e in entries))
        except IdempotencyConflict:
            return self.submit(url, target, cid, authorize_observation=authorize_observation,
                               request_reconstruction=request_reconstruction, draft=draft, projection_strategy=projection_strategy, local_target=local_target,
                               capture_mode=capture_mode, extended_height=extended_height, temporal_model=model)
        if authorize_observation:
            self.register_observation(cid)
        self.materialize(cid)
        return cid

    @staticmethod
    def _authorized_history(events):
        return bool(events and not any(e.event_type == "V5ObservationCancelled" for e in events) and
                    (events[0].payload.get("observation_authorized", False) or
                     any(e.event_type == "V5ObservationAuthorized" for e in events)))

    @classmethod
    def _registered_history(cls, events):
        if not cls._authorized_history(events):
            return None
        consent_index = max((i for i, e in enumerate(events) if e.event_type == "V5ObservationAuthorized"),
                            default=0 if events[0].payload.get("observation_authorized") else len(events))
        return next((e for e in reversed(events[consent_index+1:]) if e.event_type == "V5CaptureScheduled"
                     and e.payload.get("target_utc") == events[0].payload["target_utc"]), None)

    def observation_authorized(self, cid):
        return self._authorized_history(self.events(cid))

    def registered_job(self, cid):
        """The scheduler consumes durable registration events, one per capture."""
        return self._registered_history(self.events(cid))

    def register_observation(self, cid):
        with self.metadata_lock:
            events = self.events(cid)
            if not events or not self.observation_authorized(cid):
                raise ValueError("Observation authorization is required")
            if self.registered_job(cid):
                return
            if self.clock.now_utc() > datetime.fromisoformat(events[0].payload["window_end_utc"]):
                if not any(e.event_type == "V5ObservationSchedulingFailed" for e in events):
                    failure = EventEnvelope(uuid4(), "V5ObservationSchedulingFailed", str(cid), 1,
                        self.clock.now_utc(), {"reason": "Original capture window has closed"}, str(cid),
                        events[0].event_id, "v5:observation:window-closed")
                    self.store.append(failure)
                    self.materialize(cid)
                raise ValueError("Original capture window has closed")
            now = self.clock.now_utc()
            cause = next((e for e in reversed(events) if e.event_type == "V5ObservationAuthorized"), events[0])
            event = EventEnvelope(uuid4(), "V5CaptureScheduled", str(cid), 1, now,
                {"target_utc": events[0].payload["target_utc"], "job_id": str(cid)+":observation"},
                str(cid), cause.event_id, "v5:observation:registered")
            try:
                self.store.append(event)
            except IdempotencyConflict:
                # Separate pipeline instances can register at different instants.
                # Accept only the same durable job under the current consent.
                committed = self.registered_job(cid)
                if (committed is None or committed.causation_id != cause.event_id or
                        dict(committed.payload) != dict(event.payload)):
                    raise
            except (OSError, __import__("sqlite3").Error) as error:
                failure = EventEnvelope(uuid4(), "V5ObservationSchedulingFailed", str(cid), 1, now,
                    {"reason": type(error).__name__}, str(cid), cause.event_id,
                    "v5:observation:registration-failed:"+str(uuid4()))
                self.store.append(failure)
                self.materialize(cid)

    def authorize_observation(self, cid, *, operator_confirmed=False):
        if operator_confirmed is not True:
            raise ValueError("Explicit operator confirmation is required")
        with self.metadata_lock:
            events = self.events(cid)
            if not events:
                raise ValueError("Unknown capture")
            if self.observation_authorized(cid):
                self.register_observation(cid)
                self.materialize(cid)
                return
            request = events[0]
            if self.clock.now_utc() >= datetime.fromisoformat(request.payload["target_utc"]):
                raise ValueError("Authorization must be provided before the original target")
            if any(e.event_type in {"V5CaptureClaimed", "V5CaptureMissed", "V5ObservationCompleted",
                                    "V5ObservationFailed", "V5ObservationBlocked",
                                    "V5ObservationUncertain", "V5ObservationCancelled"} for e in events):
                raise ValueError("Capture is no longer eligible for authorization")
            consent = EventEnvelope(uuid4(), "V5ObservationAuthorized", str(cid), 1, self.clock.now_utc(),
                                    {"target_utc": request.payload["target_utc"],
                                     "authorization_method": "operator-confirmation"}, str(cid),
                                    request.event_id, "v5:observation:authorized")
            self.store.append(consent)
            self.register_observation(cid)
            self.materialize(cid)

    def cancel_observation(self, cid, *, operator_confirmed=False):
        if operator_confirmed is not True:
            raise ValueError("Explicit operator confirmation is required")
        from tmo.infrastructure.capture_fence import CaptureFence
        with self.metadata_lock:
            CaptureFence(self.store, self.clock).cancel_v5(str(cid))
            self.materialize(cid)

    def matching_submission(self, url, target, reconstruction, projection_strategy=None, capture_mode=None, extended_height=2400, temporal_model=None):
        utc = require_aware_utc(target, "target").isoformat()
        for e in reversed(self.events()):
            if e.event_type != "V5CaptureRequested":
                continue
            p = e.payload
            if (p["url"] == url and p["target_utc"] == utc
                    and p.get("request_reconstruction", True) == reconstruction
                    and p.get("projection_strategy") == projection_strategy
                    and p.get("temporal_model") == temporal_model
                    and p.get("capture_mode", "VIEWPORT") == (capture_mode or "VIEWPORT")
                    and p.get("extended_height", 2400) == extended_height
                    and self.observation_authorized(e.aggregate_id)
                    and not any(x.event_type in {"V5ObservationCompleted", "V5ObservationFailed",
                        "V5ObservationUncertain", "V5ObservationBlocked", "V5CaptureMissed"}
                        for x in self.events(e.aggregate_id))):
                return e.aggregate_id
        return None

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
        artifacts = {e.payload["filename"]: dict(e.payload) for e in events
                     if e.event_type in {"V5ArtifactVerified", "V5ObservedArtifactVerified",
                                         "V5ReconciledArtifactVerified"}}
        reconstruction = self.state(cid)
        blocked = next((e for e in reversed(events) if e.event_type in
                        {"V5ReconstructionBlocked", "V5ReconstructionFailed"}), None)
        reason = blocked.payload.get("reason") if blocked and reconstruction in {"BLOCKED", "FAILED"} else None
        projection_entry = next((e.payload for e in reversed(events) if e.event_type == "V5ArtifactVerified"), {})
        observed = next((e.payload for e in reversed(events) if e.event_type == "V5ObservedArtifactVerified"), {})
        unavailable = reason == "No trusted snapshot registered for this URL and exact target"
        reconstruction_details = {
            "status": reconstruction, "reason": reason,
            "reason_code": ((blocked.payload.get("reason_code") if blocked else None) or
                            ("SOURCE_STATE_UNAVAILABLE" if unavailable else
                            "RECONSTRUCTION_BLOCKED" if reason and reconstruction == "BLOCKED" else
                            "RECONSTRUCTION_FAILED" if reason else None)),
            "strategy": (projection_entry.get("source", {}).get("strategy") or
                         p.get("projection_strategy") or ("verified-snapshot-copy/1" if projection_entry else None)),
            "requested_strategy": p.get("projection_strategy"),
            "effective_strategy": (projection_entry.get("source", {}).get("strategy") or
                                   (p.get("projection_strategy") if p.get("projection_strategy") else
                                    ("verified-snapshot-copy/1" if projection_entry else None))),
            "missing_inputs": (blocked.payload.get("missing_inputs") or
                               (["trusted_target_snapshot"] if unavailable else [])) if blocked else [],
            "artifact_path": projection_entry.get("filename"),
            "sha256": projection_entry.get("sha256"),
            "source": projection_entry.get("source")}
        if blocked and reconstruction == "BLOCKED" and blocked.payload.get("semantic_evolution_diagnostic"):
            reconstruction_details["semantic_evolution_diagnostic"] = blocked.payload["semantic_evolution_diagnostic"]
        authorized = self.observation_authorized(cid)
        observation_states = {"V5CaptureDue": "DUE", "V5CaptureMissed": "FAILED",
            "V5CaptureClaimed": "CAPTURING", "V5CaptureStarted": "CAPTURING",
            "V5ObservationCompleted": "OBSERVED", "V5ObservationFailed": "FAILED",
            "V5ObservationUncertain": "FAILED", "V5ObservationBlocked": "FAILED"}
        job = self.registered_job(cid)
        cancelled = any(e.event_type == "V5ObservationCancelled" for e in events)
        if cancelled:
            observation = "CANCELLED"
        elif authorized:
            failure = next((e for e in reversed(events) if e.event_type == "V5ObservationSchedulingFailed"), None)
            observation = next((observation_states[e.event_type] for e in reversed(events)
                                if e.event_type in observation_states), "SCHEDULED" if job else
                               "SCHEDULING_FAILED" if failure else "SCHEDULING_PENDING")
        elif any(e.event_type == "V5ObservationBlocked" for e in events):
            observation = "FAILED"
        elif self.clock.now_utc() >= datetime.fromisoformat(p["target_utc"]):
            observation = "AUTHORIZATION_EXPIRED"
        else:
            observation = "DRAFT" if p.get("draft") else "AWAITING_AUTHORIZATION"
        scheduled = job
        rec = next((e for e in reversed(events) if e.event_type in
                    {"V5Reconciled", "V5ReconciliationFailed", "V5ReconciliationStarted"}), None)
        reconciliation = ("NOT_APPLICABLE" if reconstruction == "NOT_REQUESTED" else
                          "RECONCILED" if rec and rec.event_type == "V5Reconciled" else
                            "FAILED" if rec and rec.event_type == "V5ReconciliationFailed" else
                            "RUNNING" if rec and rec.event_type == "V5ReconciliationStarted" else
                          "READY" if observed and projection_entry and p.get("projection_strategy") else
                          "PENDING" if observed and projection_entry else
                          "NOT_APPLICABLE" if observed and not projection_entry and p.get("projection_strategy") else
                          "WAITING_FOR_OBSERVATION" if projection_entry and p.get("projection_strategy") else "NOT_READY")
        publish_metadata(folder / "manifest.json", {
            "capture_id": str(cid), "request": p, "request_status": "ACCEPTED",
            "reconstruction": reconstruction, "reconstruction_details": reconstruction_details,
            "projection": {"status": ("MATERIALIZED" if reconstruction == "RECONSTRUCTED" else reconstruction),
                           **{k:v for k,v in reconstruction_details.items() if k != "status"}},
            "historical_reconstruction_events": [
                {"event_id": str(e.event_id), "event_type": e.event_type} for e in events
                if reconstruction == "NOT_REQUESTED" and e.event_type.startswith(
                    ("V5Reconstruction", "V5Artifact", "V5Reconciled", "V5Reconciliation"))
            ],
            "artifacts": artifacts, "artifact_status": "VERIFIED" if artifacts else "NONE",
            "observation": observation, "observation_details": {
                "status": observation, "authorized": authorized, "job_id": (
                    scheduled.payload.get("job_id", str(scheduled.event_id)) if scheduled else None),
                "target_at_utc": p["target_utc"],
                "scheduled_at_utc": scheduled.occurred_at_utc.isoformat() if authorized and scheduled else None,
                "captured_at_utc": observed.get("captured_at_utc", observed.get("observed_at_utc"))},
            "reconciliation": reconciliation,
            "reconciliation_details": {"status": reconciliation, "reason":
                "Verified reconstruction and observation are required" if reconciliation == "NOT_READY" else None},
            "events": [str(e.event_id) for e in events],
        })
        return folder

    def reconstruction_requested(self, cid):
        events = self.events(cid)
        return bool(events and events[0].payload.get("request_reconstruction", True))

    def state(self, cid):
        events = self.events(cid)
        if events and not events[0].payload.get("request_reconstruction", True):
            return "NOT_REQUESTED"
        states = {"V5ReconstructionRequested": "REQUESTED", "V5ReconstructionResolving": "RESOLVING",
                  "V5ReconstructionBlocked": "BLOCKED", "V5ReconstructionFailed": "FAILED",
                  "V5ReconstructionRetryScheduled": "RETRY_WAIT",
                  "V5ReconstructionRendering": "RENDERING", "V5ReconstructionVerifying": "VERIFYING",
                  "V5ReconstructionCompleted": "RECONSTRUCTED"}
        return next((states[e.event_type] for e in reversed(events) if e.event_type in states), "NOT_REQUESTED")

    def transition(self, cid, kind, payload=None):
        events = self.events(cid)
        if not events:
            raise ValueError("Unknown capture")
        if not self.reconstruction_requested(cid):
            raise ValueError("Reconstruction was not requested")
        allowed = {"REQUESTED": {"Resolving"}, "RETRY_WAIT": {"Resolving"},
                   "RESOLVING": {"Blocked", "Failed", "RetryScheduled", "Rendering"},
                   "RENDERING": {"Verifying", "Blocked", "Failed", "RetryScheduled"},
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

    def request_reconstruction(self, cid):
        raise ValueError("Reconstruction is fixed by the original request; create a new request to enable it")

    def revalidate(self, cid):
        if not self.reconstruction_requested(cid):
            raise ValueError("Reconstruction was not requested")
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
        if self.state(cid) != "VERIFYING":
            raise ValueError("Reconstruction must be verifying before completion")
        from tmo.application.v5_reconstruction import SnapshotReconstruction
        SnapshotReconstruction(self).verify_published(cid, manifest)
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
        if not self.reconstruction_requested(cid):
            return False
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
        histories = {}
        for event in events:
            histories.setdefault(event.aggregate_id, []).append(event)
        for requested in (e for e in events if e.event_type == "V5CaptureRequested"):
            cid = requested.aggregate_id
            history = histories[cid]
            if any(e.event_type == "V5ObservationCancelled" for e in history):
                continue
            if not self._authorized_history(history):
                if (self.clock.now_utc() >= datetime.fromisoformat(requested.payload["target_utc"])
                        and not any(e.event_type == "V5ObservationAuthorizationExpired" for e in history)):
                    event = EventEnvelope(uuid4(), "V5ObservationAuthorizationExpired", cid, 1,
                        self.clock.now_utc(), {"target_utc": requested.payload["target_utc"]}, cid,
                        requested.event_id, "v5:observation:authorization-expired")
                    self.store.append(event)
                    self.materialize(cid)
                continue
            if not self._registered_history(history):
                if not any(e.event_type == "V5ObservationSchedulingFailed" for e in history):
                    try:
                        self.register_observation(cid)
                    except ValueError:
                        pass  # Closed window has been recorded as a scheduling failure.
                continue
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
            try:
                self.store.append(event)
            except IdempotencyConflict:
                # Another poller may have committed the same decision at a
                # different physical instant. Never accept a conflicting target.
                committed = next((e for e in self.events(cid)
                                  if e.idempotency_key == event.idempotency_key), None)
                if (committed is None or committed.event_type != kind or
                        committed.payload.get("target_utc") != p["target_utc"] or
                        committed.causation_id != requested.event_id):
                    raise
            self.materialize(cid)
