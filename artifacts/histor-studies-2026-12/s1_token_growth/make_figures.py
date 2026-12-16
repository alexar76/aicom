"""Figures for the token-growth article (study 1).

    python3 make_figures.py OUTDIR

Reads growth.json (export.py) beside this file. Outputs cover.png (1600x672), outcome.{png,svg} and
concentration.{png,svg}. Tokens: o200k_base over name, description and input schema (the count of our 19 October
article). Blue = grew, orange = shrank, grey = unchanged.
"""
import json
import random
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
G = json.loads((HERE / "growth.json").read_text())
R, P = G["remote"], G["package"]


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: slope lines, first reading -> last reading, a random sample of remote servers ---------------------------
rng = random.Random(20261214)
sample = rng.sample(R, 600)
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0.56, 0.12, 0.30, 0.78])
for f, l, *_ in sample:
    c = BLUE if l > f else ORANGE if l < f else LIGHT
    ax.plot([0, 1], [max(f, 30), max(l, 30)], color=c, alpha=0.35 if c != LIGHT else 0.5, lw=1.1)
ax.set_yscale("log"); ax.set_ylim(30, 200000); ax.set_xlim(-0.05, 1.05)
ax.set_xticks([0, 1]); ax.set_xticklabels(["first reading\n(Sep–Oct)", "last reading\n(Dec)"], fontsize=14, color=INK2)
ax.set_yticks([100, 1000, 10000, 100000]); ax.set_yticklabels(["100", "1k", "10k", "100k tokens"], fontsize=13, color=INK2)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
tx = fig.add_axes([0, 0, 1, 1]); tx.set_xlim(0, 16); tx.set_ylim(0, 6.72); tx.axis("off")
first, last = sum(r[0] for r in R), sum(r[1] for r in R)
grew = sum(1 for r in R if r[1] > r[0])
tx.text(0.8, 5.0, f"+{100 * (last - first) / first:.0f}%", fontsize=120, weight="bold", color=BLUE, va="center")
tx.text(0.85, 2.95, f"tokens in the tool lists of {len(R):,} remote\nMCP servers, read in October and again\nin December",
        fontsize=21, va="center", linespacing=1.35)
tx.text(0.85, 1.35, f"{grew:,} lists grew, {sum(1 for r in R if r[1] < r[0]):,} shrank", fontsize=19, color=INK2, va="center")
tx.text(0.85, 0.45, "600 of them shown at right, log scale · HISTOR · modelmarket.dev", fontsize=13, color=INK2)
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- outcome: grew / unchanged / shrank, with size of growth ----------------------------------------------------------
def buckets(rows):
    b = {"grew 10k+ tokens": 0, "grew 1k–10k": 0, "grew 100–999": 0, "grew under 100": 0, "unchanged": 0, "shrank": 0}
    for f, l, *_ in rows:
        d = l - f
        k = ("shrank" if d < 0 else "unchanged" if d == 0 else "grew under 100" if d < 100 else "grew 100–999" if d < 1000
             else "grew 1k–10k" if d < 10000 else "grew 10k+ tokens")
        b[k] += 1
    return b


cols = {"grew 10k+ tokens": "#174e94", "grew 1k–10k": BLUE, "grew 100–999": "#6fa3e3", "grew under 100": PALE,
        "unchanged": LIGHT, "shrank": ORANGE}
fig, ax = plt.subplots(figsize=(7.2, 4.6))
fig.subplots_adjust(left=0.05, right=0.97, top=0.70, bottom=0.20)
for i, (label, rows) in enumerate((("Remote servers", R), ("Packages", P))):
    b = buckets(rows)
    n = len(rows)
    left = 0
    for k, v in b.items():
        w = 100 * v / n
        ax.barh(i, w, left=left, color=cols[k], height=0.55, edgecolor=SURF, lw=0.8)
        if w >= 6:
            ax.text(left + w / 2, i, f"{w:.0f}%", ha="center", va="center", fontsize=12.5,
                    color="white" if k in ("grew 10k+ tokens", "grew 1k–10k", "shrank") else INK)
        left += w
    ax.text(0, i - 0.42, f"{label}: {n:,}", fontsize=13.5, weight="bold")
ax.set_xlim(0, 100); ax.set_ylim(1.6, -0.8); ax.axis("off")
for j, (k, c) in enumerate(cols.items()):
    lx, ly = 0.05 + (j % 3) * 0.31, 0.11 - (j // 3) * 0.06
    fig.patches.append(plt.Rectangle((lx, ly - 0.015), 0.022, 0.03, fc=c, ec="none", transform=fig.transFigure, figure=fig))
    fig.text(lx + 0.03, ly, k, fontsize=12, va="center")
fig.text(0.05, 0.92, "How a server's tool list changed in size", fontsize=15, weight="bold")
fig.text(0.05, 0.885, "Tokens at the first reading (before 15 Oct) and the last (after 30 Nov 2026),\n"
         "servers read across the whole span; three mass hosts left out", fontsize=12.5, color=INK2, va="top")
save(fig, "outcome")

# ---- concentration: share of all added tokens carried by the biggest growers -------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 5.2))
fig.subplots_adjust(left=0.12, right=0.95, top=0.80, bottom=0.13)
for rows, color, label in ((R, BLUE, "remote"), (P, DARK, "packages")):
    gains = sorted((l - f for f, l, *_ in rows if l > f), reverse=True)
    tot = sum(gains)
    xs, ys, acc = [0], [0], 0
    for i, g in enumerate(gains, 1):
        acc += g
        xs.append(100 * i / len(gains)); ys.append(100 * acc / tot)
    ax.plot(xs, ys, color=color, lw=2.4)
    k1 = max(1, len(gains) // 100); k10 = max(1, len(gains) // 10)
    s1, s10 = 100 * sum(gains[:k1]) / tot, 100 * sum(gains[:k10]) / tot
    ax.annotate(f"{label}: top 1% of growers\n= {s1:.0f}% of added tokens", (1, s1),
                xytext=(14, s1 - 12) if color == BLUE else (24, 12),
                fontsize=12, color=color, arrowprops=dict(arrowstyle="-", color=color, lw=0.8))
    ax.plot([10], [s10], marker="o", color=color, ms=5)
    ax.text(11.5, s10 - 4, f"top 10%: {s10:.0f}%", fontsize=12, color=color)
ax.set_xlim(0, 100); ax.set_ylim(0, 102)
ax.set_xlabel("servers whose list grew, largest growth first (%)", fontsize=13, color=INK2)
ax.set_ylabel("share of all tokens added (%)", fontsize=13, color=INK2)
ax.tick_params(labelsize=12.5, colors=INK2)
ax.grid(color=LIGHT, lw=0.7)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
fig.text(0.05, 0.94, "A few servers carry most of the growth", fontsize=15, weight="bold")
fig.text(0.05, 0.905, "Cumulative share of all tokens added, servers sorted by how much their list grew", fontsize=12.5,
         color=INK2, va="top")
save(fig, "concentration")
print("ok", first, last, grew)
