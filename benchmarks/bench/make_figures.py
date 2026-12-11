"""Draw Figure 1 (scan loop of TargetPortScanner v1.1, drawn from the code) into ../figures/fig1_design.png
and ../figures/fig1_design.pdf (the report uses the PDF).
Figure 2 (ablation) is made by analyze_extra.py.
Usage: py -3.12 make_figures.py
"""
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG = os.path.join(ROOT, "figures")
TEXT, TEXT2, BLUE = "#191919", "#666666", "#257de0"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "text.color": TEXT})


def box(ax, x, y, w, h, text, fc="#f4f8fe", ec=BLUE, size=8):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=fc, ec=ec, lw=1.2))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, color=TEXT, linespacing=1.35)


def arrow(ax, a, b, text=None, off=(0.08, 0)):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=10, color=TEXT2, lw=1.1))
    if text:
        ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], text, fontsize=7, color=TEXT2)


def path(ax, pts, color=TEXT2, dashed=False):
    """Polyline with an arrowhead on the last segment."""
    ls = "--" if dashed else "-"
    for a, b in zip(pts[:-2], pts[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], color=color, lw=1.1, ls=ls)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=10, color=color, lw=1.1, ls=ls))


def design():
    fig, ax = plt.subplots(figsize=(8, 6.9))
    ax.set_xlim(0, 12)
    ax.set_ylim(0, 11.7)
    ax.axis("off")
    box(ax, 6, 11.1, 6.4, 0.65, "Port list 1..N  (only ports 1 to 65,535 accepted)")
    box(ax, 6, 9.95, 8.8, 1.05, "Start one port:  socket()  →  [fast refusal: TCP_NOSYNRETRIES = 1]\n"
                               "→  setblocking(False)  →  connect_ex()  returns 10035 at once\n"
                               "repeat until 400 sockets are in flight")
    box(ax, 3.2, 8.35, 5.6, 1.15, "sel.register(sock, EVENT_WRITE)\nWindows: DefaultSelector = SelectSelector,\n"
                                 "select(r, w, w): failed connect in exception set")
    box(ax, 9.0, 8.35, 5.0, 1.15, "heappush(heap,\n(monotonic() + 7.5 s, counter, sock))\n"
                                 "counter: a tie never compares two sockets")
    box(ax, 6, 6.8, 8.8, 0.7, "Event loop:  sel.select(timeout = earliest deadline - now)")
    box(ax, 3.2, 5.15, 5.6, 1.35, "Ready socket:\nSO_ERROR == 0  →  open (printed)\n"
                                 "other code (e.g. 10061 refused)  →  closed\nunregister + close")
    box(ax, 9.0, 5.15, 5.0, 1.35, "Deadline passed:\npop expired heap entries\n"
                                 "→  filtered (no answer)\nunregister + close")
    box(ax, 6, 3.55, 6.4, 0.65, "Start the next port, if any are left (window stays at 400)")
    box(ax, 6, 2.25, 4.2, 0.65, "Selector empty?", fc="#f6f6f6", ec=TEXT2)
    box(ax, 6, 0.95, 7.0, 0.65, "yes:  print \"Summary: open=<n> closed=<n> filtered=<n>\"", fc="#f6f6f6", ec=TEXT2)
    arrow(ax, (6, 10.77), (6, 10.48))
    arrow(ax, (4.6, 9.42), (3.6, 8.93))
    arrow(ax, (7.4, 9.42), (8.4, 8.93))
    arrow(ax, (3.2, 7.77), (4.2, 7.15))
    arrow(ax, (9.0, 7.77), (7.8, 7.15))
    arrow(ax, (4.2, 6.45), (3.4, 5.83), "events", off=(0.25, 0.05))
    arrow(ax, (7.8, 6.45), (8.6, 5.83), "deadline passed", off=(0.3, 0.05))
    arrow(ax, (3.2, 4.47), (4.4, 3.88))
    arrow(ax, (9.0, 4.47), (7.6, 3.88))
    arrow(ax, (6, 3.22), (6, 2.58))
    arrow(ax, (6, 1.92), (6, 1.28))
    path(ax, [(8.1, 2.25), (11.85, 2.25), (11.85, 6.8), (10.4, 6.8)], color=BLUE)
    ax.text(9.9, 2.4, "no: select again", fontsize=7, color=BLUE)
    path(ax, [(2.8, 3.55), (0.15, 3.55), (0.15, 9.95), (1.6, 9.95)], color=BLUE, dashed=True)
    ax.text(0.3, 3.7, "next port", fontsize=7, color=BLUE)
    fig.savefig(os.path.join(FIG, "fig1_design.png"), dpi=200, bbox_inches="tight")
    fig.savefig(os.path.join(FIG, "fig1_design.pdf"), bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    design()
    print("fig1_design.png", os.path.getsize(os.path.join(FIG, "fig1_design.png")) // 1024, "KB")
