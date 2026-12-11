"""Copies the socket loop of run_async_scan (Target_scanner.py lines 98-113) for one
chunk of 400 closed ports on 127.0.0.1 and counts how many deadlines are equal.
Equal deadlines make heapq compare two socket objects (TypeError).
Usage: py -3.12 deadline_ties.py   and   py -3.14 deadline_ties.py
"""
import json
import socket
import sys
import time

reps = []
for rep in range(1, 21):
    socks, deadlines = [], []
    t0 = time.perf_counter()
    for port in range(40000, 40400):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setblocking(False)
        s.connect_ex(("127.0.0.1", port))
        deadlines.append(time.time() + 7.5)
        socks.append(s)
    span_ms = (time.perf_counter() - t0) * 1000
    for s in socks:
        s.close()
    pairs_equal = sum(1 for a, b in zip(deadlines, deadlines[1:]) if a == b)
    reps.append({"rep": rep, "sockets": 400, "distinct_deadlines": len(set(deadlines)),
                 "consecutive_equal_pairs": pairs_equal, "loop_ms": round(span_ms, 2)})
    time.sleep(2.5)
print(json.dumps({"python": sys.version.split()[0],
                  "clock": time.get_clock_info("time").implementation,
                  "resolution_s": time.get_clock_info("time").resolution, "reps": reps}))
