"""Can a Windows listener with SO_CONDITIONAL_ACCEPT (0x3002) make a silent port on 127.0.0.1?
The listener never accepts. One client socket per measurement, 20 s cap.
Usage: py -3.14 conditional_accept_test.py
"""
import select
import socket
import time

SO_CONDITIONAL_ACCEPT = 0x3002

srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
srv.setsockopt(socket.SOL_SOCKET, SO_CONDITIONAL_ACCEPT, 1)
srv.bind(("127.0.0.1", 0))
srv.listen(16)
port = srv.getsockname()[1]
for nosyn in (False, True):
    c = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if nosyn:
        c.setsockopt(socket.IPPROTO_TCP, 9, 1)
    c.setblocking(False)
    t0 = time.perf_counter()
    c.connect_ex(("127.0.0.1", port))
    _, w, x = select.select([], [c], [c], 20)
    dt = time.perf_counter() - t0
    err = c.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) if (w or x) else None
    print(f"nosyn={nosyn}: answered={bool(w or x)} after {dt:.2f} s, SO_ERROR={err}")
    c.close()
