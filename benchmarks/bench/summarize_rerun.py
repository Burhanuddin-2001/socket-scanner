"""Summarise ../raw/runs_rerun_mains.jsonl (second series, rerun_mains.py) into
../raw/summary_rerun_mains.csv: one row per target and program.
Usage: py -3.12 summarize_rerun.py
"""
import collections
import csv
import json
import os
import statistics as st

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "raw")
LAN_OPEN = {2001, 7069, 27001, 64008}

rows = [json.loads(l) for l in open(os.path.join(RAW, "runs_rerun_mains.jsonl"))]
groups = collections.defaultdict(list)
for r in rows:
    groups[(r["phase"], r["impl"], r["n_ports"])].append(r)

out = []
for (phase, impl, n), rs in sorted(groups.items()):
    wall = [r["child"]["wall_s"] for r in rs]
    cpu = [r["child"]["cpu_user_s"] + r["child"]["cpu_system_s"] for r in rs]
    mem = [r["child"]["mem_after_scan"]["peak_working_set_mb"] for r in rs]
    if phase == "local":
        found = sum(len(r["test_ports_found"]) for r in rs)
        expected = sum(len(r["test_ports_in_range"]) for r in rs)
    else:
        found = sum(len(set(r["child"]["open_ports"]) & LAN_OPEN) for r in rs)
        expected = len(LAN_OPEN) * len(rs)
    out.append({"phase": phase, "impl": impl,
                "program": "TargetPortScanner v1.1" if impl == "async" else impl,
                "n_ports": n, "runs": len(rs),
                "killed": sum(1 for r in rs if r["watchdog"]["killed"]),
                "errors": sum(1 for r in rs if r["child"]["error"]),
                "all_on_mains": all(r["power_plugged_before"] and r["power_plugged_after"] for r in rs),
                "open_found": found, "open_expected": expected,
                "wall_s_mean": st.mean(wall), "wall_s_sd": st.stdev(wall),
                "cpu_s_mean": st.mean(cpu), "peak_working_set_mb_mean": st.mean(mem),
                "max_threads": max(r["watchdog"]["max_threads"] for r in rs)})

with open(os.path.join(RAW, "summary_rerun_mains.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
