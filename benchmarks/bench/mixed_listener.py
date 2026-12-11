"""Silent ports for the mixed-target experiment. Binds 127.0.0.1 only.

Opens --count listening sockets with SO_CONDITIONAL_ACCEPT (0x3002) and never
accepts. Windows then sends no SYN-ACK, so connect() gets no answer: the port
behaves like a port behind a firewall that drops packets
(checks/conditional_accept_test_output.txt: no answer for 20 s).
Ports are chosen with a fixed seed in 1..--max, skipping the ports in --exclude.
Writes the port list to --out, then sleeps until it is killed.
"""
import argparse
import json
import random
import socket
import time

SO_CONDITIONAL_ACCEPT = 0x3002

ap = argparse.ArgumentParser()
ap.add_argument("--count", type=int, required=True)
ap.add_argument("--max", type=int, required=True)
ap.add_argument("--seed", type=int, required=True)
ap.add_argument("--exclude", required=True)
ap.add_argument("--out", required=True)
a = ap.parse_args()

with open(a.exclude) as f:
    exclude = set(json.load(f))
rng = random.Random(a.seed)
socks, ports = [], []
while len(ports) < a.count:
    port = rng.randint(1, a.max)
    if port in exclude:
        continue
    exclude.add(port)
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    s.setsockopt(socket.SOL_SOCKET, SO_CONDITIONAL_ACCEPT, 1)
    try:
        s.bind(("127.0.0.1", port))
        s.listen(1024)
    except OSError:
        s.close()
        continue
    socks.append(s)
    ports.append(port)

with open(a.out, "w") as f:
    json.dump(sorted(ports), f)
while True:
    time.sleep(3600)
