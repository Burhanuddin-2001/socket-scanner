"""Does a Windows TCP socket option change how long a non-blocking connect takes
to fail? One socket per measurement. Targets: 127.0.0.1 (closed port) and the
unassigned LAN address 192.168.0.250 (no answer).
Options (ws2ipdef.h values): TCP_NOSYNRETRIES = 9, TCP_MAXRTMS = 14.
Usage: py -3.14 windows_retry_test.py
"""
import json
import select
import socket
import time

TCP_NOSYNRETRIES, TCP_MAXRTMS = 9, 14


def attempt(ip, port, opt=None, val=None, cap=30):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    set_err = None
    if opt is not None:
        try:
            s.setsockopt(socket.IPPROTO_TCP, opt, val)
        except OSError as e:
            set_err = f"OSError {e.errno}"
    s.setblocking(False)
    t0 = time.perf_counter()
    s.connect_ex((ip, port))
    _, w, x = select.select([], [s], [s], cap)
    dt = time.perf_counter() - t0
    err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) if (w or x) else None
    s.close()
    return {"ip": ip, "option": opt, "value": val, "setsockopt_error": set_err,
            "seconds": round(dt, 3), "answered": bool(w or x), "so_error": err}


rows = []
for opt, val in [(None, None), (TCP_NOSYNRETRIES, 1), (TCP_MAXRTMS, 100), (TCP_MAXRTMS, 500)]:
    for rep in range(3):
        rows.append(attempt("127.0.0.1", 40001 + rep, opt, val))
    rows.append(attempt("192.168.0.250", 80, opt, val))
for r in rows:
    print(json.dumps(r))
