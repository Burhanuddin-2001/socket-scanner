"""Re-run on mains power (11 Dec 2026) of two Table 1 row groups of the first series.
Same method as bench.py: one child process per run (run_one.py,
Python 3.14), same watchdog limits, 5 rounds, program order rotated each round, 5 s pauses.
  group local: 127.0.0.1, ports 1-10,000, 50-port test listener (listener.py, seed 2026)
  group lan:   192.168.0.140 (LAN PC), ports 1-65,535, MAC checked before every run
TargetPortScanner = v1.1 (commit b989422), fast refusal off. Usage: py -3.12 rerun_mains.py LAN_MAC
"""
import ctypes, json, os, subprocess, sys, time
from datetime import datetime
import psutil

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "raw"); LOGS = os.path.join(RAW, "logs_rerun_mains")
RUNS = os.path.join(RAW, "runs_rerun_mains.jsonl")
PY314 = os.path.join(os.environ["LOCALAPPDATA"], "Python", "pythoncore-3.14-64", "python.exe")
LAN_IP, LOCAL_IP, LAN_MAC = "192.168.0.140", "127.0.0.1", sys.argv[1].upper()
LIMIT_PRIVATE, LIMIT_SYS_AVAIL, LIMIT_WALL = 3 * 1024 ** 3, 1 * 1024 ** 3, 30 * 60
IMPLS = [("async", ["--repo", "socket-scanner-v1.1"]), ("pool", []), ("threads", [])]

def now(): return datetime.now().astimezone().isoformat(timespec="seconds")
def rotate(x, k): k %= len(x); return x[k:] + x[:k]
def listening(all_ips=False):
    return sorted({c.laddr.port for c in psutil.net_connections(kind="tcp4") if c.status == psutil.CONN_LISTEN
                   and (all_ips or c.laddr.ip in ("0.0.0.0", "127.0.0.1"))})
def arp(ip):
    out = subprocess.run(["powershell", "-NoProfile", "-Command", f"$n = Get-NetNeighbor -IPAddress {ip} -ErrorAction SilentlyContinue; "
                          f"if ($n) {{ \"$($n.State) $($n.LinkLayerAddress)\" }}"], capture_output=True, text=True).stdout.split()
    return (out[0], out[1]) if len(out) == 2 else ("none", "")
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
    excl = os.path.join(RAW, "listener_exclude.json"); json.dump(listening(True), open(excl, "w"))
    lp = os.path.join(RAW, "listener_ports.json")
    if os.path.exists(lp): os.remove(lp)
    lst = subprocess.Popen([PY314, os.path.join(HERE, "listener.py"), "--out", lp, "--exclude", excl])
    while not os.path.exists(lp): time.sleep(0.2)
    time.sleep(0.5); test_ports = json.load(open(lp))
    plan = [("local", LOCAL_IP, i, 10000, r) for r in range(1, 6) for i in rotate(IMPLS, r - 1)] + \
           [("lan", LAN_IP, i, 65535, r) for r in range(1, 6) for i in rotate(IMPLS, r - 1)]
    for phase, target, (impl, extra), n, rep in plan:
        if phase == "lan" and lst is not None: lst.kill(); lst = None
        run_id = f"rerun_{phase}_{impl}_{n}_r{rep}"
        arpstate = None
        if phase == "lan":
            subprocess.run(["ping", "-n", "1", "-w", "1000", target], capture_output=True)
            st, mac = arp(target); arpstate = st
            if mac.upper() != LAN_MAC:
                print(f"STOP {run_id}: LAN PC MAC check failed (asleep or address changed)", flush=True); break
        if not power():
            print(f"STOP {run_id}: laptop is on battery", flush=True); break
        sys_before = set(listening()) - set(test_ports) if phase == "local" else set()
        bg = psutil.cpu_percent(interval=1.0)
        cmd = [PY314, os.path.join(HERE, "run_one.py"), "--impl", impl, "--target", target, "--ports", str(n)] + extra
        started = now(); print(f"{started} {run_id} ...", flush=True)
        code, child, wd, err = run_child(cmd, run_id)
        sys_after = set(listening()) - set(test_ports) if phase == "local" else set()
        found = set(child["open_ports"]) if child else set(); in_range = {p for p in test_ports if p <= n} if phase == "local" else set()
        rec = {"run_id": run_id, "phase": phase, "target": target, "impl": impl, "n_ports": n, "rep": rep, "started_at": started,
               "power_plugged_before": True, "power_plugged_after": power(), "cmd": [os.path.basename(c) if os.sep in c else c for c in cmd],
               "exit_code": code, "background_cpu_percent": bg, "arp_state_before": arpstate, "watchdog": wd, "child": child, "stderr_tail": err,
               "test_ports_in_range": sorted(in_range), "test_ports_found": sorted(found & in_range), "test_ports_missed": sorted(in_range - found),
               "system_ports_found": sorted(found & (sys_before | sys_after)), "unexplained_open": sorted(found - in_range - sys_before - sys_after)}
        open(RUNS, "a").write(json.dumps(rec) + "\n")
        print(f"   wall={child and round(child['wall_s'], 2)} found_test={len(rec['test_ports_found'])}/{len(in_range)} "
              f"lan_open={sorted(found & {2001, 7069, 27001, 64008}) if phase == 'lan' else '-'} error={child and child['error']} "
              f"killed={wd['killed']} cpu_before={bg}%", flush=True)
        time.sleep(5)
    if lst is not None: lst.kill()
    print("DONE", now(), flush=True)

if __name__ == "__main__": main()
