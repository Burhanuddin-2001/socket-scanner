import subprocess, time, sys, xml.etree.ElementTree as ET, collections, psutil
N=r"C:\Program Files (x86)\Nmap\nmap.exe"
extra=sys.argv[2:] ; tag=sys.argv[1]
want=set(map(int,open("listener_ports.txt").read().split(",")))
t=time.perf_counter()
p=subprocess.Popen([N,"-sT","-Pn","-n","-p1-10000","--reason","-oX",f"out_{tag}.xml",*extra,"127.0.0.1"],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
pp=psutil.Process(p.pid); peak=0
while p.poll() is None:
    try: peak=max(peak,pp.memory_info().peak_wset)
    except Exception: pass
    time.sleep(0.2)
wall=time.perf_counter()-t
r=ET.parse(f"out_{tag}.xml").getroot()
st=collections.Counter(); opn=set()
for port in r.iter("port"):
    s=port.find("state").get("state"); st[s]+=1
    if s=="open": opn.add(int(port.get("portid")))
eps=r.find(".//extraports")
for e in r.iter("extraports"): st[e.get("state")]+=int(e.get("count"))
print(f"{tag} wall={wall:.1f}s peakMB={peak/2**20:.1f} states={dict(st)} listener_found={len(want&opn)}/{len(want)} other_open={sorted(opn-want)}",flush=True)
