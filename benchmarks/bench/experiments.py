"""Extra experiments, run after bench.py. Same targets, safety rules and watchdog as bench.py.

  nosyn_lan / nosyn_local  all three programs with TCP_NOSYNRETRIES=1 set by a wrapper in run_one.py
  heaptie      crash rate of the unchanged v1.0 scanner, Python 3.12 against 3.14, small N
  threads      thread-per-port scaling: N from 1,000 to 65,535
  profile      cProfile of the unchanged v1.0 scanner, 10,000 ports on 127.0.0.1
  chunk        v1.0 batch_size sweep (its own parameter, default 400)
  pool         pool worker-count sweep
  chunksilent  v1.0 batch_size sweep on the silent address
  v11_py312    v1.1 on Python 3.12 (heap fix)
  v11_local    v1.1 on 127.0.0.1, fast refusal off and on
  v11_lan      v1.1 on the LAN PC, fast refusal off and on (LAN PC must be awake)
  v11_silent   v1.1 on the silent address
  mixed        127.0.0.1 with silent ports (mixed_listener.py) at 4 densities: v1.0 against v1.1

Usage (from this folder): py -3.12 experiments.py <name> [<name> ...]
Appends one JSON object per run to ../raw/experiments.jsonl. A re-run skips finished runs.
"""
import ctypes
import json
import os
import subprocess
import sys
import time

import psutil

import bench

RAW = bench.RAW
OUT = os.path.join(RAW, "experiments.jsonl")
LOGS = os.path.join(RAW, "logs_experiments")
PY312 = r"C:\Users\<user>\AppData\Local\Programs\Python\Python312\python.exe"
REPS = 5
V11 = ["--repo", "socket-scanner-v1.1"]
MIXED_N = 10000
MIXED_DENSITIES = [(0.0, 0), (0.001, 10), (0.005, 50), (0.02, 200)]
MIXED_CONFIGS = [("v10", []), ("v10nosyn", ["--nosyn"]), ("v11", V11), ("v11fast", V11 + ["--fast"])]


def plan(name):
    """Yield (run_id, target, impl, n, extra_args, python)."""
    L, S = bench.LOCAL_IP, bench.SILENT_IP
    if name in ("nosyn_lan", "nosyn_local"):
        target = bench.LAN_IP if name == "nosyn_lan" else L
        for r in range(1, REPS + 1):
            for n in (1000, 10000, 65535):
                for impl in bench.rotate(["async", "pool", "threads"], r - 1):
                    yield f"{name}_{impl}_{n}_r{r}", target, impl, n, ["--nosyn"], bench.PY314
    if name == "heaptie":
        for r in range(1, REPS + 1):
            for n in (1, 2, 5, 10, 100, 400, 1000):
                for tag, py in (("py312", PY312), ("py314", bench.PY314)):
                    yield f"heaptie_{tag}_{n}_r{r}", L, "async", n, [], py
    if name == "threads":
        for r in range(1, REPS + 1):
            for n in (1000, 2000, 4000, 8000, 12000, 16000, 20000, 24000, 32000, 48000, 65535):
                yield f"threads_{n}_r{r}", L, "threads", n, [], bench.PY314
    if name == "profile":
        for r in range(1, 4):
            prof = os.path.join(RAW, f"profile_async_10000_r{r}.txt")
            yield f"profile_10000_r{r}", L, "async", 10000, ["--profile", prof], bench.PY314
    if name == "chunk":
        for r in range(1, REPS + 1):
            for b in (50, 100, 200, 300, 400, 500, 512, 513):
                yield f"chunk_local_4000_b{b}_r{r}", L, "async", 4000, ["--batch", str(b)], bench.PY314
    if name == "pool":
        for r in range(1, REPS + 1):
            for w in (50, 100, 200, 400, 800, 1600):
                yield f"pool_local_4000_w{w}_r{r}", L, "pool", 4000, ["--workers", str(w)], bench.PY314
    if name == "chunksilent":
        for r in range(1, REPS + 1):
            for b in (50, 100, 200, 400, 512, 513):
                yield f"chunk_silent_2000_b{b}_r{r}", S, "async", 2000, ["--batch", str(b)], bench.PY314
    if name == "v11_py312":
        for r in range(1, REPS + 1):
            for n in (1000, 10000):
                yield f"v11_py312_{n}_r{r}", L, "async", n, V11, PY312
    if name == "v11_local":
        for r in range(1, REPS + 1):
            for n in (1000, 10000, 65535):
                for tag, extra in bench.rotate([("v11", V11), ("v11fast", V11 + ["--fast"])], r - 1):
                    yield f"v11_local_{tag}_{n}_r{r}", L, "async", n, extra, bench.PY314
    if name == "v11_lan":
        for r in range(1, REPS + 1):
            for n in (1000, 10000, 65535):
                for tag, extra in bench.rotate([("v11", V11), ("v11fast", V11 + ["--fast"])], r - 1):
                    yield f"v11_lan_{tag}_{n}_r{r}", bench.LAN_IP, "async", n, extra, bench.PY314
    if name == "v11_silent":
        for r in range(1, REPS + 1):
            for n in (1000, 10000):
                yield f"v11_silent_{n}_r{r}", S, "async", n, V11, bench.PY314


def run_and_record(done, name, run_id, target, impl, n, extra, py, test_ports, more=None):
    """Run one child scan with the watchdog and append its record. Returns False to stop everything."""
    assert target in bench.ALLOWED and target != bench.ROUTER_IP, target
    if run_id in done:
        return True
    arp = None
    if target == bench.SILENT_IP:
        arp = bench.arp_entry(target)[0]
        if arp in ("Reachable", "Stale", "Delay", "Probe", "Permanent"):
            print(f"STOP: a device answers at {target} (ARP {arp}).", flush=True)
            return False
    if target == bench.LAN_IP:
        subprocess.run(["ping", "-n", "1", "-w", "1000", target], capture_output=True)
        state, mac = bench.arp_entry(target)
        arp = f"{state} {mac}"
        if mac.upper() != bench.LAN_MAC:
            print(f"SKIP {run_id}: {target} has MAC '{mac}' (PC asleep?)", flush=True)
            return True
    bg = psutil.cpu_percent(interval=1.0)
    cmd = [py, os.path.join(bench.HERE, "run_one.py"), "--impl", impl, "--target", target, "--ports", str(n)] + extra
    started = bench.now()
    print(f"{started} {run_id} ...", flush=True)
    code, child, wd, err = bench.run_child(cmd, run_id, LOGS)
    found = set(child["open_ports"]) if child else set()
    in_range = {p for p in test_ports if p <= n} if target == bench.LOCAL_IP else set()
    rec = {"run_id": run_id, "experiment": name, "target": target, "impl": impl, "n_ports": n,
           "args": extra, "python_exe": py, "started_at": started, "cmd": cmd, "exit_code": code,
           "background_cpu_percent": bg, "arp_state_before": arp, "watchdog": wd, "child": child,
           "stderr_tail": err, "test_ports_in_range": sorted(in_range),
           "test_ports_found": sorted(found & in_range), "test_ports_missed": sorted(in_range - found)}
    rec.update(more or {})
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(f"   wall={child and round(child['wall_s'], 2)} found={len(found & in_range)}/{len(in_range)} "
          f"summary={child and child['extra'].get('summary')} error={child and child['error']} "
          f"killed={wd['killed']}", flush=True)
    time.sleep(3)
    return True


def run_mixed(done, test_ports):
    for k, (density, count) in enumerate(MIXED_DENSITIES):
        silent, proc = [], None
        if count:
            excl = os.path.join(RAW, "mixed_exclude.json")
            with open(excl, "w") as f:
                json.dump(bench.all_listening_ports(), f)
            out = os.path.join(RAW, f"mixed_silent_ports_d{density}.json")
            if os.path.exists(out):
                os.remove(out)
            proc = subprocess.Popen([bench.PY314, os.path.join(bench.HERE, "mixed_listener.py"), "--count", str(count),
                                     "--max", str(MIXED_N), "--seed", str(100 + k), "--exclude", excl, "--out", out])
            while not os.path.exists(out):
                time.sleep(0.2)
            time.sleep(0.5)
            with open(out) as f:
                silent = json.load(f)
        try:
            for r in range(1, REPS + 1):
                for tag, extra in bench.rotate(MIXED_CONFIGS, r - 1):
                    run_id = f"mixed_d{density}_{tag}_r{r}"
                    if not run_and_record(done, "mixed", run_id, bench.LOCAL_IP, "async", MIXED_N, extra,
                                          bench.PY314, test_ports,
                                          {"density": density, "silent_ports": silent, "config": tag}):
                        return False
        finally:
            if proc:
                proc.kill()
    return True


def main():
    names = sys.argv[1:]
    os.makedirs(LOGS, exist_ok=True)
    ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
    done = set()
    if os.path.exists(OUT):
        done = {json.loads(ln)["run_id"] for ln in open(OUT) if ln.strip()}
    listener, test_ports = bench.start_listener()
    try:
        for name in names:
            if name == "mixed":
                if not run_mixed(done, test_ports):
                    return
                continue
            for run_id, target, impl, n, extra, py in plan(name):
                if not run_and_record(done, name, run_id, target, impl, n, extra, py, test_ports):
                    return
    finally:
        listener.kill()
    print("DONE", bench.now(), flush=True)


if __name__ == "__main__":
    main()
