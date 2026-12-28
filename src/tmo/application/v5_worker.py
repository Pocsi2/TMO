"""Single-worker reconstruction queue. Phase 3 supplies the rendering implementation."""
from concurrent.futures import ThreadPoolExecutor
import sqlite3
import time
from threading import Lock


class ReconstructionWorker:
    def __init__(self, pipeline, resolve=None):
        self.pipeline = pipeline
        self.resolve = resolve or (lambda cid: "No verified target snapshot registered")
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-reconstruction")
        self.pending = {}
        self.errors = []
        self.recovery = set()
        self.preclaim = {}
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
                try:
                    state = self.pipeline.state(cid)
                    if state == "RESOLVING":
                        self.pipeline.retry_or_fail(cid, "Worker interrupted")
                    elif state in {"REQUESTED", "RETRY_WAIT"}:
                        count = self.preclaim.get(cid, (0, 0))[0] + 1
                        deadline = time.monotonic() + ((1, 4)[count-1] if count < 3 else float("inf"))
                        self.preclaim[cid] = (count, deadline)
                        if count >= 3:
                            self.errors = (self.errors + ["Storage retry paused; use Retry storage"])[-10:]
                    self.recovery.remove(cid)
                except (OSError, sqlite3.Error) as error:
                    self.errors = (self.errors + [type(error).__name__])[-10:]
                    return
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
            self.errors.clear()

    def run(self, cid):
        try:
            self.pipeline.transition(cid, "Resolving")
            reason = self.resolve(cid)
        except (OSError, sqlite3.OperationalError) as error:
            if self.pipeline.state(cid) == "RESOLVING":
                self.pipeline.retry_or_fail(cid, type(error).__name__)
            else:
                raise
        except Exception as error:
            if self.pipeline.state(cid) == "RESOLVING":
                self.pipeline.transition(cid, "Failed", {"reason": type(error).__name__})
            else:
                raise
        else:
            self.pipeline.transition(cid, "Blocked", {"reason": str(reason)})

    def close(self, *, wait=False):
        self.closed = True
        self.pool.shutdown(wait=wait, cancel_futures=True)
