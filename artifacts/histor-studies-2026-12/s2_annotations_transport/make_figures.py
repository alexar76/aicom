"""Figures for the annotations article (study 2).

    python3 make_figures.py OUTDIR

Reads adoption.json (adoption.sql) beside this file. Outputs cover.png (1600x672), adoption.{png,svg},
trend.{png,svg}. Blue = remote servers, dark grey = packages.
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
BLUE, ORANGE, DARK, LIGHT, PALE = "#2a78d6", "#eb6834", "#6f6d68", "#dedcd5", "#9cc0ec"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
A = json.loads((HERE / "adoption.json").read_text())
SRV = {r["kind"]: r for r in A["servers"]}
TLS = {r["kind"]: r for r in A["tools"]}


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: three numbers, three hints --------------------------------------------------------------------------------
r, t = SRV["remote"], TLS["remote"]
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 16); ax.set_ylim(0, 6.72); ax.axis("off")
ax.text(0.8, 5.85, "Tool annotations on live remote MCP servers, 14 December 2026", fontsize=25, weight="bold",
        va="center")
cards = [(f"{100 * r['ann'] / r['n']:.0f}%", "of servers annotate\ntheir tools", BLUE),
         (f"{100 * t['ro_true'] / t['tools']:.0f}%", "of all their tools say\nreadOnlyHint: true", BLUE),
         (f"{100 * t['de_true'] / t['tools']:.1f}%", "say\ndestructiveHint: true", ORANGE)]
for i, (num, lab, col) in enumerate(cards):
    x = 0.8 + i * 5.0
    ax.add_patch(plt.Rectangle((x, 1.25), 4.5, 3.75, fc="white", ec=LIGHT, lw=1.5))
    ax.text(x + 0.35, 3.75, num, fontsize=80, weight="bold", color=col, va="center")
    ax.text(x + 0.4, 2.05, lab, fontsize=20, color=INK, va="center", linespacing=1.3)
ax.text(0.8, 0.6, f"{r['n']:,} servers, {t['tools']:,} tools · HISTOR · modelmarket.dev", fontsize=14, color=INK2)
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- adoption: share of servers with each field ----------------------------------------------------------------------
fields = [("ann", "any annotation"), ("ro", "readOnlyHint set"), ("de", "destructiveHint set"), ("ti", "title"),
          ("os", "outputSchema")]
fig, ax = plt.subplots(figsize=(7.2, 6.0))
fig.subplots_adjust(left=0.28, right=0.92, top=0.80, bottom=0.07)
for j, (kind, color) in enumerate((("remote", BLUE), ("package", DARK))):
    s = SRV[kind]
    for i, (k, lab) in enumerate(fields):
        v = 100 * s[k] / s["n"]
        y = i * 1.0 + j * 0.36
        ax.barh(y, v, height=0.32, color=color)
        ax.text(v + 1, y, f"{v:.0f}%", va="center", fontsize=12, color=color)
ax.set_yticks([i + 0.18 for i in range(len(fields))]); ax.set_yticklabels([l for _, l in fields], fontsize=13.5)
ax.invert_yaxis(); ax.set_xlim(0, 100); ax.set_xticks([])
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
fig.text(0.05, 0.95, "Which servers send which fields", fontsize=15, weight="bold")
fig.text(0.05, 0.915, f"Share of servers with at least one tool carrying the field. Blue: remote ({SRV['remote']['n']:,});\n"
         f"grey: packages ({SRV['package']['n']:,}). Live servers, 14 Dec 2026; three mass hosts left out.",
         fontsize=12.5, color=INK2, va="top")
save(fig, "adoption")

# ---- weekly trend on remote endpoints ---------------------------------------------------------------------------------
W = [w for w in A["weekly_remote"] if "2026-10-19" <= w["wk"] < "2026-12-14"]  # 12-14: only 14 hours before the snapshot
fig, ax = plt.subplots(figsize=(7.2, 5.0))
fig.subplots_adjust(left=0.10, right=0.70, top=0.76, bottom=0.12)
xs = list(range(len(W)))
for key, color, label, dy in (("with_annotations", BLUE, "annotations", 3.5), ("with_title", "#5d8fd0", "title", -3.5),
                              ("with_output_schema", DARK, "outputSchema", 0)):
    ys = [100 * w[key] / w["endpoints"] for w in W]
    ax.plot(xs, ys, color=color, lw=2.4, marker="o", ms=4)
    ax.text(xs[-1] + 0.3, ys[-1] + dy, f"{label} {ys[-1]:.0f}%", color=color, fontsize=12.5, va="center")
ax.set_xticks(xs[::2]); ax.set_xticklabels([W[i]["wk"][5:] for i in xs[::2]], fontsize=12, color=INK2)
ax.set_ylim(0, 100); ax.set_yticks([0, 25, 50, 75, 100]); ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"], fontsize=12, color=INK2)
ax.set_xlabel("week starting (2026)", fontsize=12.5, color=INK2)
ax.grid(axis="y", color=LIGHT, lw=0.7)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
fig.text(0.05, 0.94, "Remote endpoints with each field, week by week", fontsize=15, weight="bold")
fig.text(0.05, 0.905, "Each endpoint's last successful reading in the week. HISTOR records\nannotations from 22 Oct, so the first week is partial; the last full\nweek starts 7 Dec.", fontsize=12.5, color=INK2, va="top")
save(fig, "trend")
print("ok")
