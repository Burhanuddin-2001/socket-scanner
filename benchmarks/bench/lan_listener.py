"""Run this on the LAN PC (192.168.0.140), not on the scanning PC.
Keeps the given TCP ports open until Ctrl+C. Every connection is accepted
and closed at once, so the ports stay open for every scan.
Usage: python lan_listener.py 2001 7069 27001 64008
"""
import selectors
import socket
import sys

sel = selectors.DefaultSelector()
for port in map(int, sys.argv[1:]):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.bind(("0.0.0.0", port))
    s.listen(128)
    s.setblocking(False)
    sel.register(s, selectors.EVENT_READ)
print("listening on", sys.argv[1:], "- press Ctrl+C to stop", flush=True)
try:
    while True:
        for key, _ in sel.select(timeout=1):
            try:
                conn, _ = key.fileobj.accept()
                conn.close()
            except OSError:
                pass
except KeyboardInterrupt:
    print("stopped")
