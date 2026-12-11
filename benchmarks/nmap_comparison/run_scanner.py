# usage: run_scanner.py TAG TARGET PORTS FAST(y/n) KNOWN_OPEN_CSV
import subprocess, time, sys, re, psutil
tag,target,ports,fast,known=sys.argv[1:6]
want=set(map(int,known.split(",")))
PY=r"C:\Users\<user>\AppData\Local\Python\pythoncore-3.14-64\python.exe"
SRC=r"<nmapdir>\scanner_src\Target_scanner.py"
cpu=psutil.cpu_percent(interval=1); start=time.strftime('%H:%M:%S')
t=time.perf_counter()
p=subprocess.Popen([PY,"-I",SRC],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="cp1252",errors="replace")
pp=psutil.Process(p.pid)
p.stdin.write(f"{target}\n{ports}\n{fast}\n"); p.stdin.flush()
out=""; peak=0
for line in p.stdout:
    out+=line
    try: peak=max(peak,pp.memory_info().peak_wset)
    except Exception: pass
    if line.startswith("Summary:"):
        wall=time.perf_counter()-t
        break
p.stdin.write("\n"); p.stdin.flush(); p.wait(timeout=30)
opn={int(m) for m in re.findall(r"Port (\d+) is Open",out)}
summ=re.search(r"Summary: .*",out).group(0)
print(f"{tag} start={start} cpu_before={cpu}% target={target} fast={fast} wall={wall:.2f}s peakMB={peak/2**20:.1f} {summ} known_found={len(want&opn)}/{len(want)} other_open={sorted(opn-want)}",flush=True)
