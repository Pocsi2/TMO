"""Immutable temporal media composition domain. No I/O or physical observation."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import hashlib
import json
import re
from uuid import UUID

from tmo.domain.temporal import require_aware_utc, validate_product_target


class DependencyState(StrEnum):
    PENDING = "PENDING"
    KNOWN = "KNOWN"
    OBSERVED = "OBSERVED"
    RESOLVED = "RESOLVED"
    UNAVAILABLE = "UNAVAILABLE"


class CompositionState(StrEnum):
    PROJECTED = "PROJECTED"
    RECONCILED = "RECONCILED"


def _uuid(value: UUID, field: str) -> None:
    if not isinstance(value, UUID):
        raise ValueError(f"{field} must be a UUID")


@dataclass(frozen=True, slots=True)
class TemporalReference:
    """Valid-time interval and transaction-time cutoff for a historical query."""
    valid_at_utc: datetime
    recorded_at_utc: datetime

    def __post_init__(self):
        for field in ("valid_at_utc", "recorded_at_utc"):
            object.__setattr__(self, field, require_aware_utc(getattr(self, field), field))


@dataclass(frozen=True, slots=True)
class ObservationReference:
    observation_id: UUID
    observed_at_utc: datetime
    sha256: str

    def __post_init__(self):
        _uuid(self.observation_id, "observation_id")
        object.__setattr__(self, "observed_at_utc", require_aware_utc(self.observed_at_utc, "observed_at_utc"))
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("observation SHA-256 must be lowercase hex")


@dataclass(frozen=True, slots=True)
class CompositionReconciliation:
    """Causal binding for a later reconciliation version."""
    original_version_id: UUID
    reconciled_version_id: UUID
    observation: ObservationReference

    def __post_init__(self):
        _uuid(self.original_version_id, "original_version_id")
        _uuid(self.reconciled_version_id, "reconciled_version_id")
        if self.original_version_id == self.reconciled_version_id:
            raise ValueError("reconciliation must create a new version")
        if not isinstance(self.observation, ObservationReference):
            raise ValueError("observation reference required")


@dataclass(frozen=True, slots=True)
class MediaReference:
    reference_id: UUID
    locator: str
    sha256: str
    provenance: str
    observed_at_utc: datetime | None = None

    def __post_init__(self):
        _uuid(self.reference_id, "reference_id")
        if not self.locator.strip() or not self.provenance.strip():
            raise ValueError("media locator and provenance are required")
        if not re.fullmatch(r"[0-9a-f]{64}", self.sha256):
            raise ValueError("media SHA-256 must be lowercase hex")
        if self.observed_at_utc is not None:
            object.__setattr__(self, "observed_at_utc", require_aware_utc(self.observed_at_utc, "observed_at_utc"))


@dataclass(frozen=True, slots=True)
class MediaNode:
    node_id: UUID
    state: DependencyState
    reference: MediaReference | None = None

    def __post_init__(self):
        _uuid(self.node_id, "node_id")
        if not isinstance(self.state, DependencyState):
            raise ValueError("invalid dependency state")
        if self.state in (DependencyState.PENDING, DependencyState.UNAVAILABLE):
            if self.reference is not None:
                raise ValueError("pending or unavailable nodes cannot claim media")
        elif not isinstance(self.reference, MediaReference):
            raise ValueError("available nodes require a media reference")
        if self.state == DependencyState.OBSERVED and self.reference.observed_at_utc is None:
            raise ValueError("observed media requires its physical timestamp")


@dataclass(frozen=True, slots=True)
class MediaDependency:
    prerequisite: UUID
    dependent: UUID

    def __post_init__(self):
        _uuid(self.prerequisite, "prerequisite")
        _uuid(self.dependent, "dependent")
        if self.prerequisite == self.dependent:
            raise ValueError("self dependency")


@dataclass(frozen=True, slots=True)
class MediaAlternative:
    """Ordered candidates for a media slot; order expresses author preference."""
    alternative_id: UUID
    candidates: tuple[UUID, ...]
    dependent: UUID

    def __post_init__(self):
        _uuid(self.alternative_id, "alternative_id")
        _uuid(self.dependent, "dependent")
        if (not isinstance(self.candidates, tuple) or len(self.candidates) < 2 or
                len(set(self.candidates)) != len(self.candidates)):
            raise ValueError("alternatives require distinct ordered candidates")
        for candidate in self.candidates:
            _uuid(candidate, "candidate")


@dataclass(frozen=True, slots=True)
class MediaResolution:
    order: tuple[UUID, ...]
    states: tuple[tuple[UUID, DependencyState], ...]
    selections: tuple[tuple[UUID, UUID | None], ...]


@dataclass(frozen=True, slots=True)
class TemporalMediaComposition:
    composition_id: UUID
    version_id: UUID
    version: int
    parent_version_id: UUID | None
    request_id: UUID
    source_url: str
    accepted_at_utc: datetime
    target_utc: datetime
    created_at_utc: datetime
    valid_from_utc: datetime
    valid_until_utc: datetime | None
    state: CompositionState
    nodes: tuple[MediaNode, ...]
    dependencies: tuple[MediaDependency, ...]
    reconciliation: CompositionReconciliation | None = None
    branch: str = "main"
    alternatives: tuple[MediaAlternative, ...] = ()

    def __post_init__(self):
        if not isinstance(self.branch, str) or not re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", self.branch):
            raise ValueError("invalid branch name")
        if self.version == 1 and self.branch != "main":
            raise ValueError("initial version must use main branch")
        for field in ("composition_id", "version_id", "request_id"):
            _uuid(getattr(self, field), field)
        if self.parent_version_id is not None:
            _uuid(self.parent_version_id, "parent_version_id")
        if type(self.version) is not int or self.version < 1 or (self.version == 1) != (self.parent_version_id is None):
            raise ValueError("version 1 has no parent; later versions require a parent")
        if self.parent_version_id == self.version_id:
            raise ValueError("version cannot parent itself")
        if not self.source_url.strip() or not isinstance(self.state, CompositionState):
            raise ValueError("source and composition state are required")
        for field in ("accepted_at_utc", "target_utc", "created_at_utc", "valid_from_utc"):
            object.__setattr__(self, field, require_aware_utc(getattr(self, field), field))
        validate_product_target(self.accepted_at_utc, self.target_utc)
        if self.created_at_utc < self.accepted_at_utc:
            raise ValueError("version cannot precede acceptance")
        if self.valid_until_utc is not None:
            end = require_aware_utc(self.valid_until_utc, "valid_until_utc")
            if end <= self.valid_from_utc:
                raise ValueError("valid interval must be nonempty")
            object.__setattr__(self, "valid_until_utc", end)
        if not isinstance(self.nodes, tuple) or not self.nodes or not all(isinstance(n, MediaNode) for n in self.nodes):
            raise ValueError("immutable nonempty media nodes required")
        if not isinstance(self.dependencies, tuple) or not all(isinstance(e, MediaDependency) for e in self.dependencies):
            raise ValueError("immutable dependencies required")
        if len({n.node_id for n in self.nodes}) != len(self.nodes) or len(set(self.dependencies)) != len(self.dependencies):
            raise ValueError("duplicate nodes or dependencies")
        if not isinstance(self.alternatives, tuple) or not all(isinstance(a, MediaAlternative) for a in self.alternatives):
            raise ValueError("immutable alternatives required")
        if len({a.alternative_id for a in self.alternatives}) != len(self.alternatives):
            raise ValueError("duplicate alternative identities")
        node_ids = {n.node_id for n in self.nodes}
        if any(a.dependent not in node_ids or any(c not in node_ids for c in a.candidates)
               for a in self.alternatives):
            raise ValueError("alternative references unknown node")
        object.__setattr__(self, "alternatives", tuple(sorted(self.alternatives, key=lambda a: str(a.alternative_id))))
        if self.state == CompositionState.PROJECTED and self.reconciliation is not None:
            raise ValueError("projected versions cannot claim reconciliation")
        if self.state == CompositionState.RECONCILED:
            binding = self.reconciliation
            if (not isinstance(binding, CompositionReconciliation) or
                    binding.original_version_id != self.parent_version_id or
                    binding.reconciled_version_id != self.version_id):
                raise ValueError("reconciled versions require a binding to their parent and observation")
            if any(n.state == DependencyState.PENDING for n in self.nodes):
                raise ValueError("reconciled versions cannot contain pending dependencies")
            if not any(n.state in (DependencyState.OBSERVED, DependencyState.RESOLVED) and n.reference and
                       n.reference.sha256 == binding.observation.sha256 and
                       n.reference.observed_at_utc == binding.observation.observed_at_utc and
                       n.reference.provenance == "capture:" + str(binding.observation.observation_id) for n in self.nodes):
                raise ValueError("reconciliation must reference matching observed media")
        for node in self.nodes:
            if node.reference and node.reference.observed_at_utc and node.reference.observed_at_utc > self.created_at_utc:
                raise ValueError("a version cannot contain evidence from its future")
        object.__setattr__(self, "nodes", tuple(sorted(self.nodes, key=lambda n: str(n.node_id))))
        object.__setattr__(self, "dependencies", tuple(sorted(self.dependencies, key=lambda e: (str(e.prerequisite), str(e.dependent)))))
        self.topological_order()

    def topological_order(self) -> tuple[UUID, ...]:
        remaining = {n.node_id: set() for n in self.nodes}
        for edge in self.dependencies:
            if edge.prerequisite not in remaining or edge.dependent not in remaining:
                raise ValueError("dependency references an unknown node")
            remaining[edge.dependent].add(edge.prerequisite)
        for alternative in self.alternatives:
            for candidate in alternative.candidates:
                remaining[alternative.dependent].add(candidate)
        result = []
        while remaining:
            ready = sorted((key for key, deps in remaining.items() if not deps), key=str)
            if not ready:
                raise ValueError("cyclic media dependencies")
            result.extend(ready)
            for key in ready:
                del remaining[key]
            for deps in remaining.values():
                deps.difference_update(ready)
        return tuple(result)

    def resolve(self) -> MediaResolution:
        """Resolve prerequisites and ordered alternatives without I/O or changing evidence."""
        order = self.topological_order()
        nodes = {n.node_id: n for n in self.nodes}
        prerequisites = {key: [] for key in nodes}
        groups = {key: [] for key in nodes}
        for edge in self.dependencies:
            prerequisites[edge.dependent].append(edge.prerequisite)
        for alternative in self.alternatives:
            groups[alternative.dependent].append(alternative)
        states, selections = {}, {}
        available = (DependencyState.KNOWN, DependencyState.OBSERVED, DependencyState.RESOLVED)
        for key in order:
            required = [states[p] for p in prerequisites[key]]
            for group in groups[key]:
                selected = next((c for c in group.candidates if states[c] in available), None)
                selections[group.alternative_id] = selected
                required.append(states[selected] if selected else
                    DependencyState.PENDING if any(states[c] == DependencyState.PENDING for c in group.candidates)
                    else DependencyState.UNAVAILABLE)
            state = nodes[key].state
            if state == DependencyState.UNAVAILABLE or DependencyState.UNAVAILABLE in required:
                states[key] = DependencyState.UNAVAILABLE
            elif state == DependencyState.PENDING or DependencyState.PENDING in required:
                states[key] = DependencyState.PENDING
            else:
                states[key] = state
        return MediaResolution(order, tuple((key, states[key]) for key in order),
            tuple((a.alternative_id, selections[a.alternative_id]) for a in self.alternatives))

    def document(self) -> dict:
        def ref(r):
            return None if r is None else {
                "reference_id": str(r.reference_id), "locator": r.locator, "sha256": r.sha256,
                "provenance": r.provenance,
                "observed_at_utc": r.observed_at_utc.isoformat() if r.observed_at_utc else None}
        return {
            "composition_id": str(self.composition_id), "version_id": str(self.version_id),
            "version": self.version, "parent_version_id": str(self.parent_version_id) if self.parent_version_id else None,
            "request_id": str(self.request_id), "source_url": self.source_url,
            **{key: getattr(self, key).isoformat() if getattr(self, key) else None for key in
               ("accepted_at_utc", "target_utc", "created_at_utc", "valid_from_utc", "valid_until_utc")},
            "state": self.state.value,
            **({"branch": self.branch} if self.branch != "main" else {}),
            **({"alternatives": [{"alternative_id": str(a.alternative_id),
                "candidates": [str(c) for c in a.candidates], "dependent": str(a.dependent)} for a in self.alternatives]} if self.alternatives else {}),
            "reconciliation": None if self.reconciliation is None else {
                "original_version_id": str(self.reconciliation.original_version_id),
                "reconciled_version_id": str(self.reconciliation.reconciled_version_id),
                "observation": {"observation_id": str(self.reconciliation.observation.observation_id),
                    "observed_at_utc": self.reconciliation.observation.observed_at_utc.isoformat(),
                    "sha256": self.reconciliation.observation.sha256}},
            "nodes": [{"node_id": str(n.node_id), "state": n.state.value, "reference": ref(n.reference)}
                      for n in sorted(self.nodes, key=lambda n: str(n.node_id))],
            "dependencies": [{"prerequisite": str(e.prerequisite), "dependent": str(e.dependent)}
                             for e in sorted(self.dependencies, key=lambda e: (str(e.prerequisite), str(e.dependent)))]}

    def serialize(self) -> str:
        return json.dumps(self.document(), sort_keys=True, separators=(",", ":"), ensure_ascii=False)

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.serialize().encode("utf-8")).hexdigest()

    @classmethod
    def deserialize(cls, text: str) -> TemporalMediaComposition:
        data = json.loads(text)
        for key in ("composition_id", "version_id", "parent_version_id", "request_id"):
            data[key] = UUID(data[key]) if data[key] else None
        for key in ("accepted_at_utc", "target_utc", "created_at_utc", "valid_from_utc", "valid_until_utc"):
            data[key] = datetime.fromisoformat(data[key]) if data[key] else None
        data["state"] = CompositionState(data["state"])
        data["alternatives"] = tuple(MediaAlternative(UUID(a["alternative_id"]), tuple(UUID(c) for c in a["candidates"]), UUID(a["dependent"]))
                                     for a in data.get("alternatives", ()))
        binding = data.get("reconciliation")
        if binding:
            observation = binding["observation"]
            data["reconciliation"] = CompositionReconciliation(UUID(binding["original_version_id"]),
                UUID(binding["reconciled_version_id"]), ObservationReference(UUID(observation["observation_id"]),
                datetime.fromisoformat(observation["observed_at_utc"]), observation["sha256"]))
        nodes = []
        for item in data["nodes"]:
            r = item["reference"]
            reference = None
            if r:
                reference = MediaReference(UUID(r["reference_id"]), r["locator"], r["sha256"], r["provenance"],
                    datetime.fromisoformat(r["observed_at_utc"]) if r["observed_at_utc"] else None)
            nodes.append(MediaNode(UUID(item["node_id"]), DependencyState(item["state"]), reference))
        data["nodes"] = tuple(nodes)
        data["dependencies"] = tuple(MediaDependency(UUID(e["prerequisite"]), UUID(e["dependent"])) for e in data["dependencies"])
        return cls(**data)
