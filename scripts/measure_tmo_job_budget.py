"""Run the packaged smoke under a Windows job memory limit on the build host."""
import argparse
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time


class BasicLimits(ctypes.Structure):
    _fields_ = [("process_time", ctypes.c_longlong), ("job_time", ctypes.c_longlong),
        ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t), ("active_limit", wintypes.DWORD),
        ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]


class IoCounters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_ulonglong) for name in
        ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]


class ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", BasicLimits), ("io", IoCounters), ("process_memory", ctypes.c_size_t),
        ("job_memory", ctypes.c_size_t), ("peak_process_memory", ctypes.c_size_t),
        ("peak_job_memory", ctypes.c_size_t)]

class Accounting(ctypes.Structure):
    _fields_ = [(name, ctypes.c_longlong) for name in
        ("user_time", "kernel_time", "period_user_time", "period_kernel_time")] + [
        (name, wintypes.DWORD) for name in
        ("page_faults", "total_processes", "active_processes", "terminated_processes")]

class StartupInfo(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("reserved", wintypes.LPWSTR),
        ("desktop", wintypes.LPWSTR), ("title", wintypes.LPWSTR),
        ("x", wintypes.DWORD), ("y", wintypes.DWORD), ("x_size", wintypes.DWORD),
        ("y_size", wintypes.DWORD), ("x_chars", wintypes.DWORD), ("y_chars", wintypes.DWORD),
        ("fill", wintypes.DWORD), ("flags", wintypes.DWORD), ("show", wintypes.WORD),
        ("reserved_size", wintypes.WORD), ("reserved_bytes", ctypes.c_void_p),
        ("stdin", wintypes.HANDLE), ("stdout", wintypes.HANDLE), ("stderr", wintypes.HANDLE)]

class ProcessInfo(ctypes.Structure):
    _fields_ = [("process", wintypes.HANDLE), ("thread", wintypes.HANDLE),
                ("pid", wintypes.DWORD), ("tid", wintypes.DWORD)]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--capture-test", action="store_true",
                        help="Run the source dispatcher Chromium test under the job limit")
    args = parser.parse_args()
    if os.name != "nt":
        raise SystemExit("Windows is required")
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    k.CreateJobObjectW.restype = wintypes.HANDLE
    k.CreateProcessW.argtypes = [wintypes.LPCWSTR, wintypes.LPWSTR, ctypes.c_void_p,
        ctypes.c_void_p, wintypes.BOOL, wintypes.DWORD, ctypes.c_void_p, wintypes.LPCWSTR,
        ctypes.POINTER(StartupInfo), ctypes.POINTER(ProcessInfo)]
    k.ResumeThread.argtypes = [wintypes.HANDLE]
    k.ResumeThread.restype = wintypes.DWORD
    k.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.WaitForSingleObject.restype = wintypes.DWORD
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    k.TerminateProcess.argtypes = [wintypes.HANDLE, wintypes.UINT]
    k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    k.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                            wintypes.DWORD, ctypes.c_void_p]
    k.CloseHandle.argtypes = [wintypes.HANDLE]

    def check(value):
        if not value:
            raise ctypes.WinError(ctypes.get_last_error())
        return value

    job = check(k.CreateJobObjectW(None, None))
    info = ProcessInfo()
    assigned = False
    try:
        limits = ExtendedLimits()
        limits.basic.flags = 0x200 | 0x2000  # JOB_MEMORY and KILL_ON_JOB_CLOSE
        limits.job_memory = 4 * 1024**3
        check(k.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
        exe = args.executable.resolve()
        started = datetime.now(timezone.utc).isoformat()
        with tempfile.TemporaryDirectory(prefix="tmo-budget-") as tmp:
            output = Path(tmp) / "smoke.json"
            start = time.monotonic()
            if args.capture_test:
                root = Path(__file__).resolve().parents[1]
                env = os.environ.copy()
                env["PYTHONPATH"] = os.pathsep.join((str(root / "src"), str(root / "tests")))
                env["TEMP"] = env["TMP"] = tmp
                command = [sys.executable, "-m", "unittest",
                    "integration.test_phase10_dispatcher.DispatcherAcceptance.test_capture_reconcile_reopen_and_reject_duplicate"]
                cwd = str(root)
            else:
                command = [str(exe), "--smoke", str(output)]
                cwd, env = None, None
            startup = StartupInfo()
            startup.cb = ctypes.sizeof(startup)
            command_line = ctypes.create_unicode_buffer(subprocess.list2cmdline(command))
            env_block = None if env is None else ctypes.create_unicode_buffer(
                "\0".join(f"{key}={value}" for key, value in sorted(env.items(), key=lambda p: p[0].upper())) + "\0\0")
            check(k.CreateProcessW(None, command_line, None, None, False, 0x4 | 0x400,
                env_block, cwd, ctypes.byref(startup), ctypes.byref(info)))
            check(k.AssignProcessToJobObject(job, info.process))
            assigned = True
            if k.ResumeThread(info.thread) == 0xFFFFFFFF:
                raise ctypes.WinError(ctypes.get_last_error())
            peak_disk = 0
            deadline = time.monotonic() + 60
            while True:
                wait = k.WaitForSingleObject(info.process, 100)
                size = 0
                for path in Path(tmp).rglob("*"):
                    try:
                        if path.is_file():
                            size += path.stat().st_size
                    except OSError:
                        pass  # Temporary files can disappear between samples.
                peak_disk = max(peak_disk, size)
                if wait == 0:
                    break
                if wait != 0x102 or time.monotonic() >= deadline:
                    raise RuntimeError("Job process did not exit within 60 seconds")
            exit_code = wintypes.DWORD()
            check(k.GetExitCodeProcess(info.process, ctypes.byref(exit_code)))
            code = exit_code.value
            check(k.QueryInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits), None))
            accounting = Accounting()
            check(k.QueryInformationJobObject(job, 1, ctypes.byref(accounting), ctypes.sizeof(accounting), None))
            smoke = json.loads(output.read_text(encoding="utf-8")) if output.exists() else {}
            passed = (assigned and code == 0 and limits.peak_job_memory > 0
                      and accounting.active_processes == 0
                      and (args.capture_test or smoke.get("status") == "PASS"))
            report = {"status": "PASS" if passed else "FAIL",
                "started_at_utc": started, "mode": "source_capture_test" if args.capture_test else "packaged_smoke",
                "source_head": subprocess.check_output(["git", "rev-parse", "HEAD"],
                    cwd=Path(__file__).resolve().parents[1], text=True).strip(),
                "executable_sha256": None if args.capture_test else hashlib.sha256(exe.read_bytes()).hexdigest(),
                "job_commit_limit_bytes": limits.job_memory, "peak_job_commit_bytes": limits.peak_job_memory,
                "job_cpu_seconds": (accounting.user_time + accounting.kernel_time) / 10_000_000,
                "job_active_processes_after_exit": accounting.active_processes,
                "assigned_before_resume": assigned,
                "peak_sampled_temporary_disk_bytes": peak_disk,
                "disk_sample_interval_ms": 100,
                "elapsed_seconds": time.monotonic() - start, "exit_code": code, "smoke": smoke,
                "scope": "Developer host with 4 GiB job commit limit. Source capture fixture or packaged smoke; not a 4 GiB Windows machine."}
            args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            if report["status"] != "PASS":
                raise SystemExit(1)
    finally:
        if info.process:
            # Also handles assignment failure while the process is suspended.
            if k.WaitForSingleObject(info.process, 0) == 0x102:
                k.TerminateProcess(info.process, 1)
                k.WaitForSingleObject(info.process, 10000)
            k.CloseHandle(info.process)
        if info.thread:
            k.CloseHandle(info.thread)
        k.CloseHandle(job)


if __name__ == "__main__":
    main()
