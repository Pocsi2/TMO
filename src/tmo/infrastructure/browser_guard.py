"""Cross-process browser serialization for a local TMO workspace."""
from contextlib import contextmanager
from pathlib import Path
from threading import Lock
import time

from PySide6.QtCore import QLockFile

_registry_lock = Lock()
_local_locks = {}


@contextmanager
def browser_guard(root, timeout=30):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    key = str(root).casefold()
    with _registry_lock:
        local = _local_locks.setdefault(key, Lock())
    deadline = time.monotonic() + max(0, timeout)
    if not local.acquire(timeout=max(0, timeout)):
        raise TimeoutError("Browser guard is busy")
    lock = QLockFile(str(root / "v5-browser.lock"))
    lock.setStaleLockTime(0)
    acquired = False
    try:
        while not (acquired := lock.tryLock(0)):
            if lock.error() != QLockFile.LockError.LockFailedError:
                raise OSError("Cannot acquire browser guard: " + str(lock.error()))
            if time.monotonic() >= deadline:
                raise TimeoutError("Browser guard is busy")
            time.sleep(min(0.05, max(0, deadline - time.monotonic())))
        yield
    finally:
        if acquired:
            lock.unlock()
        local.release()
