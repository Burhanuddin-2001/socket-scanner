"""Test listener for the benchmark. Binds 127.0.0.1 only.

Opens 50 TCP ports with a fixed random seed:
  10 ports in 1-1000, 15 in 1001-10000, 25 in 10001-65535,
so every scan size (1,000 / 10,000 / 65,535) contains known open ports.
Ports that are busy, excluded or refused by Windows are skipped.
Every connection is accepted and closed at once.
The opened ports are written to --out as JSON. Runs until it is killed.
"""
import argparse
import json
import random
import selectors
import socket

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--exclude", required=True, help="JSON file with ports to skip")
ap.add_argument("--seed", type=int, default=2026)
a = ap.parse_args()

with open(a.exclude) as f:
    exclude = set(json.load(f))

rng = random.Random(a.seed)
sel = selectors.DefaultSelector()
opened = []
for lo, hi, count in [(1, 1000, 10), (1001, 10000, 15), (10001, 65535, 25)]:
    got = 0
    while got < count:
        port = rng.randint(lo, hi)
        if port in exclude or port in opened:
            continue
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            s.bind(("127.0.0.1", port))
            s.listen(128)
        except OSError:
            s.close()
            exclude.add(port)
            continue
        s.setblocking(False)
        sel.register(s, selectors.EVENT_READ)
        opened.append(port)
        got += 1

with open(a.out, "w") as f:
    json.dump(sorted(opened), f)

while True:
    for key, _ in sel.select():
        try:
            conn, _ = key.fileobj.accept()
            conn.close()
        except OSError:
            pass
