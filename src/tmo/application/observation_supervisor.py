"""Local observation supervisor. No startup tasks are installed implicitly.

The supervisor and worker have separate workspace locks. A supervisor may
adopt an already running worker after a supervisor crash. Readiness is
confirmed against the OS-backed lock owner, never a PID alone.
"""
import argparse
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
import time
from uuid import uuid4

from PySide6.QtCore import QCoreApplication, QLockFile
from tmo.infrastructure.v5_workspace import publish_metadata

LOG = logging.getLogger("tmo.observation.supervisor")


def _lock(root, name):
    lock = QLockFile(str(root / name))
    lock.setStaleLockTime(0)
    return lock


def _read(path):
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def _owner(root, kind):
    lock = _lock(root, "v5-observation-" + kind + ".lock")
    if lock.tryLock(0):
        lock.unlock()
        return None
    if lock.error() != QLockFile.LockError.LockFailedError:
        raise OSError("Cannot inspect observation ownership lock: " + str(lock.error()))
    try:
        pid, host, _ = lock.getLockInfo()
        state = _read(root / ("observation-" + kind + "-ready.json"))
        if state.get("pid") == pid and state.get("host") == host and state.get("instance_id"):
            return state
    except (ValueError, TypeError):
        pass
    return None


def _ready(root, kind, instance):
    lock = _lock(root, "v5-observation-" + kind + ".lock")
    pid, host, _ = lock.getLockInfo()
    state = {"pid": os.getpid(), "host": host, "instance_id": instance,
             "started_at_unix": time.time(), "kind": kind}
    publish_metadata(root / ("observation-" + kind + "-ready.json"), state)


def _clear_ready(root, kind, instance):
    path = root / ("observation-" + kind + "-ready.json")
    if _read(path).get("instance_id") == instance:
        try:
            path.unlink()
        except OSError:
            pass


def _stop_requested(root, kind, instance):
    return _read(root / ("observation-" + kind + "-stop.json")).get("instance_id") == instance


def _request_stop(root, kind, instance):
    publish_metadata(root / ("observation-" + kind + "-stop.json"), {"instance_id": instance})


def _command(mode, root):
    args = ["--observation-" + mode, "--workspace", str(root)]
    if getattr(sys, "frozen", False):
        return [sys.executable, *args], None
    env = os.environ.copy()
    src = str(Path(__file__).resolve().parents[2])
    env["PYTHONPATH"] = os.pathsep.join([src, env.get("PYTHONPATH", "")])
    return [sys.executable, "-m", "tmo.application.observation_supervisor", *args], env


def _spawn(mode, root, supervisor_instance=None):
    command, env = _command(mode, root)
    if supervisor_instance:
        env = dict(env or os.environ)
        env["TMO_SUPERVISOR_INSTANCE"] = supervisor_instance
    # Detached from GUI lifetime. The worker retains its own workspace lock.
    flags = 0
    options = {"stdin": subprocess.DEVNULL, "stdout": subprocess.DEVNULL,
               "stderr": subprocess.DEVNULL, "close_fds": True, "env": env}
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    else:
        options["start_new_session"] = True
    process = subprocess.Popen(command, creationflags=flags, **options)
    # Keep the Popen object alive until exit even when the caller is a GUI
    # that only needs the durable readiness handshake.
    Thread(target=process.wait, name="tmo-child-reaper", daemon=True).start()
    return process


def _logging(root, kind):
    folder = root / "logs"
    folder.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(folder / ("observation-" + kind + ".log"),
                                  maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(process)d %(levelname)s %(message)s"))
    LOG.addHandler(handler)
    LOG.setLevel(logging.INFO)


def worker_ready(root):
    """Return validated worker ownership metadata, or None if not ready."""
    root = Path(root).resolve()
    if not root.is_dir():
        return None
    return _owner(root, "worker")


def _close_logging():
    for handler in list(LOG.handlers):
        LOG.removeHandler(handler)
        handler.close()


def ensure_supervisor(root, timeout=15):
    """Return verified supervisor/worker readiness, or raise without claiming success."""
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    supervisor, worker = _owner(root, "supervisor"), _owner(root, "worker")
    if supervisor and worker:
        return {"supervisor": supervisor, "worker": worker}
    child = None if supervisor else _spawn("supervisor", root)
    deadline = time.monotonic() + max(0, timeout)
    while time.monotonic() < deadline:
        supervisor, worker = _owner(root, "supervisor"), _owner(root, "worker")
        if supervisor and worker:
            return {"supervisor": supervisor, "worker": worker}
        if child is not None and child.poll() not in (None, 2) and not supervisor:
            raise RuntimeError("Observation supervisor exited during startup; inspect workspace logs")
        time.sleep(0.05)
    raise TimeoutError("Observation supervisor did not confirm worker ownership")


def request_supervisor_stop(root):
    """Explicit operator shutdown. Does not cancel any durable observation."""
    root = Path(root).resolve()
    owner = _owner(root, "supervisor")
    if not owner:
        return False
    _request_stop(root, "supervisor", owner["instance_id"])
    return True


def run_worker(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    app = QCoreApplication.instance() or QCoreApplication([])
    own = _lock(root, "v5-observation-worker.lock")
    legacy = _lock(root, "v5-workspace.lock")
    if not own.tryLock(0):
        return 2
    instance = str(uuid4())
    try:
        if not legacy.tryLock(0):
            return 3  # Legacy GUI still owns this workspace.
        try:
            _logging(root, "worker")
            from tmo.application.v5_pipeline import CapturePipeline
            from tmo.application.v5_observation import ObservationWorker
            from tmo.application.v5_reconstruction import SnapshotReconstruction
            from tmo.application.v5_worker import ReconstructionWorker
            from tmo.infrastructure.sqlite_event_store import SQLiteEventStore
            pipeline = CapturePipeline(SQLiteEventStore(root / "tmo.sqlite3"), root)
            worker = ObservationWorker(pipeline)
            reconstruction = ReconstructionWorker(pipeline, reconstruction=SnapshotReconstruction(pipeline))
            try:
                reconstruction.start_recovery()
                worker.start_recovery()
                _ready(root, "worker", instance)
                LOG.info("Observation worker ready %s", instance)
                delay = 1
                supervisor_instance = os.environ.get("TMO_SUPERVISOR_INSTANCE")
                while not _stop_requested(root, "worker", instance):
                    if supervisor_instance and _stop_requested(root, "supervisor", supervisor_instance):
                        break
                    try:
                        pipeline.poll_schedule()
                        reconstruction.poll()
                        worker.poll()
                        delay = 1
                    except Exception:
                        LOG.exception("Observation poll failed; backing off")
                        delay = min(30, delay * 2)
                    time.sleep(delay)
            finally:
                _clear_ready(root, "worker", instance)
                try:
                    worker.close(wait=True)
                finally:
                    reconstruction.close(wait=True)
        finally:
            _close_logging()
            legacy.unlock()
    finally:
        own.unlock()
        del app
    return 0


def run_supervisor(root):
    root = Path(root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    app = QCoreApplication.instance() or QCoreApplication([])
    own = _lock(root, "v5-observation-supervisor.lock")
    if not own.tryLock(0):
        return 2
    instance = str(uuid4())
    try:
        _logging(root, "supervisor")
        _ready(root, "supervisor", instance)
        child = None
        failures = 0
        next_start = 0.0
        child_started = 0.0
        while not _stop_requested(root, "supervisor", instance):
            worker = _owner(root, "worker")
            if worker:
                failures = 0
            elif child is not None and child.poll() is None:
                if time.monotonic() - child_started > 30:
                    # A readiness race may exist. Never terminate a process
                    # that might have begun physical execution.
                    LOG.error("Worker startup timed out; requesting graceful stop")
                    _request_stop(root, "supervisor", instance)
                    return 3
            elif child is None or child.poll() is not None:
                if child is not None:
                    failures += 1
                    if failures >= 5:
                        LOG.error("Worker startup failed repeatedly; supervisor stopping")
                        return 3
                    LOG.warning("Worker exited with code %s", child.returncode)
                    child = None
                    next_start = time.monotonic() + min(30, 2 ** min(failures, 5))
                if time.monotonic() >= next_start:
                    child = _spawn("worker", root, instance)
                    child_started = time.monotonic()
                    LOG.info("Started observation worker pid=%s", child.pid)
            time.sleep(0.5)
        worker = _owner(root, "worker")
        if worker:
            _request_stop(root, "worker", worker["instance_id"])
        # A starting child also checks the supervisor stop token. Never
        # terminate it: it may have crossed the readiness boundary.
        # Shutdown is graceful; the worker lock remains held until work drains.
        return 0
    finally:
        _clear_ready(root, "supervisor", instance)
        _close_logging()
        own.unlock()
        del app


def main(argv=None):
    parser = argparse.ArgumentParser()
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--observation-supervisor", action="store_true")
    modes.add_argument("--observation-worker", action="store_true")
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args(argv)
    return run_supervisor(args.workspace) if args.observation_supervisor else run_worker(args.workspace)


if __name__ == "__main__":
    raise SystemExit(main())
