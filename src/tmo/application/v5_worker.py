"""Single-worker reconstruction queue. Phase 3 supplies the rendering implementation."""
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
        self.errors = []
        self.recovery = set()
        self.preclaim = {}
        self.recovery_backoff = {}
        self.lock = Lock()
        self.closed = False

    def poll(self):
        if self.closed:
            return
        with self.lock:
            for cid, future in list(self.pending.items()):
                if future.done():
                    del self.pending[cid]
                    try:
                        future.result()
                    except Exception as error:
                        self.errors = (self.errors + [type(error).__name__])[-10:]
                        self.recovery.add(cid)
            for cid in tuple(self.recovery):
                if time.monotonic() < self.recovery_backoff.get(cid, (0, 0))[1]:
                    continue
                try:
                    state = self.pipeline.state(cid)
                    if state in {"RESOLVING", "RENDERING", "VERIFYING"}:
                        if self.reconstruction:
                            try:
                                if self.reconstruction.recover_one(cid):
                                    self.recovery.remove(cid)
                                    continue
                            except (ValueError, KeyError, TypeError) as error:
                                self.pipeline.transition(cid, "Failed", {"reason": str(error)})
                                self.recovery.remove(cid)
                                continue
                        self.pipeline.retry_or_fail(cid, "Worker interrupted")
                    elif state in {"REQUESTED", "RETRY_WAIT"}:
                        count = self.preclaim.get(cid, (0, 0))[0] + 1
                        deadline = time.monotonic() + ((1, 4)[count-1] if count < 3 else float("inf"))
                        self.preclaim[cid] = (count, deadline)
                        if count >= 3:
                            self.errors = (self.errors + ["Storage retry paused; use Retry storage"])[-10:]
                    self.recovery.remove(cid)
                    self.recovery_backoff.pop(cid, None)
                except (OSError, sqlite3.Error) as error:
                    count = self.recovery_backoff.get(cid, (0, 0))[0] + 1
                    delay = (1, 4)[count-1] if count < 3 else float("inf")
                    self.recovery_backoff[cid] = (count, time.monotonic()+delay)
                    self.errors = (self.errors + ["Recovery paused: " + type(error).__name__ if count >= 3
                                                  else type(error).__name__])[-10:]
            if self.pending:
                return
            try:
                for event in self.pipeline.events():
                    cid = event.aggregate_id
                    if time.monotonic() < self.preclaim.get(cid, (0, 0))[1]:
                        continue
                    if event.event_type == "V5ReconstructionRequested" and self.pipeline.ready(cid):
                        self.pending[cid] = self.pool.submit(self.run, cid)
                        break
            except (OSError, sqlite3.Error) as error:
                self.errors = (self.errors + [type(error).__name__])[-10:]

    def retry_storage(self):
        with self.lock:
            self.preclaim.clear()
            self.recovery_backoff.clear()
            self.errors.clear()

    def run(self, cid):
        active = {"RESOLVING", "RENDERING", "VERIFYING"}
        try:
            self.pipeline.transition(cid, "Resolving")
            if self.reconstruction:
                from tmo.infrastructure.v5_snapshots import BlockedReason
                result = self.reconstruction.perform(cid)
                if isinstance(result, BlockedReason):
                    self.pipeline.transition(cid, "Blocked", {"reason": result.reason})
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
