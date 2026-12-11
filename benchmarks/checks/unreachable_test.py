"""One non-blocking connect to an unassigned LAN address (no device). Shows how Windows reports it."""
import socket, select, sys, time
ip = sys.argv[1]
s = socket.socket(); s.setblocking(False)
t = time.perf_counter(); rc = s.connect_ex((ip, 80))
_, w, x = select.select([], [s], [s], 30)
dt = time.perf_counter() - t
print(f"{ip}:80 connect_ex={rc} answered={bool(w or x)} after {dt:.2f}s SO_ERROR={s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)}")
