"""Run ONE scan in this process and print one JSON line with the measurements.

  --impl async    TargetPortScanner: Target_scanner.py from the clone, imported unchanged,
                  called the same way as its __main__ block: TargetScanner(ip).run_async_scan(ports)
  --impl threads  baseline: one thread per port   (baseline_threads.py, NOT part of the project)
  --impl pool     baseline: 400-thread pool        (baseline_threads.py, NOT part of the project)
  --impl idle     no scan; measures the interpreter alone

Ports scanned are 1..N. Standard library only (runs on Python 3.14).
"""
import argparse
import contextlib
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
import re
import sys
import time
import traceback
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))


class PMC(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("PageFaultCount", wt.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def memory():
    """Windows GetProcessMemoryInfo for this process, in MB."""
    k32 = ctypes.WinDLL("kernel32")
    k32.GetCurrentProcess.restype = wt.HANDLE
    k32.K32GetProcessMemoryInfo.argtypes = [wt.HANDLE, ctypes.POINTER(PMC), wt.DWORD]
    pmc = PMC()
    pmc.cb = ctypes.sizeof(PMC)
    k32.K32GetProcessMemoryInfo(k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
    mb = 1024 * 1024
    return {"peak_working_set_mb": pmc.PeakWorkingSetSize / mb,
            "working_set_mb": pmc.WorkingSetSize / mb,
            "peak_private_mb": pmc.PeakPagefileUsage / mb,
            "peak_nonpaged_pool_kb": pmc.QuotaPeakNonPagedPoolUsage / 1024}


ap = argparse.ArgumentParser()
ap.add_argument("--impl", choices=["async", "threads", "pool", "idle"], required=True)
ap.add_argument("--target", required=True)
ap.add_argument("--ports", type=int, required=True, help="scan ports 1..N")
ap.add_argument("--batch", type=int, help="async only: pass this batch_size (the scanner's own parameter)")
ap.add_argument("--workers", type=int, default=400, help="pool only: number of worker threads")
ap.add_argument("--profile", help="async only: write cProfile stats (text) to this file")
ap.add_argument("--repo", default="socket-scanner",
                help="scanner folder next to bench/: socket-scanner (v1.0) or socket-scanner-v1.1")
ap.add_argument("--fast", action="store_true", help="v1.1 only: run_async_scan(..., fast_refusal=True)")
ap.add_argument("--nosyn", action="store_true",
                help="experiment: set TCP_NOSYNRETRIES=1 on every new socket (wrapper; scanner code unchanged)")
a = ap.parse_args()
sys.path.insert(0, os.path.join(os.path.dirname(HERE), a.repo))

if a.nosyn:
    import socket

    class _NoSynRetrySocket(socket.socket):
        """Experiment wrapper: Windows TCP_NOSYNRETRIES (ws2ipdef.h value 9) = 1 on each new socket."""
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self.setsockopt(socket.IPPROTO_TCP, 9, 1)

    socket.socket = _NoSynRetrySocket

if a.impl == "async":
    import Target_scanner
elif a.impl in ("threads", "pool"):
    import baseline_threads

ports = list(range(1, a.ports + 1))
res = {"impl": a.impl, "target": a.target, "n_ports": a.ports, "python": sys.version.split()[0],
       "batch": a.batch, "workers": a.workers if a.impl == "pool" else None, "nosyn": a.nosyn,
       "repo": a.repo, "fast": a.fast,
       "error": None, "traceback": None, "open_ports": [], "extra": {}}
mem_before = memory()
cpu0, t0 = os.times(), time.perf_counter()
try:
    if a.impl == "async":
        buf = io.StringIO()
        try:
            scanner = Target_scanner.TargetScanner(a.target)
            kwargs = {} if a.batch is None else {"batch_size": a.batch}
            if a.fast:
                kwargs["fast_refusal"] = True
            call = lambda: scanner.run_async_scan(ports, **kwargs)
            with contextlib.redirect_stdout(buf):
                if a.profile:
                    import cProfile
                    prof = cProfile.Profile()
                    prof.runcall(call)
                else:
                    call()
            if a.profile:
                import pstats
                with open(a.profile, "w") as pf:
                    pstats.Stats(prof, stream=pf).sort_stats("tottime").print_stats(20)
        finally:
            res["open_ports"] = sorted(int(p) for p in re.findall(r"Port (\d+) is Open\.", buf.getvalue()))
            m = re.search(r"Summary: open=(\d+) closed=(\d+) filtered=(\d+)", buf.getvalue())
            if m:
                res["extra"]["summary"] = dict(zip(("open", "closed", "filtered"), map(int, m.groups())))
    elif a.impl in ("threads", "pool"):
        if a.impl == "threads":
            codes, extra = baseline_threads.scan_thread_per_port(a.target, ports)
        else:
            codes, extra = baseline_threads.scan_pool(a.target, ports, workers=a.workers)
        res["open_ports"] = sorted(p for p, c in codes.items() if c == 0)
        extra["result_codes"] = {str(k): v for k, v in Counter(codes.values()).most_common()}
        extra["ports_without_result"] = len(ports) - len(codes)
        res["extra"] = extra
except BaseException as e:
    res["error"] = f"{type(e).__name__}: {e}"
    res["traceback"] = traceback.format_exc()
t1, cpu1 = time.perf_counter(), os.times()
res.update({"wall_s": t1 - t0,
            "cpu_user_s": cpu1.user - cpu0.user,
            "cpu_system_s": cpu1.system - cpu0.system,
            "mem_before_scan": mem_before,
            "mem_after_scan": memory()})
print(json.dumps(res))
