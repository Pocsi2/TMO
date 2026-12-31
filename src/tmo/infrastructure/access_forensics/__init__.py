"""Bounded, in-memory capture diagnostics. No raw URLs or exception messages."""
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
import time
from uuid import uuid4

from tmo.domain.events import EventEnvelope, EventWrite
from tmo.infrastructure.access_resilience import safe_endpoint
from .assessment import assess_failure
from .privacy import STAGES, ERRORS, origin_only, clean_evidence, clean_duration


class Outcome(StrEnum):
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    TIMEOUT = "TIMEOUT"
    PARTIAL = "PARTIAL"
    NOT_OBSERVED = "NOT_OBSERVED"
    NOT_SUPPORTED = "NOT_SUPPORTED"
    NOT_APPLICABLE = "NOT_APPLICABLE"


@dataclass(frozen=True)
class Diagnostic:
    stage: str
    started_at_utc: datetime
    finished_at_utc: datetime
    duration_ms: float | None
    outcome: Outcome
    error_class: str | None
    evidence: dict
    confidence: str


class ForensicSession:
    def __init__(self, capture_id, attempt_id, correlation_id, url, clock, limit=256):
        if type(limit) is not int or not 1 <= limit <= 256:
            raise ValueError("diagnostic buffer limit must be between 1 and 256")
        self.capture_id = capture_id
        self.attempt_id = attempt_id
        self.correlation_id = correlation_id
        self.session_id = str(uuid4())
        self.origin = origin_only(url)
        self.clock = clock
        self.limit = limit
        self.records: list[Diagnostic] = []
        self.dropped = 0
        self.failed = False

    def record(self, stage, outcome, *, started=None, duration_ms=None, error_class=None, evidence=None):
        if len(self.records) >= self.limit:
            self.dropped += 1
            return
        now = self.clock.now_utc()
        clean = clean_evidence(evidence)
        stage = stage if stage in STAGES else "unknown"
        error_class = error_class if error_class in ERRORS else ("UnknownError" if error_class else None)
        duration_ms = clean_duration(duration_ms)
        confidence = "NOT_OBSERVED" if outcome in {Outcome.NOT_OBSERVED, Outcome.NOT_SUPPORTED} else "OBSERVED"
        self.records.append(Diagnostic(stage, started or now, now, duration_ms, outcome, error_class, clean, confidence))

    def record_safely(self, *args, **kwargs):
        """Diagnostics must never replace the exception from the observed operation."""
        try:
            self.record(*args, **kwargs)
        except Exception:
            self.dropped += 1

    @contextmanager
    def span(self, stage, **evidence):
        started = self.clock.now_utc()
        tick = time.monotonic_ns()
        try:
            yield
        except Exception as error:
            outcome = Outcome.TIMEOUT if isinstance(error, TimeoutError) or "Timeout" in type(error).__name__ else Outcome.FAILURE
            self.record_safely(stage, outcome, started=started, duration_ms=(time.monotonic_ns()-tick)/1e6,
                        error_class=type(error).__name__, evidence=evidence)
            raise
        else:
            self.record_safely(stage, Outcome.SUCCESS, started=started, duration_ms=(time.monotonic_ns()-tick)/1e6,
                        evidence=evidence)

    def event(self, kind, payload, cause):
        common = {"schema_version": 1, "capture_id": self.capture_id, "attempt_id": self.attempt_id,
                  "correlation_id": self.correlation_id, "diagnostic_session_id": self.session_id, "target_host": self.origin}
        return EventEnvelope(uuid4(), kind, self.capture_id, 1, self.clock.now_utc(),
                             {**common, **payload}, self.correlation_id, causation_id=cause)

    def writes(self, predecessor, *, continuation=False, finish=False):
        def event(kind, payload, cause):
            return self.event(kind, payload, cause)
        writes = []
        previous = predecessor
        if not continuation:
            start = event("ForensicSessionStarted", {}, predecessor)
            writes.append(EventWrite(start))
            previous = start.event_id
        for item in self.records:
            entry = event("DiagnosticEvidenceRecorded", {
                "stage": item.stage, "started_at_utc": item.started_at_utc.isoformat(),
                "finished_at_utc": item.finished_at_utc.isoformat(), "duration_ms": item.duration_ms,
                "outcome": item.outcome.value, "error_class": item.error_class, "evidence": item.evidence,
                "confidence": item.confidence,
            }, previous)
            writes.append(EventWrite(entry))
            previous = entry.event_id
        if finish and self.failed:
            assessment = assess_failure(self.origin, self.records)
            if assessment is not None:
                fingerprint = event("AccessFailureFingerprintGenerated", {
                    "fingerprint": assessment.fingerprint, "signature": assessment.signature,
                }, previous)
                writes.append(EventWrite(fingerprint))
                assessment_event = event("RootCauseAssessmentRecorded", {
                    "fingerprint": assessment.fingerprint, "confidence": assessment.confidence,
                    "observed_fact": assessment.observed_fact, "root_cause": assessment.root_cause,
                    "recovery": assessment.recovery,
                }, fingerprint.event_id)
                writes.append(EventWrite(assessment_event))
                previous = assessment_event.event_id
        if not continuation or finish:
            writes.append(EventWrite(event("ForensicSessionCompleted", {"dropped_records": self.dropped}, previous)))
        return tuple(writes)


active_session: ContextVar[ForensicSession | None] = ContextVar("tmo_forensic_session", default=None)


@contextmanager
def stage(name, **evidence):
    session = active_session.get()
    if session is None:
        yield
    else:
        with session.span(name, **evidence):
            yield
