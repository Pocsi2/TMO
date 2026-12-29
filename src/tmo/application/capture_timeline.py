"""Read-only temporal views over the v5 event stream and verified media."""
from datetime import datetime
import hashlib
from uuid import UUID, uuid5

from tmo.application.history_reader import HistoryReader
from tmo.domain.temporal import require_aware_utc
from tmo.infrastructure.v5_snapshots import safe_path, read_bounded, inspect_png


class CaptureTimeline:
    def __init__(self, store, folder_resolver):
        self.history = HistoryReader(store)
        self.folder_resolver = folder_resolver

    def view(self, capture_id, recorded_at=None):
        entries = (self.history.seek(capture_id, recorded_at) if recorded_at is not None
                   else self.history.replay(capture_id))
        entries = tuple(e for e in entries if e.envelope.event_type.startswith("V5"))
        request = next((e.envelope.payload for e in entries
                        if e.envelope.event_type == "V5CaptureRequested"), None)
        if request is None:
            return {"request": None, "events": [], "versions": [], "nodes": [], "edges": []}
        projection = "REQUESTED" if request.get("request_reconstruction", True) else "NOT_REQUESTED"
        observation = ("SCHEDULING_PENDING" if request.get("observation_authorized") else
                       "DRAFT" if request.get("draft") else "AWAITING_AUTHORIZATION")
        authorized = bool(request.get("observation_authorized"))
        reconciliation = "WAITING_FOR_OBSERVATION" if request.get("request_reconstruction", True) else "NOT_APPLICABLE"
        versions, nodes, edges, events = [], [], [], []
        projected = observed = None
        pending_reconciled = None
        projection_states = {
            "V5ReconstructionRequested": "REQUESTED", "V5ReconstructionResolving": "RESOLVING",
            "V5ReconstructionRendering": "RENDERING", "V5ReconstructionVerifying": "VERIFYING",
            "V5ReconstructionCompleted": "MATERIALIZED", "V5ReconstructionBlocked": "BLOCKED",
            "V5ReconstructionFailed": "FAILED", "V5ReconstructionRetryScheduled": "RETRY_WAIT"}
        observation_states = {
            "V5ObservationAuthorized": "SCHEDULING_PENDING",
            "V5ObservationSchedulingFailed": "SCHEDULING_FAILED",
            "V5ObservationAuthorizationExpired": "AUTHORIZATION_EXPIRED",
            "V5ObservationAwaitingAuthorization": "AWAITING_AUTHORIZATION",
            "V5CaptureScheduled": "SCHEDULED", "V5CaptureDue": "DUE",
            "V5CaptureClaimed": "CAPTURING", "V5CaptureStarted": "CAPTURING",
            "V5ObservationCompleted": "OBSERVED", "V5ObservationFailed": "FAILED",
            "V5ObservationUncertain": "FAILED", "V5ObservationBlocked": "FAILED",
            "V5CaptureMissed": "FAILED", "V5ObservationCancelled": "CANCELLED"}
        for record in entries:
            e, p = record.envelope, record.envelope.payload
            kind = e.event_type
            events.append({"sequence": record.append_sequence, "type": kind, "id": str(e.event_id),
                "recorded_at_utc": record.recorded_at_utc.isoformat(),
                "occurred_at_utc": e.occurred_at_utc.isoformat(),
                "causation_id": str(e.causation_id) if e.causation_id else None,
                "predecessors": [str(x) for x in record.causal_predecessors]})
            projection = projection_states.get(kind, projection)
            if kind == "V5ObservationAuthorized":
                authorized = True
            if kind == "V5ObservationCancelled":
                authorized = False
            # Older histories can contain a schedule marker without consent.
            if authorized or kind in {"V5ObservationCancelled", "V5ObservationAuthorizationExpired"}:
                observation = observation_states.get(kind, observation)
            role = {"V5ArtifactVerified": "PROJECTED", "V5ObservedArtifactVerified": "OBSERVED",
                    "V5ReconciledArtifactVerified": "RECONCILED"}.get(kind)
            if role:
                version = {"role": role, "event_id": str(e.event_id), "recorded_at_utc": record.recorded_at_utc.isoformat(),
                           "filename": p["filename"], "sha256": p["sha256"], "metadata": dict(p)}
                if role == "RECONCILED":
                    pending_reconciled = version
                    continue
                versions.append(version)
                node_id = str(p.get("artifact_id") or e.event_id)
                nodes.append({"id": node_id, "role": role, "sha256": p["sha256"], "filename": p["filename"]})
                if role == "PROJECTED":
                    projected = node_id
                    source = p.get("source") or {}
                    if source.get("strategy") == "CARRY_FORWARD_LAST_OBSERVATION" and source.get("sha256"):
                        source_id = str(source["source_operation_id"])
                        nodes.append({"id": source_id, "role": "SOURCE", "sha256": source["sha256"],
                                      "filename": source.get("path"), "observed_at_utc": source.get("source_observed_at_utc")})
                        edges.append({"from": source_id, "to": node_id, "relationship": "CARRY_FORWARD"})
                        seen_resources = set()
                        for resource in source.get("resolved_resources", []):
                            if resource["url"] in seen_resources:
                                continue
                            seen_resources.add(resource["url"])
                            resource_id = str(uuid5(UUID(capture_id), "resource:" + resource["url"]))
                            nodes.append({"id": resource_id, "role": "RESOURCE", "url": resource["url"],
                                "importance": resource.get("importance"),
                                "state": "UNAVAILABLE" if resource.get("failed") else "RESOLVED"})
                            if resource.get("importance") == "CRITICAL":
                                edges.append({"from": resource_id, "to": source_id, "relationship": "REQUIRES"})
                elif role == "OBSERVED":
                    observed = node_id
            if kind == "V5Reconciled" and pending_reconciled and projected and observed:
                versions.append(pending_reconciled)
                p = pending_reconciled["metadata"]
                node_id = str(p.get("artifact_id") or pending_reconciled["event_id"])
                nodes.append({"id": node_id, "role": "RECONCILED", "sha256": p["sha256"], "filename": p["filename"]})
                edges.extend({"from": parent, "to": node_id, "relationship": "COMPARES"}
                             for parent in (projected, observed))
                reconciliation = "RECONCILED"
            elif kind == "V5ReconciliationStarted":
                reconciliation = "RUNNING"
            elif kind == "V5ReconciliationFailed":
                reconciliation = "FAILED"
        if projected and observed and reconciliation == "WAITING_FOR_OBSERVATION":
            reconciliation = "READY"
        return {"request": dict(request), "projection": projection, "observation": observation,
                "reconciliation": reconciliation, "events": events, "versions": versions,
                "nodes": nodes, "edges": edges}

    def read_version(self, capture_id, version):
        """Read only a version actually present in the event stream, with integrity validation."""
        full = self.view(capture_id)
        match = next((v for v in full["versions"] if v["event_id"] == version["event_id"]
                      and v["sha256"] == version["sha256"]), None)
        if match is None:
            raise ValueError("Unknown temporal version")
        request = full["request"]
        folder = self.folder_resolver(capture_id, datetime.fromisoformat(request["requested_at_utc"]))
        path = safe_path(folder, match["filename"]).resolve()
        content = read_bounded(path)
        if hashlib.sha256(content).hexdigest() != match["sha256"]:
            raise ValueError("Temporal artifact SHA-256 mismatch")
        dimensions = inspect_png(content)
        return path, content, dimensions

    def version_details(self, capture_id, version):
        """Return committed evidence only for the selected historical version."""
        entries = self.history.replay(capture_id)
        match = next((e for e in entries if str(e.envelope.event_id) == version["event_id"]
                      and e.envelope.event_type in {"V5ArtifactVerified", "V5ObservedArtifactVerified",
                                                    "V5ReconciledArtifactVerified"}), None)
        roles = {"V5ArtifactVerified": "PROJECTED", "V5ObservedArtifactVerified": "OBSERVED",
                 "V5ReconciledArtifactVerified": "RECONCILED"}
        if (not match or match.envelope.payload["sha256"] != version["sha256"]
                or roles[match.envelope.event_type] != version["role"]):
            raise ValueError("Unknown temporal version")
        metadata = match.envelope.payload
        composition = None
        if version["role"] == "PROJECTED":
            for entry in entries:
                if entry.append_sequence > match.append_sequence:
                    break
                event = entry.envelope
                if (event.event_type == "V5ReconstructionInputsResolved"
                        and event.payload.get("source") == metadata.get("source")):
                    composition = event.payload.get("composition")
        return {"metadata": metadata, "composition": composition}

    def read_auxiliary(self, capture_id, version, kind):
        details = self.version_details(capture_id, version)
        metadata = details["metadata"]
        if kind == "source" and version["role"] == "PROJECTED":
            source = metadata.get("source") or {}
            name, digest = source.get("path"), source.get("sha256")
        elif kind == "difference" and version["role"] == "RECONCILED":
            difference = metadata.get("difference_artifact") or {}
            name, digest = difference.get("path"), difference.get("sha256")
        else:
            raise ValueError("Unavailable auxiliary artifact")
        if not name or not digest:
            raise ValueError("Unavailable auxiliary artifact")
        request = self.view(capture_id)["request"]
        folder = self.folder_resolver(capture_id, datetime.fromisoformat(request["requested_at_utc"]))
        path = safe_path(folder, name).resolve()
        content = read_bounded(path)
        if hashlib.sha256(content).hexdigest() != digest:
            raise ValueError("Auxiliary artifact SHA-256 mismatch")
        return path, content, inspect_png(content)
