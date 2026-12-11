"""Benchmark orchestrator. Runs on Python 3.12 (uses psutil as a watchdog).
Every scan runs in its own child process on Python 3.14 (run_one.py).

Targets (nothing else is allowed):
  phase local   127.0.0.1, with listener.py holding 50 known open ports
  phase lan     192.168.0.140, my LAN PC (MAC <lan-pc-mac> checked before every run)
  phase silent  192.168.0.250, an unassigned LAN address (no device answers).
                Checked in the ARP table before every run. Never the router.

Usage (from this folder):
  py -3.12 bench.py --phase local
  py -3.12 bench.py --phase silent
  py -3.12 bench.py --phase lan local silent   (phases run in the given order)
Appends one JSON object per run to ../raw/runs.jsonl. A re-run skips finished runs.
"""
import argparse
import ctypes
import json
import os
import platform
import subprocess
import sys
import time
import winreg
from datetime import datetime

import psutil

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "raw")
LOGS = os.path.join(RAW, "logs")
PY314 = r"C:\Users\<user>\AppData\Local\Python\pythoncore-3.14-64\python.exe"
SIZES = [1000, 10000, 65535]
REPS = 5
LOCAL_IP = "127.0.0.1"
SILENT_IP = "192.168.0.250"
LAN_IP = "192.168.0.140"
LAN_MAC = "<lan-pc-mac>"
ROUTER_IP = "192.168.0.1"
ALLOWED = {LOCAL_IP, SILENT_IP, LAN_IP}
LIMIT_PRIVATE = 3 * 1024 ** 3      # kill a scan above 3 GB private memory
LIMIT_SYS_AVAIL = 1 * 1024 ** 3    # kill a scan if the PC has under 1 GB free
LIMIT_WALL = 30 * 60               # kill a scan after 30 min
RUNS = os.path.join(RAW, "runs.jsonl")


def now():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def rotate(items, k):
    k %= len(items)
    return items[k:] + items[:k]


def plan(phases):
    runs = []
    for phase in phases:
        if phase == "local":
            runs += [("local", LOCAL_IP, "idle", 0, r) for r in range(1, REPS + 1)]
        target = {"local": LOCAL_IP, "lan": LAN_IP, "silent": SILENT_IP}[phase]
        for r in range(1, REPS + 1):
            for n in SIZES:
                impls = ["async", "pool", "threads"]
                if phase == "silent":
                    impls = ["async", "threads"] + (["pool"] if n < 65535 else [])
                for impl in rotate(impls, r - 1):
                    runs.append((phase, target, impl, n, r))
    return runs


def system_info():
    k = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
    cpu = winreg.QueryValueEx(k, "ProcessorNameString")[0].strip()
    py314 = subprocess.run([PY314, "-c", "import sys;print(sys.version)"], capture_output=True, text=True).stdout.strip()
    bat = psutil.sensors_battery()
    return {"recorded_at": now(), "os": platform.platform(), "windows_build": sys.getwindowsversion().build,
            "cpu": cpu, "cores_physical": psutil.cpu_count(False), "cores_logical": psutil.cpu_count(True),
            "ram_gb": round(psutil.virtual_memory().total / 1024 ** 3, 2),
            "python_scans": py314, "python_harness": sys.version, "psutil": psutil.__version__,
            "power_plugged": bat.power_plugged if bat else None}


def listening_ports():
    """IPv4 TCP ports in LISTEN state on 0.0.0.0 or 127.0.0.1 (reachable via 127.0.0.1)."""
    return sorted({c.laddr.port for c in psutil.net_connections(kind="tcp4")
                   if c.status == psutil.CONN_LISTEN and c.laddr.ip in ("0.0.0.0", "127.0.0.1")})


def all_listening_ports():
    return sorted({c.laddr.port for c in psutil.net_connections(kind="tcp4") if c.status == psutil.CONN_LISTEN})


def arp_entry(ip):
    """(state, mac) of ip in the Windows neighbour (ARP) table."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          f"$n = Get-NetNeighbor -IPAddress {ip} -ErrorAction SilentlyContinue; "
                          f"if ($n) {{ \"$($n.State) $($n.LinkLayerAddress)\" }}"],
                         capture_output=True, text=True).stdout.split()
    return (out[0], out[1]) if len(out) == 2 else ("none", "")


def start_listener():
    """Start listener.py on 127.0.0.1; return (process, list of its 50 test ports)."""
    excl = os.path.join(RAW, "listener_exclude.json")
    with open(excl, "w") as f:
        json.dump(all_listening_ports(), f)
    lp = os.path.join(RAW, "listener_ports.json")
    if os.path.exists(lp):
        os.remove(lp)
    proc = subprocess.Popen([PY314, os.path.join(HERE, "listener.py"), "--out", lp, "--exclude", excl])
    while not os.path.exists(lp):
        time.sleep(0.2)
    time.sleep(0.5)
    with open(lp) as f:
        return proc, json.load(f)


def run_child(cmd, run_id, logs=None):
    logs = logs or LOGS
    out_path = os.path.join(logs, f"{run_id}.stdout.txt")
    err_path = os.path.join(logs, f"{run_id}.stderr.txt")
    t0 = time.perf_counter()
    with open(out_path, "w") as fo, open(err_path, "w") as fe:
        p = subprocess.Popen(cmd, stdout=fo, stderr=fe, cwd=HERE)
        ps = psutil.Process(p.pid)
        wd = {"max_private_mb": 0.0, "max_threads": 0, "min_sys_avail_mb": float("inf"), "killed": None}
        while p.poll() is None:
            try:
                wd["max_private_mb"] = max(wd["max_private_mb"], ps.memory_info().private / 2 ** 20)
                wd["max_threads"] = max(wd["max_threads"], ps.num_threads())
            except psutil.Error:
                pass
            avail = psutil.virtual_memory().available
            wd["min_sys_avail_mb"] = min(wd["min_sys_avail_mb"], avail / 2 ** 20)
            if wd["max_private_mb"] * 2 ** 20 > LIMIT_PRIVATE:
                wd["killed"] = "private memory over 3 GB"
            elif avail < LIMIT_SYS_AVAIL:
                wd["killed"] = "PC free memory under 1 GB"
            elif time.perf_counter() - t0 > LIMIT_WALL:
                wd["killed"] = "wall time over 30 min"
            if wd["killed"]:
                p.kill()
                break
            time.sleep(0.25)
        p.wait()
    wd["outer_wall_s"] = time.perf_counter() - t0
    with open(out_path) as f:
        lines = [ln for ln in f.read().splitlines() if ln.strip()]
    with open(err_path) as f:
        err = f.read()
    child = json.loads(lines[-1]) if lines else None
    return p.returncode, child, wd, err[-2000:]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", nargs="+", choices=["local", "lan", "silent"], required=True)
    a = ap.parse_args()
    os.makedirs(LOGS, exist_ok=True)
    # Keep the PC awake while this process runs (reset automatically when it exits).
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)

    with open(os.path.join(RAW, f"system_{datetime.now():%Y%m%d_%H%M%S}.json"), "w") as f:
        json.dump(system_info(), f, indent=2)

    done = set()
    if os.path.exists(RUNS):
        with open(RUNS) as f:
            for ln in f:
                d = json.loads(ln)
                done.add(d["run_id"])

    listener, test_ports = None, []
    for phase, target, impl, n, rep in plan(a.phase):
        assert target in ALLOWED and target != ROUTER_IP, target
        run_id = f"{phase}_{impl}_{n}_r{rep}"
        if run_id in done:
            continue
        if phase == "local" and listener is None:
            listener, test_ports = start_listener()
        if phase != "local" and listener is not None:
            listener.kill()
            listener = None
        arp = None
        if phase == "silent":
            arp = arp_entry(target)[0]
            if arp in ("Reachable", "Stale", "Delay", "Probe", "Permanent"):
                print(f"STOP: a device now answers at {target} (ARP {arp}). Silent phase stopped.", flush=True)
                break
        if phase == "lan":
            subprocess.run(["ping", "-n", "1", "-w", "1000", target], capture_output=True)
            state, mac = arp_entry(target)
            arp = f"{state} {mac}"
            if mac.upper() != LAN_MAC:
                print(f"SKIP: {target} has MAC '{mac}', expected {LAN_MAC} (PC asleep or address changed).", flush=True)
                continue

        sys_before = set(listening_ports()) - set(test_ports) if phase == "local" else set()
        bg_cpu = psutil.cpu_percent(interval=1.0)
        cmd = [PY314, os.path.join(HERE, "run_one.py"), "--impl", impl, "--target", target, "--ports", str(n)]
        started = now()
        print(f"{started} {run_id} ...", flush=True)
        code, child, wd, err = run_child(cmd, run_id)
        sys_after = set(listening_ports()) - set(test_ports) if phase == "local" else set()

        found = set(child["open_ports"]) if child else set()
        in_range = {p for p in test_ports if p <= n}
        rec = {"run_id": run_id, "phase": phase, "target": target, "impl": impl, "n_ports": n, "rep": rep,
               "started_at": started, "cmd": cmd, "exit_code": code, "background_cpu_percent": bg_cpu,
               "arp_state_before": arp, "watchdog": wd, "child": child, "stderr_tail": err,
               "test_ports_in_range": sorted(in_range),
               "test_ports_found": sorted(found & in_range),
               "test_ports_missed": sorted(in_range - found),
               "system_ports_in_range_stable": sorted(p for p in sys_before & sys_after if p <= n),
               "system_ports_found": sorted(found & (sys_before | sys_after)),
               "system_ports_missed": sorted(p for p in (sys_before & sys_after) - found if p <= n),
               "unexplained_open": sorted(found - in_range - sys_before - sys_after)}
        with open(RUNS, "a") as f:
            f.write(json.dumps(rec) + "\n")
        wall = child["wall_s"] if child else None
        print(f"   wall={wall} found_test={len(rec['test_ports_found'])}/{len(in_range)} "
              f"error={child and child['error']} killed={wd['killed']}", flush=True)
        time.sleep(5)

    if listener is not None:
        listener.kill()
    print("DONE", now(), flush=True)


if __name__ == "__main__":
    main()
