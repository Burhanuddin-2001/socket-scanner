"""BASELINE FOR COMPARISON ONLY. This file is NOT part of TargetPortScanner.

It was written only for the benchmark in the report. It contains two simple
blocking TCP connect scanners:

  scan_thread_per_port  one thread per port (the first approach the README
                        describes: "spawning threads for every port")
  scan_pool             a fixed pool of worker threads (ThreadPoolExecutor)

Both use a blocking socket with a 7.5 s timeout, the same deadline that
Target_scanner.py uses, and call a port open when connect_ex() returns 0.
"""
import socket
import threading
from concurrent.futures import ThreadPoolExecutor

TIMEOUT = 7.5


def probe(ip, port):
    """Return connect_ex() result code, or 'OSError:<errno>' if the socket call raises."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(TIMEOUT)
            return s.connect_ex((ip, port))
    except OSError as e:
        return f"OSError:{e.errno}"


def scan_thread_per_port(ip, ports):
    codes = {}

    def work(p):
        codes[p] = probe(ip, p)

    threads, start_error, max_active = [], None, 0
    for i, p in enumerate(ports):
        t = threading.Thread(target=work, args=(p,), daemon=True)
        try:
            t.start()
        except RuntimeError as e:  # "can't start new thread"
            start_error = f"{type(e).__name__}: {e} (after {len(threads)} threads)"
            break
        threads.append(t)
        if i % 256 == 0:
            max_active = max(max_active, threading.active_count())
    max_active = max(max_active, threading.active_count())
    for t in threads:
        t.join()
    return codes, {"threads_started": len(threads), "thread_start_error": start_error,
                   "max_active_threads_sampled": max_active}


def scan_pool(ip, ports, workers=400):
    with ThreadPoolExecutor(max_workers=workers) as ex:
        codes = dict(zip(ports, ex.map(lambda p: probe(ip, p), ports)))
    return codes, {"pool_workers": workers}
