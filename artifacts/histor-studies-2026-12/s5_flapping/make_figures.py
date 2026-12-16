"""Figures for the flapping article (study 5).

    python3 make_figures.py OUTDIR

Reads flapping.json (export.py) beside this file. Outputs cover.png (1600x672), undo.{png,svg} and kinds.{png,svg}.
Cover: every successful reading of one endpoint, left to right in time, coloured by which of its lists it served.
"""
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, DARK, LIGHT, PALE = "#2a78d6", "#eb6834", "#4a4946", "#dedcd5", "#9cc0ec"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
F = json.loads((HERE / "flapping.json").read_text())
COL = {"A": BLUE, "B": ORANGE, "C": DARK, "D": PALE}


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


def ts(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


# ---- cover: one endpoint's readings as a barcode ------------------------------------------------------------------------
ex = F["example_readings"]
t0, t1 = ts(ex[0][0]), ts(ex[-1][0])
span = (t1 - t0).total_seconds()
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0.05, 0.30, 0.90, 0.30]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
for i, (at, letter, n) in enumerate(ex):
    x0 = (ts(at) - t0).total_seconds() / span
    x1 = (ts(ex[i + 1][0]) - t0).total_seconds() / span if i + 1 < len(ex) else 1
    ax.axvspan(x0, x1, color=COL.get(letter, LIGHT), lw=0)
tx = fig.add_axes([0, 0, 1, 1]); tx.set_xlim(0, 16); tx.set_ylim(0, 6.72); tx.axis("off")
flips = sum(1 for a, b in zip(ex, ex[1:]) if a[1] != b[1])
counts = {}
for _, letter, n in ex:
    counts.setdefault(letter, n)
tx.text(0.8, 5.75, "One MCP endpoint, 134 switches between four tool lists", fontsize=31, weight="bold",
        va="center")
tx.text(0.8, 4.85, f"{len(ex)} successful readings of one MCP endpoint, {t0:%d %b} – {t1:%d %b %Y}: "
        f"132 of the {flips} switches kept the same server version", fontsize=19, color=INK2, va="center")
x = 0.8
for letter in sorted(counts):
    tx.add_patch(plt.Rectangle((x, 1.05), 0.32, 0.32, fc=COL[letter], ec="none"))
    lab = f"list {letter}: {counts[letter]} tools"
    tx.text(x + 0.45, 1.21, lab, fontsize=16, va="center")
    x += 0.45 + 0.12 * len(lab) + 0.55
tx.text(15.2, 0.5, "HISTOR readings · modelmarket.dev", fontsize=14, color=INK2, ha="right")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- undo delays -------------------------------------------------------------------------------------------------------
h = F["undo_hours"]
edges = [0, 0.25, 0.5, 1, 2, 4, 8, 12, 24, 48, 24 * 7, 24 * 90]
labels = ["<15 min", "15–30 min", "30–60 min", "1–2 h", "2–4 h", "4–8 h", "8–12 h", "12–24 h", "1–2 d", "2–7 d", "over a week"]
counts = [sum(1 for v in h if edges[i] <= v < edges[i + 1]) for i in range(len(labels))]
fig, ax = plt.subplots(figsize=(7.2, 6.4))
fig.subplots_adjust(left=0.24, right=0.93, top=0.82, bottom=0.07)
ax.barh(range(len(labels)), counts, color=[BLUE if edges[i + 1] <= 1 else PALE for i in range(len(labels))], height=0.7)
for i, c in enumerate(counts):
    ax.text(c + max(counts) * 0.01, i, f"{c:,}", va="center", fontsize=12.5)
ax.set_yticks(range(len(labels))); ax.set_yticklabels(labels, fontsize=13)
ax.invert_yaxis(); ax.set_xticks([])
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
med = sorted(h)[len(h) // 2]
fig.text(0.05, 0.95, "How fast a change is undone", fontsize=15, weight="bold")
fig.text(0.05, 0.915, f"{len(h):,} changes immediately reversed by the next change (A→B, then B→A), on remote\n"
         f"MCP endpoints; time between the two readings. Median {med:.1f} h. Blue: within an hour.", fontsize=12.5,
         color=INK2, va="top")
save(fig, "undo")

# ---- what flips --------------------------------------------------------------------------------------------------------
K = F["return_kinds"][:7]
lab = {"tools added or removed": "tools appear / disappear", "same tools, inputSchema": "input schema only",
       "same tools, description": "description only", "same tools, description+inputSchema": "description + input schema",
       "same tools, outputSchema": "output schema only",
       "same tools, description+inputSchema+outputSchema": "description + both schemas",
       "same tools, inputSchema+outputSchema": "both schemas"}
fig, ax = plt.subplots(figsize=(7.2, 5.0))
fig.subplots_adjust(left=0.40, right=0.93, top=0.80, bottom=0.07)
ax.barh(range(len(K)), [k[1] for k in K], color=DARK, height=0.66)
for i, (k, n, e) in enumerate(K):
    ax.text(n + 20, i, f"{n:,} on {e} endpoints", va="center", fontsize=12.5)
ax.set_yticks(range(len(K))); ax.set_yticklabels([lab.get(k[0], k[0]) for k in K], fontsize=13)
ax.invert_yaxis(); ax.set_xticks([]); ax.set_xlim(0, max(k[1] for k in K) * 1.95)
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
fig.text(0.05, 0.94, "What differs between the lists a server flips between", fontsize=15, weight="bold")
fig.text(0.05, 0.905, "Changes that return to a list the endpoint served before, by what HISTOR's diff\nrecorded",
         fontsize=12.5, color=INK2, va="top")
save(fig, "kinds")
print("ok", flips, med)
