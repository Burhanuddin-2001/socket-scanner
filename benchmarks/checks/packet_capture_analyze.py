"""Read packet_capture.pcapng (from pktmon) and list TCP packets per local port: time, direction, flags.
Usage: py -3.14 packet_capture_analyze.py packet_capture.pcapng"""
import struct, sys
from collections import defaultdict
data = open(sys.argv[1], "rb").read()
pos, pkts, tsres = 0, [], {}
iface = 0
while pos + 12 <= len(data):
    btype, blen = struct.unpack_from("<II", data, pos)
    body = data[pos + 8: pos + blen - 4]
    if btype == 1:  # interface description: link type
        tsres[iface] = struct.unpack_from("<H", body, 0)[0]; iface += 1
    elif btype == 6:  # enhanced packet block
        ifid, th, tl, caplen, _ = struct.unpack_from("<IIIII", body, 0)
        t = ((th << 32) | tl) / 1e6
        pkts.append((ifid, t, body[20:20 + caplen]))
    pos += blen
flows = defaultdict(list)
seen = set()
for ifid, t, f in pkts:
    # pktmon on Wi-Fi logs 802.11 frames: the IPv4 packet follows the LLC/SNAP header aa aa 03 00 00 00 08 00
    snap = f.find(b"\xaa\xaa\x03\x00\x00\x00\x08\x00")
    if snap >= 0:
        ip = f[snap + 8:]
    elif f[12:14] == b"\x08\x00":
        ip = f[14:]
    else:
        continue
    if len(ip) < 20 or ip[0] >> 4 != 4 or ip[9] != 6:
        continue
    ihl = (ip[0] & 15) * 4
    src, dst = ".".join(map(str, ip[12:16])), ".".join(map(str, ip[16:20]))
    tcp = ip[ihl:]
    sp, dp, seq = struct.unpack_from("!HHI", tcp, 0)
    fl = tcp[13]
    flags = "".join(n for b, n in ((2, "SYN"), (16, "ACK"), (4, "RST"), (1, "FIN")) if fl & b)
    key = (src, dst, sp, dp, seq, fl, round(t, 4))
    if key in seen:   # pktmon can log one packet at more than one point
        continue
    seen.add(key)
    local = sp if dst == "192.168.0.140" else dp
    flows[local].append((t, "out" if dst == "192.168.0.140" else "in ", flags))
for local in sorted(flows):
    ev = sorted(flows[local]); t0 = ev[0][0]
    syn = sum(1 for e in ev if e[1] == "out" and e[2] == "SYN")
    rst = sum(1 for e in ev if e[1] == "in " and "RST" in e[2])
    print(f"local port {local}: {syn} SYN sent, {rst} RST received, last packet at {ev[-1][0]-t0:.3f} s")
    for t, d, fl in ev:
        print(f"    {t - t0:7.3f} s  {d}  {fl}")
