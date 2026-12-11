"""Summarise ../raw/runs.jsonl into ../raw/runs.csv (one row per run) and
../raw/summary.csv + ../raw/summary.json (one row per phase/impl/size).
Usage: py -3.12 summarize.py
"""
import csv
import json
import os
import statistics as st

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "raw")


def load():
    with open(os.path.join(RAW, "runs.jsonl")) as f:
        return [json.loads(ln) for ln in f if ln.strip()]


def lan_truth():
    """Ports I opened on the LAN PC (raw/lan_truth.json, written by hand after checking the LAN PC)."""
    p = os.path.join(RAW, "lan_truth.json")
    return set(json.load(open(p))) if os.path.exists(p) else None


def flat(r, truth=None):
    c = r["child"] or {}
    if r["phase"] == "silent":
        # bench.py kept the 127.0.0.1 listener ports in these records; the silent address has no open port
        r = dict(r, test_ports_in_range=[], test_ports_found=[], test_ports_missed=[],
                 unexplained_open=sorted(c.get("open_ports", [])))
    if r["phase"] == "lan" and truth is not None:
        found = set(c.get("open_ports", []))
        r = dict(r, test_ports_in_range=sorted(p for p in truth if p <= r["n_ports"]))
        r["test_ports_found"] = sorted(found & set(r["test_ports_in_range"]))
        r["test_ports_missed"] = sorted(set(r["test_ports_in_range"]) - found)
        r["unexplained_open"] = sorted(found - truth)
    m = c.get("mem_after_scan", {})
    ex = c.get("extra", {})
    return {"run_id": r["run_id"], "phase": r["phase"], "target": r["target"], "impl": r["impl"],
            "n_ports": r["n_ports"], "rep": r["rep"], "started_at": r["started_at"],
            "wall_s": c.get("wall_s"), "cpu_s": (c["cpu_user_s"] + c["cpu_system_s"]) if c else None,
            "peak_working_set_mb": m.get("peak_working_set_mb"), "peak_private_mb": m.get("peak_private_mb"),
            "watchdog_max_private_mb": r["watchdog"]["max_private_mb"],
            "watchdog_max_threads": r["watchdog"]["max_threads"],
            "test_ports_expected": len(r["test_ports_in_range"]), "test_ports_found": len(r["test_ports_found"]),
            "test_ports_missed": " ".join(map(str, r["test_ports_missed"])),
            "system_ports_missed": " ".join(map(str, r["system_ports_missed"])),
            "unexplained_open": " ".join(map(str, r["unexplained_open"])),
            "error": c.get("error"), "killed": r["watchdog"]["killed"], "exit_code": r["exit_code"],
            "thread_start_error": ex.get("thread_start_error"),
            "result_codes": json.dumps(ex.get("result_codes")) if ex.get("result_codes") else "",
            "background_cpu_percent": r["background_cpu_percent"]}


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return {"mean": None, "sd": None, "min": None, "max": None}
    return {"mean": st.mean(xs), "sd": st.stdev(xs) if len(xs) > 1 else 0.0, "min": min(xs), "max": max(xs)}


def main():
    truth = lan_truth()
    rows = [flat(r, truth) for r in load()]
    with open(os.path.join(RAW, "runs.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    groups = {}
    for r in rows:
        groups.setdefault((r["phase"], r["impl"], r["n_ports"]), []).append(r)
    summary = []
    for (phase, impl, n), g in sorted(groups.items()):
        ok = [r for r in g if not r["error"] and not r["killed"]]
        s = {"phase": phase, "impl": impl, "n_ports": n, "runs": len(g), "runs_ok": len(ok),
             "errors": sorted({r["error"] or r["killed"] for r in g if r["error"] or r["killed"]}),
             "test_ports_found_total": sum(r["test_ports_found"] for r in g),
             "test_ports_expected_total": sum(r["test_ports_expected"] for r in g),
             "runs_with_unexplained_open": sum(1 for r in g if r["unexplained_open"])}
        for k in ("wall_s", "cpu_s", "peak_working_set_mb", "watchdog_max_threads"):
            for sk, v in stats([r[k] for r in ok]).items():
                s[f"{k}_{sk}"] = v
        summary.append(s)
    with open(os.path.join(RAW, "summary.json"), "w") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(RAW, "summary.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(summary[0]))
        w.writeheader()
        w.writerows(summary)

    fmt = lambda v, d=2: "-" if v is None else f"{v:.{d}f}"
    print("| phase | impl | ports | ok/runs | wall s mean (SD) [min-max] | CPU s mean (SD) | peak WS MB mean (SD) | test ports found | errors |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in summary:
        print(f"| {s['phase']} | {s['impl']} | {s['n_ports']} | {s['runs_ok']}/{s['runs']} | "
              f"{fmt(s['wall_s_mean'])} ({fmt(s['wall_s_sd'])}) [{fmt(s['wall_s_min'])}-{fmt(s['wall_s_max'])}] | "
              f"{fmt(s['cpu_s_mean'])} ({fmt(s['cpu_s_sd'])}) | {fmt(s['peak_working_set_mb_mean'], 1)} "
              f"({fmt(s['peak_working_set_mb_sd'], 1)}) | {s['test_ports_found_total']}/{s['test_ports_expected_total']} | "
              f"{'; '.join(s['errors']) or '-'} |")


if __name__ == "__main__":
    main()
