# usage: run_nmap2.py TAG NMAP_EXE TARGET PORTS KNOWN_OPEN_CSV [extra nmap args...]
import subprocess, time, sys, xml.etree.ElementTree as ET, collections, psutil
tag,N,target,ports,known=sys.argv[1:6]; extra=sys.argv[6:]
want=set(map(int,known.split(",")))
out=f"out_{tag}.xml"
cpu=psutil.cpu_percent(interval=1); start=time.strftime('%H:%M:%S')
t=time.perf_counter()
p=subprocess.Popen([N,"-sT","-Pn","-n",f"-p{ports}","--reason","-oX",out,*extra,target],stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
pp=psutil.Process(p.pid); peak=0
while p.poll() is None:
    if time.perf_counter()-t>1800:
        p.kill(); p.wait()
        print(f"{tag} start={start} cpu_before={cpu}% target={target} STOPPED by 30-min watchdog",flush=True); sys.exit(0)
    try: peak=max(peak,pp.memory_info().peak_wset)
    except Exception: pass
    time.sleep(0.2)
wall=time.perf_counter()-t
err=p.stderr.read().decode(errors="replace").strip()
r=ET.parse(out).getroot()
st=collections.Counter(); opn=set()
for port in r.iter("port"):
    s=port.find("state").get("state"); st[s]+=1
    if s=="open": opn.add(int(port.get("portid")))
for e in r.iter("extraports"): st[e.get("state")]+=int(e.get("count"))
print(f"{tag} start={start} cpu_before={cpu}% target={target} wall={wall:.1f}s peakMB={peak/2**20:.1f} states={dict(st)} known_found={len(want&opn)}/{len(want)} other_open={sorted(opn-want)}" + (f" stderr={err[:200]!r}" if err else ""),flush=True)
