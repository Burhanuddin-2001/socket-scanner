"""Does a full listen backlog on Windows loopback answer (RST) or stay silent? 127.0.0.1 only."""
import socket, select, time
srv = socket.socket(); srv.bind(("127.0.0.1", 0)); srv.listen(1)   # never accept()
port = srv.getsockname()[1]
socks = []
for i in range(8):
    s = socket.socket(); s.setblocking(False); s.connect_ex(("127.0.0.1", port)); socks.append((i, s, time.perf_counter()))
pending = {s: (i, t) for i, s, t in socks}
deadline = time.perf_counter() + 10
while pending and time.perf_counter() < deadline:
    _, w, x = select.select([], list(pending), list(pending), 0.5)
    for s in set(w) | set(x):
        i, t = pending.pop(s)
        print(f"conn {i}: SO_ERROR={s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)} after {time.perf_counter()-t:.2f}s")
for s, (i, t) in pending.items():
    print(f"conn {i}: no answer after 10 s (silent)")
