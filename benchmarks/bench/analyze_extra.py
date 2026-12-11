"""Analyse ../raw/experiments.jsonl: tables for every experiment, the chunk and window
models, and Figure 2 (ablation) as ../figures/fig2_ablation.png and .pdf (the report uses the PDF).
Writes ../raw/extra_summary.json. Usage: py -3.12 analyze_extra.py
"""
import heapq
import json
import math
import os
import re
import statistics as st
from collections import Counter, defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW, FIG = os.path.join(ROOT, "raw"), os.path.join(ROOT, "figures")
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
SILENT_S = 7.5
CONFIG_STYLE = {"v10": ("v1.0 chunks", "#257de0", "o"), "v10nosyn": ("v1.0 chunks + fast refusal", "#257de0", "s"),
                "v11": ("v1.1 window", "#f47230", "o"), "v11fast": ("v1.1 window + fast refusal", "#f47230", "s")}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": TEXT2,
                     "axes.labelcolor": TEXT, "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT})


def load(name):
    p = os.path.join(RAW, name)
    return [json.loads(ln) for ln in open(p) if ln.strip()] if os.path.exists(p) else []


def ok(r):
    return r["child"] and not r["child"]["error"] and not r["watchdog"]["killed"]


def stats(xs):
    xs = [x for x in xs if x is not None]
    if not xs:
        return None
    sd = st.stdev(xs) if len(xs) > 1 else 0.0
    # 95 % confidence interval of the mean, t-distribution (two-sided)
    t = {1: 12.71, 2: 4.30, 3: 3.18, 4: 2.78, 5: 2.57, 6: 2.45, 7: 2.36, 8: 2.31, 9: 2.26}.get(len(xs) - 1, 2.0)
    return {"n": len(xs), "mean": st.mean(xs), "sd": sd, "ci95": t * sd / math.sqrt(len(xs)) if len(xs) > 1 else 0.0,
            "min": min(xs), "max": max(xs)}


def closed_latency():
    txt = open(os.path.join(ROOT, "checks", "bugcheck_output.txt")).read().split("===== 3.14 =====")[1]
    return float(re.search(r"answered after ([\d.]+)s", txt).group(1))


def sim_chunks(lat, w, start_cost):
    """v1.0: sockets of a chunk start one after another, then the chunk waits for its slowest socket."""
    t = 0.0
    for i in range(0, len(lat), w):
        chunk = lat[i:i + w]
        t += start_cost * len(chunk) + max(chunk)
    return t


def sim_window(lat, w, start_cost):
    """v1.1: at most w sockets in flight; a new socket starts when one ends."""
    t, ends = 0.0, []
    for x in lat:
        if len(ends) >= w:
            t = max(t, heapq.heappop(ends))
        t += start_cost
        heapq.heappush(ends, t + x)
    return max(ends) if ends else t


def mixed(rows, c_slow):
    out = []
    mx = [r for r in rows if r["experiment"] == "mixed"]
    if not mx:
        return out
    n = mx[0]["n_ports"]
    base = {r["config"]: [] for r in mx}
    for r in mx:
        if r["density"] == 0.0 and ok(r):
            base[r["config"]].append(r["child"]["wall_s"])
    for (d, cfg), g in sorted(group(mx, lambda r: (r["density"], r["config"])).items()):
        fast = cfg in ("v10nosyn", "v11fast")
        c = 0.0 if fast else c_slow
        b = base.get(cfg) or [0.0]
        # start cost per socket from the measured density-0 runs of the same config
        if cfg.startswith("v10"):
            start_cost = max(0.0, (st.mean(b) - math.ceil(n / 400) * c) / n)
        else:
            start_cost = max(0.0, (st.mean(b) - sim_window([c] * n, 400, 0.0)) / n)
        silent = set(g[0]["silent_ports"])
        lat = [SILENT_S if p in silent else c for p in range(1, n + 1)]
        model = sim_chunks(lat, 400, start_cost) if cfg.startswith("v10") else sim_window(lat, 400, start_cost)
        s = stats([r["child"]["wall_s"] for r in g if ok(r)])
        filt = [r["child"]["extra"].get("summary", {}).get("filtered") for r in g if ok(r)]
        out.append({"density": d, "config": cfg, "silent_ports": len(silent), "wall": s, "model_s": model,
                    "start_cost_ms": start_cost * 1000, "filtered_reported": sorted(set(f for f in filt if f is not None)),
                    "test_found": sum(len(r["test_ports_found"]) for r in g),
                    "test_expected": sum(len(r["test_ports_in_range"]) for r in g)})
    return out


def group(rows, key):
    g = defaultdict(list)
    for r in rows:
        g[key(r)].append(r)
    return g


def lan_truth():
    p = os.path.join(RAW, "lan_truth.json")
    return set(json.load(open(p))) if os.path.exists(p) else None


def found_expected(r, truth):
    """(found, expected, extra open ports): the LAN PC uses the known open ports in raw/lan_truth.json, 127.0.0.1 the test listener."""
    if r["target"] == "192.168.0.140" and truth is not None:
        exp = {p for p in truth if p <= r["n_ports"]}
        got = set(r["child"]["open_ports"]) if r["child"] else set()
        return len(got & exp), len(exp), len(got - truth)
    return len(r["test_ports_found"]), len(r["test_ports_in_range"]), 0


def simple(rows, exp, key):
    truth = lan_truth()
    out = []
    for k, g in sorted(group([r for r in rows if r["experiment"] == exp], key).items()):
        good = [r for r in g if ok(r)]
        codes = Counter()
        for r in good:
            codes.update({c: v for c, v in r["child"]["extra"].get("result_codes", {}).items()})
        out.append({"key": k, "runs": len(g), "runs_ok": len(good),
                    "errors": sorted({(r["child"] or {}).get("error") or r["watchdog"]["killed"] for r in g if not ok(r)}),
                    "wall": stats([r["child"]["wall_s"] for r in good]),
                    "cpu": stats([r["child"]["cpu_user_s"] + r["child"]["cpu_system_s"] for r in good]),
                    "peak_ws_mb": stats([r["child"]["mem_after_scan"]["peak_working_set_mb"] for r in good]),
                    "max_threads": stats([r["watchdog"]["max_threads"] for r in good]),
                    "test_found": sum(found_expected(r, truth)[0] for r in g),
                    "test_expected": sum(found_expected(r, truth)[1] for r in g),
                    "extra_open": sum(found_expected(r, truth)[2] for r in g),
                    "open_ports_seen": sorted({p for r in good for p in r["child"]["open_ports"]}),
                    "result_codes": dict(codes.most_common())})
    return out


def fig_mixed(res):
    """Figure 2: one chart, 4 series. Colour = loop design; fast refusal off = solid line + filled circle,
    on = dashed line + hollow triangle. Small black x = model prediction."""
    series = [  # (config, label, colour, dashed, marker, filled, x offset)
        ("v10", "fixed chunks, fast refusal off", "#257de0", False, "o", True, -0.09),
        ("v10nosyn", "fixed chunks, fast refusal on", "#257de0", True, "^", False, -0.03),
        ("v11", "sliding window, fast refusal off", "#f47230", False, "o", True, 0.03),
        ("v11fast", "sliding window, fast refusal on", "#f47230", True, "^", False, 0.09)]
    fig, ax = plt.subplots(figsize=(6.4, 3.3))
    dens = sorted({m["density"] for m in res})
    xs = {d: i for i, d in enumerate(dens)}
    for cfg, label, color, dashed, marker, filled, dx in series:
        pts = sorted((m for m in res if m["config"] == cfg and m["wall"]), key=lambda m: m["density"])
        x = [xs[m["density"]] + dx for m in pts]     # small dodge so equal values stay visible
        ax.plot(x, [m["wall"]["mean"] for m in pts], color=color, lw=2, ls="--" if dashed else "-",
                marker=marker, ms=8, mew=1.6, mfc=color if filled else "white", mec=color, label=label, zorder=3)
        ax.plot(x, [m["model_s"] for m in pts], color=TEXT, marker="x", lw=0, ms=4.5, mew=1.0, zorder=5)
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xticks(range(len(dens)), [f"{d * 100:g}%\n({int(round(d * 10000))} ports)" for d in dens])
    ax.set_xlabel("silent ports among 10,000 (127.0.0.1)")
    ax.set_ylabel("wall time (s), mean of 5 runs")
    ax.grid(axis="y", color=GRID, lw=0.8, which="major")
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", which="minor", length=0)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    h, lab = ax.get_legend_handles_labels()
    h.append(Line2D([], [], marker="x", color=TEXT, lw=0, ms=4.5, mew=1.0))
    lab.append("model prediction")
    ax.legend(h, lab, frameon=False, fontsize=7.5, loc="upper left", bbox_to_anchor=(1.0, 1.0), handlelength=3)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig2_ablation.png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(FIG, "fig2_ablation.pdf"), bbox_inches="tight")
    plt.close(fig)


def main():
    rows = load("experiments.jsonl")
    c_slow = closed_latency()
    out = {"closed_latency_s": c_slow}
    out["mixed"] = mixed(rows, c_slow)
    out["heaptie"] = simple(rows, "heaptie", lambda r: (r["child"]["python"] if r["child"] else "?", r["n_ports"]))
    out["threads"] = simple(rows, "threads", lambda r: r["n_ports"])
    out["chunk"] = simple(rows, "chunk", lambda r: int(r["args"][1]))
    out["chunksilent"] = simple(rows, "chunksilent", lambda r: int(r["args"][1]))
    out["pool"] = simple(rows, "pool", lambda r: int(r["args"][1]))
    for e in ("nosyn_local", "nosyn_lan"):
        out[e] = simple(rows, e, lambda r: (r["impl"], r["n_ports"]))
    out["v11_local"] = simple(rows, "v11_local", lambda r: ("fast" if "--fast" in r["args"] else "default", r["n_ports"]))
    out["v11_silent"] = simple(rows, "v11_silent", lambda r: r["n_ports"])
    out["v11_lan"] = simple(rows, "v11_lan", lambda r: ("fast" if "--fast" in r["args"] else "default", r["n_ports"]))
    out["v11_py312"] = simple(rows, "v11_py312", lambda r: r["n_ports"])
    out["profile"] = []
    for i in (1, 2, 3):
        p = os.path.join(RAW, f"profile_async_10000_r{i}.txt")
        if os.path.exists(p):
            out["profile"].append(open(p).read())
    with open(os.path.join(RAW, "extra_summary.json"), "w") as f:
        json.dump(out, f, indent=1, default=str)
    os.makedirs(FIG, exist_ok=True)
    if out["mixed"]:
        fig_mixed(out["mixed"])
    for k, v in out.items():
        if isinstance(v, list) and v and k != "profile":
            print(f"== {k} ==")
            for r in v:
                w = r["wall"]
                ws = r.get("peak_ws_mb")
                print(" ", r.get("key", (r.get("density"), r.get("config"))), f"ok={r.get('runs_ok', '')}/{r.get('runs', '')}",
                      f"wall={w['mean']:.2f}+-{w['ci95']:.2f}" if w else "wall=-",
                      f"model={r['model_s']:.1f}" if "model_s" in r else "",
                      f"ws={ws['mean']:.1f}" if ws else "", f"found={r['test_found']}/{r['test_expected']}",
                      r.get("errors") or "", r.get("filtered_reported", ""), str(r.get("result_codes", ""))[:90])


if __name__ == "__main__":
    main()
