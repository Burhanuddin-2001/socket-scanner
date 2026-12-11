"""Connect attempts to a closed port, for a packet capture (pktmon) running at the same time.

Usage: py -3.14 packet_capture_test.py 192.168.0.140 80
Makes 3 attempts with default options, then 3 with TCP_NOSYNRETRIES (9) = 1.
Prints one JSON line per attempt with the local port, so each attempt can be found in the capture.
"""
import json
import select
import socket
import sys
import time

ip, port = sys.argv[1], int(sys.argv[2])
for option in (None, 9):
    for rep in range(1, 4):
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if option is not None:
            s.setsockopt(socket.IPPROTO_TCP, option, 1)
        s.setblocking(False)
        t0 = time.perf_counter()
        s.connect_ex((ip, port))
        local_port = s.getsockname()[1]
        _, w, x = select.select([], [s], [s], 30)
        seconds = time.perf_counter() - t0
        err = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
        s.close()
        print(json.dumps({"option": option, "rep": rep, "local_port": local_port,
                          "seconds": round(seconds, 3), "so_error": err}), flush=True)
        time.sleep(3)
