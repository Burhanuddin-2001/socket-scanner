"""Error code of a non-blocking connect to 127.0.0.1:137 on Windows, with fast refusal
(TCP_NOSYNRETRIES = 1) off and on, and of a normal closed port (127.0.0.1:1) for comparison.
Nmap 7.993 reports port 137 as "filtered (admin-prohibited)"; TargetPortScanner counts it as
closed. Usage: py -3.14 port137_test.py > port137_test_output.txt
"""
import platform
import select
import socket
import sys
import time

TCP_NOSYNRETRIES = 9  # Windows SDK, ws2ipdef.h


def attempt(port, fast):
    s = socket.socket()
    s.setblocking(False)
    if fast:
        s.setsockopt(socket.IPPROTO_TCP, TCP_NOSYNRETRIES, 1)
    t = time.perf_counter()
    rc = s.connect_ex(("127.0.0.1", port))
    select.select([], [s], [s], 7.5)
    err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
    s.close()
    return rc, err, time.perf_counter() - t


print(f"python {sys.version.split()[0]}, {platform.platform()}")
for port in (137, 1):
    for fast in (False, True):
        rc, err, dt = attempt(port, fast)
        print(f"port={port} fast_refusal={fast} connect_ex={rc} SO_ERROR={err} after {dt:.3f} s")
