"""Single-worker reconstruction queue. Phase 3 supplies the rendering implementation."""
from concurrent.futures import ThreadPoolExecutor
from threading import Lock


class ReconstructionWorker:
    def __init__(self, pipeline, resolve=None):
        self.pipeline = pipeline
        self.resolve = resolve or (lambda cid: "No verified target snapshot registered")
        self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tmo-reconstruction")
        self.pending = {}
        self.lock = Lock()
        self.closed = False

    def poll(self):
        if self.closed:
            return
        with self.lock:
            for cid, future in list(self.pending.items()):
                if future.done():
                    future.result()
                    del self.pending[cid]
            if self.pending:
                return
            for event in self.pipeline.events():
                cid = event.aggregate_id
                if event.event_type == "V5ReconstructionRequested" and self.pipeline.state(cid) == "REQUESTED":
                    self.pending[cid] = self.pool.submit(self.run, cid)
                    break

    def run(self, cid):
        self.pipeline.transition(cid, "Resolving")
        try:
            reason = self.resolve(cid)
        except Exception as error:
            self.pipeline.transition(cid, "Failed", {"reason": type(error).__name__})
        else:
            self.pipeline.transition(cid, "Blocked", {"reason": str(reason)})

    def close(self, *, wait=False):
        self.closed = True
        self.pool.shutdown(wait=wait, cancel_futures=True)

