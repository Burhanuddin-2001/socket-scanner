import socket, random, time, sys
random.seed(2026)
socks=[]; ports=[]
for p in random.sample(range(1025,10001),200):
    if len(ports)==25: break
    s=socket.socket()
    try: s.bind(("127.0.0.1",p)); s.listen(64)
    except OSError: s.close(); continue
    socks.append(s); ports.append(p)
open("listener_ports.txt","w").write(",".join(map(str,sorted(ports))))
print("listening",sorted(ports),flush=True)
time.sleep(int(sys.argv[1]))
