"""Bug checks for Target_scanner.py. Targets 127.0.0.1 / ::1 only.
The scanner file is imported unchanged from the clone.
Usage: py -3.12 bugcheck.py   (or -3.14)
"""
import io, os, select, socket, sys, time, traceback, contextlib

REPO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "socket-scanner")
sys.path.insert(0, os.path.abspath(REPO))
import Target_scanner as ts  # noqa: E402

print("python", sys.version.split()[0])
print("time.time resolution", time.get_clock_info("time").resolution)


def check(name, fn):
    buf = io.StringIO()
    t0 = time.perf_counter()
    try:
        with contextlib.redirect_stdout(buf):
            fn()
        result = "OK"
    except BaseException as e:
        result = f"EXCEPTION {type(e).__name__}: {e}"
    dt = time.perf_counter() - t0
    out = buf.getvalue().strip().replace("\n", " | ")
    print(f"[{name}] {result} | {dt:.2f}s | stdout: {out[:200]}")


# 1. Heap ties: many sockets get the same time.time()+7.5 deadline.
def heap_tie():
    with ts.TargetScanner("127.0.0.1") as s:
        s.run_async_scan(list(range(40000, 40050)))
check("50 closed ports on 127.0.0.1", heap_tie)

# 2. IPv6 address passes ipaddress.ip_address() in main, but socket is AF_INET.
def ipv6():
    with ts.TargetScanner("::1") as s:
        s.run_async_scan([40000])
check("IPv6 ::1", ipv6)

# 3. Port above 65535 passes ports_input().
check("ports_input('70000')", lambda: print(ts.ports_input("70000")))
def big_port():
    with ts.TargetScanner("127.0.0.1") as s:
        s.run_async_scan([70000])
check("scan port 70000", big_port)

# 4. Bad input raises ValueError; main() does not catch it.
check("ports_input('80,')", lambda: print(ts.ports_input("80,")))

# 5. select() limit on Windows (CPython FD_SETSIZE).
def fd_limit(n):
    socks = []
    try:
        for _ in range(n):
            s = socket.socket(); s.setblocking(False); socks.append(s)
        select.select([], socks, socks, 0)
    finally:
        for s in socks: s.close()
check("select() with 512 sockets", lambda: fd_limit(512))
check("select() with 513 sockets", lambda: fd_limit(513))

# 6. Time for one non-blocking connect to a closed loopback port.
def closed_latency():
    s = socket.socket(); s.setblocking(False)
    t0 = time.perf_counter()
    s.connect_ex(("127.0.0.1", 40001))
    _, w, x = select.select([], [s], [s], 10)
    err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
    print(f"closed port answered after {time.perf_counter()-t0:.3f}s, SO_ERROR={err}")
    s.close()
check("closed-port latency", closed_latency)
