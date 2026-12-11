"""Re-measure with TargetPortScanner v1.1 (commit b989422) two results that the first series
measured only with v1.0 (11 Dec 2026, mains power checked before and after every run):
  profile  cProfile of v1.1, 127.0.0.1, ports 1-10,000, 50-port test listener, 3 runs
  silent   v1.1 on the unassigned address 192.168.0.250, ports 1-65,535, 5 runs (ARP checked)
Same harness as bench.py: one child process per run (run_one.py, Python 3.14), same watchdog
limits, 5 s pauses. Usage: py -3.12 rerun_v11.py
"""
import ctypes, json, os, subprocess, time
from datetime import datetime
import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "raw"); LOGS = os.path.join(RAW, "logs_rerun_v11")
RUNS = os.path.join(RAW, "runs_rerun_v11.jsonl")
PY314 = os.path.join(os.environ["LOCALAPPDATA"], "Python", "pythoncore-3.14-64", "python.exe")
LOCAL_IP, SILENT_IP = "127.0.0.1", "192.168.0.250"
LIMIT_PRIVATE, LIMIT_SYS_AVAIL, LIMIT_WALL = 3 * 1024 ** 3, 1 * 1024 ** 3, 30 * 60
V11 = ["--repo", "socket-scanner-v1.1"]

def now(): return datetime.now().astimezone().isoformat(timespec="seconds")
def listening(all_ips=False):
    return sorted({c.laddr.port for c in psutil.net_connections(kind="tcp4") if c.status == psutil.CONN_LISTEN
                   and (all_ips or c.laddr.ip in ("0.0.0.0", "127.0.0.1"))})
def arp(ip):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"$n = Get-NetNeighbor -IPAddress {ip} -ErrorAction SilentlyContinue; "
                          f"if ($n) {{ \"$($n.State)\" }}"], capture_output=True, text=True).stdout.split()
    return out[0] if out else "none"
def power():
    b = psutil.sensors_battery(); return b.power_plugged if b else None

def run_child(cmd, run_id):
    op, ep = os.path.join(LOGS, f"{run_id}.stdout.txt"), os.path.join(LOGS, f"{run_id}.stderr.txt")
    t0 = time.perf_counter()
    with open(op, "w") as fo, open(ep, "w") as fe:
        p = subprocess.Popen(cmd, stdout=fo, stderr=fe, cwd=HERE); ps = psutil.Process(p.pid)
        wd = {"max_private_mb": 0.0, "max_threads": 0, "min_sys_avail_mb": float("inf"), "killed": None}
        while p.poll() is None:
            try:
                wd["max_private_mb"] = max(wd["max_private_mb"], ps.memory_info().private / 2 ** 20)
                wd["max_threads"] = max(wd["max_threads"], ps.num_threads())
            except psutil.Error: pass
            avail = psutil.virtual_memory().available; wd["min_sys_avail_mb"] = min(wd["min_sys_avail_mb"], avail / 2 ** 20)
            if wd["max_private_mb"] * 2 ** 20 > LIMIT_PRIVATE: wd["killed"] = "private memory over 3 GB"
            elif avail < LIMIT_SYS_AVAIL: wd["killed"] = "PC free memory under 1 GB"
            elif time.perf_counter() - t0 > LIMIT_WALL: wd["killed"] = "wall time over 30 min"
            if wd["killed"]: p.kill(); break
            time.sleep(0.25)
        p.wait()
    wd["outer_wall_s"] = time.perf_counter() - t0
    lines = [l for l in open(op).read().splitlines() if l.strip()]
    return p.returncode, (json.loads(lines[-1]) if lines else None), wd, open(ep).read()[-2000:]

def main():
    os.makedirs(LOGS, exist_ok=True)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    excl = os.path.join(RAW, "rerun_v11_listener_exclude.json"); json.dump(listening(True), open(excl, "w"))
    lp = os.path.join(RAW, "rerun_v11_listener_ports.json")
    if os.path.exists(lp): os.remove(lp)
    lst = subprocess.Popen([PY314, os.path.join(HERE, "listener.py"), "--out", lp, "--exclude", excl])
    while not os.path.exists(lp): time.sleep(0.2)
    time.sleep(0.5); test_ports = json.load(open(lp))
    plan = [("profile", LOCAL_IP, 10000, r, ["--profile", os.path.join(RAW, f"profile_v11_10000_r{r}.txt")]) for r in range(1, 4)] + \
           [("silent", SILENT_IP, 65535, r, []) for r in range(1, 6)]
    for phase, target, n, rep, extra in plan:
        if phase == "silent" and lst is not None: lst.kill(); lst = None
        run_id = f"rerun_v11_{phase}_{n}_r{rep}"
        arpstate = None
        if phase == "silent":
            arpstate = arp(target)
            if arpstate in ("Reachable", "Stale", "Delay", "Probe", "Permanent"):
                print(f"STOP {run_id}: a device answers at {target} (ARP {arpstate})", flush=True); break
        if not power():
            print(f"STOP {run_id}: laptop is on battery", flush=True); break
        bg = psutil.cpu_percent(interval=1.0)
        cmd = [PY314, os.path.join(HERE, "run_one.py"), "--impl", "async", "--target", target, "--ports", str(n)] + V11 + extra
        started = now(); print(f"{started} {run_id} ...", flush=True)
        code, child, wd, err = run_child(cmd, run_id)
        found = set(child["open_ports"]) if child else set(); in_range = {p for p in test_ports if p <= n} if phase == "profile" else set()
        rec = {"run_id": run_id, "phase": phase, "target": target, "impl": "async", "n_ports": n, "rep": rep, "started_at": started,
               "power_plugged_before": True, "power_plugged_after": power(),
               "cmd": [os.path.basename(c) if os.sep in c else c for c in cmd], "exit_code": code, "background_cpu_percent": bg,
               "arp_state_before": arpstate, "watchdog": wd, "child": child, "stderr_tail": err,
               "test_ports_in_range": sorted(in_range), "test_ports_found": sorted(found & in_range), "test_ports_missed": sorted(in_range - found)}
        open(RUNS, "a").write(json.dumps(rec) + "\n")
        print(f"   wall={child and round(child['wall_s'], 2)} found_test={len(rec['test_ports_found'])}/{len(in_range)} "
              f"summary={child and (child.get('extra') or {}).get('summary')} error={child and child['error']} killed={wd['killed']} cpu_before={bg}%", flush=True)
        time.sleep(5)
    if lst is not None: lst.kill()
    print("DONE", now(), flush=True)

if __name__ == "__main__": main()
