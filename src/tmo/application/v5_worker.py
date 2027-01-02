"""Single bounded worker for reconstruction and crash recovery."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import time
from threading import Lock


class ReconstructionWorker:
    def __init__(self, pipeline, resolve=None, reconstruction=None):
        self.pipeline = pipeline
        self.reconstruction = reconstruction
        self.resolve = resolve or (lambda cid: "No verified target snapshot registered")
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-reconstruction")
        self.pending = {}
        self.kinds = {}
        self.errors = []
        self.recovery = set()
        self.preclaim = {}
        self.recovery_backoff = {}
        self.lock = Lock()
        self.closed = False

    def start_recovery(self):
        self.recovery.update(e.aggregate_id for e in self.pipeline.events()
                             if e.event_type == "V5CaptureRequested")

    def diagnostic(self, message):
        self.errors = (self.errors + [message])[-10:]

    def backoff(self, table, cid):
        count = table.get(cid, (0, 0))[0] + 1
        delay = (1, 4)[count-1] if count < 3 else float("inf")
        table[cid] = (count, time.monotonic()+delay)
        if count >= 3:
            self.diagnostic("Storage retry paused; use Retry storage")

    def poll(self):
        if self.closed:
            return
        with self.lock:
            for cid, future in list(self.pending.items()):
                if not future.done():
                    continue
                del self.pending[cid]
                kind = self.kinds.pop(cid, "run")
                try:
                    future.result()
                    if kind == "recover":
                        self.recovery.discard(cid)
                        self.recovery_backoff.pop(cid, None)
                except Exception as error:
                    self.diagnostic(type(error).__name__)
                    if kind == "recover":
                        self.recovery.add(cid)
                        self.backoff(self.recovery_backoff, cid)
                    else:
                        try:
                            state = self.pipeline.state(cid)
                            if state in {"RESOLVING", "RENDERING", "VERIFYING"}:
                                self.recovery.add(cid)
                            elif state in {"REQUESTED", "RETRY_WAIT"}:
                                self.backoff(self.preclaim, cid)
                        except (OSError, sqlite3.Error):
                            self.recovery.add(cid)
            if self.pending:
                return
            try:
                for cid in sorted(self.recovery):
                    if time.monotonic() < self.recovery_backoff.get(cid, (0, 0))[1]:
                        continue
                    self.kinds[cid] = "recover"
                    self.pending[cid] = self.pool.submit(self.recover_capture, cid)
                    return
                for event in self.pipeline.events():
                    cid = event.aggregate_id
                    if cid in self.recovery or time.monotonic() < self.preclaim.get(cid, (0, 0))[1]:
                        continue
                    if event.event_type == "V5ReconstructionRequested" and self.pipeline.ready(cid):
                        self.kinds[cid] = "run"
                        self.pending[cid] = self.pool.submit(self.run, cid)
                        break
            except (OSError, sqlite3.Error) as error:
                self.diagnostic(type(error).__name__)

    def recover_capture(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            self.pipeline.materialize(cid)
            return
        if self.pipeline.state(cid) in {"RESOLVING", "RENDERING", "VERIFYING"}:
            try:
                if self.reconstruction and self.reconstruction.recover_one(cid):
                    return
                self.pipeline.retry_or_fail(cid, "Interrupted reconstruction")
            except (ValueError, KeyError, TypeError) as error:
                self.pipeline.transition(cid, "Failed", {"reason": str(error)})
        self.pipeline.materialize(cid)

    def retry_storage(self):
        with self.lock:
            self.preclaim.clear()
            self.recovery_backoff.clear()
            self.errors.clear()

    def run(self, cid):
        if not self.pipeline.reconstruction_requested(cid):
            return
        active = {"RESOLVING", "RENDERING", "VERIFYING"}
        try:
            self.pipeline.transition(cid, "Resolving")
            if self.reconstruction:
                from tmo.infrastructure.v5_snapshots import BlockedReason
                result = self.reconstruction.perform(cid)
                if isinstance(result, BlockedReason):
                    details = {"reason": result.reason, "reason_code": result.reason_code,
                               "missing_inputs": list(result.missing_inputs)}
                    if result.semantic_diagnostic is not None:
                        details["semantic_evolution_diagnostic"] = result.semantic_diagnostic
                    self.pipeline.transition(cid, "Blocked", details)
                return
            reason = self.resolve(cid)
            self.pipeline.transition(cid, "Blocked", {"reason": str(reason)})
        except TimeoutError:
            if self.pipeline.state(cid) in active:
                self.pipeline.transition(cid, "Failed", {"reason": "Processing deadline exceeded"})
            else:
                raise
        except (OSError, sqlite3.OperationalError) as error:
            if self.pipeline.state(cid) in active:
                if self.reconstruction and self.reconstruction.recover_one(cid):
                    return
                self.pipeline.retry_or_fail(cid, type(error).__name__)
            else:
                raise
        except Exception as error:
            if self.pipeline.state(cid) in active:
                self.pipeline.transition(cid, "Failed", {"reason": str(error) if isinstance(error, ValueError) else type(error).__name__})
            else:
                raise

    def close(self, *, wait=False):
        self.closed = True
        self.pool.shutdown(wait=wait, cancel_futures=True)
