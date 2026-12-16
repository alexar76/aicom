"""Figures for the tool-name collision article (study 4).

    python3 make_figures_names.py OUTDIR

Reads summary.json (analyze.py) beside this file. Outputs cover.png (1600x672), clash.{png,svg}, names.{png,svg}.
Blue = remote servers, dark grey = packages; numbers on every bar and line end.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, DARK, LIGHT = "#2a78d6", "#eb6834", "#6f6d68", "#dedcd5"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
MONO = ["Menlo", "DejaVu Sans Mono"]
S = json.loads((HERE / "summary.json").read_text())
R, P = S["remote"]["names"], S["package"]["names"]


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: the most shared names, set in type ------------------------------------------------------------------------
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 16); ax.set_ylim(0, 6.72); ax.axis("off")
top = R["top_names"][:6]
mx = top[0][1]
for i, (name, n) in enumerate(top):
    y = 5.95 - i * 0.92
    ax.text(3.9, y, name, fontsize=24, va="center", ha="right", color=INK, family=MONO, weight="bold")
    ax.barh(y, 3.6 * n / mx, left=4.1, height=0.62, color=BLUE if i == 0 else "#9cc0ec")
    ax.text(4.1 + 3.6 * n / mx + 0.12, y, f"{n:,}", fontsize=20, va="center", color=INK2)
ax.text(8.9, 4.75, "The same tool name,\non hundreds of\nMCP servers", fontsize=44, weight="bold", va="center",
        linespacing=1.15)
ax.text(8.95, 2.35, f"Pick 10 remote servers at random: a {100 * R['random_pick_clash_probability']['10']['exact']:.0f}% chance\n"
        "that two of them name a tool the same", fontsize=21, color=INK2, va="center", linespacing=1.35)
ax.text(0.8, 0.35, "remote servers per tool name, HISTOR, 14 December 2026", fontsize=14, color=INK2)
ax.text(15.2, 0.35, "modelmarket.dev", fontsize=14, color=INK2, ha="right")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- clash probability by number of servers -------------------------------------------------------------------------
ns = [int(k) for k in R["random_pick_clash_probability"]]
fig, ax = plt.subplots(figsize=(7.2, 5.4))
fig.subplots_adjust(left=0.12, right=0.78, top=0.80, bottom=0.13)
for data, color, label in ((R, BLUE, "remote"), (P, DARK, "packages")):
    ys = [100 * data["random_pick_clash_probability"][str(n)]["exact"] for n in ns]
    ax.plot(ns, ys, color=color, lw=2.6, marker="o", ms=5)
    ax.text(ns[-1] + 0.4, ys[-1] + (4 if color == BLUE else -4), f"{label} {ys[-1]:.0f}%", color=color, fontsize=13, va="center")
    for n, y in zip(ns, ys):
        if n in (5, 10):
            up = color == BLUE
            ax.annotate(f"{y:.0f}%", (n, y), textcoords="offset points", xytext=(-8, 9) if up else (8, -14),
                        fontsize=12.5, color=color, ha="right" if up else "left")
ax.set_xticks(ns); ax.tick_params(labelsize=12.5, colors=INK2)
ax.set_ylim(0, 100); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"])
ax.set_xlabel("servers connected at once (picked at random)", fontsize=13, color=INK2)
ax.grid(axis="y", color=LIGHT, lw=0.8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
fig.text(0.05, 0.94, "Chance that two connected servers share a tool name", fontsize=15, weight="bold")
fig.text(0.05, 0.905, f"20,000 random picks per point from {R['distinct_servers']:,} remote and {P['distinct_servers']:,} package\n"
         "servers with distinct tool-name sets (exact names; 14 Dec 2026)", fontsize=12, color=INK2, va="top")
save(fig, "clash")

# ---- most shared names, remote and packages ---------------------------------------------------------------------------
fig, axes = plt.subplots(2, 1, figsize=(7.2, 10.4))
fig.subplots_adjust(left=0.36, right=0.93, top=0.90, bottom=0.04, hspace=0.25)
for ax, data, color, title in ((axes[0], R, BLUE, f"Remote servers ({R['distinct_servers']:,})"),
                               (axes[1], P, DARK, f"Packages ({P['distinct_servers']:,})")):
    items = data["top_names"][:12]
    ax.barh(range(len(items)), [n for _, n in items], color=color, height=0.7)
    ax.set_yticks(range(len(items))); ax.set_yticklabels([k for k, _ in items], fontsize=13, family=MONO)
    ax.invert_yaxis()
    for i, (_, n) in enumerate(items):
        ax.text(n + items[0][1] * 0.01, i, f"{n:,}", va="center", fontsize=12)
    ax.set_xlim(0, items[0][1] * 1.15)
    ax.set_xticks([])
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(LIGHT)
    ax.set_title(title, loc="left", fontsize=14, weight="bold", x=-0.5)
fig.text(0.05, 0.965, "The tool names most servers share", fontsize=15, weight="bold")
fig.text(0.05, 0.94, "Servers whose current tool list contains each name, 14 Dec 2026", fontsize=12.5, color=INK2)
save(fig, "names")
print("ok")
