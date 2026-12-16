"""Figures for the change-timing article (study 8).

    python3 make_figures.py OUTDIR

Reads timing.json (timing2.sql) beside this file. Rate = timed changes per 1,000 pairs of consecutive readings at
most 2 hours apart (the chance that a given hour-long-ish window of an endpoint contains a change). Outputs
cover.png (1600x672, weekday x hour heat map), hours.{png,svg}, weekdays.{png,svg}.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, DARK, LIGHT, PALE = "#2a78d6", "#eb6834", "#6f6d68", "#dedcd5", "#9cc0ec"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
T = json.loads((HERE / "timing.json").read_text())
DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
CMAP = LinearSegmentedColormap.from_list("b", ["#f3f2ee", PALE, BLUE, "#123f7a"])


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: heat map --------------------------------------------------------------------------------------------------
grid = [[0.0] * 24 for _ in range(7)]
for c in T["grid"]:
    grid[c["d"] - 1][c["h"]] = 1000 * c["changes"] / c["pairs"] if c["pairs"] else 0
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0.08, 0.17, 0.62, 0.62])
ax.imshow(grid, aspect="auto", cmap=CMAP, vmin=4, vmax=14)
ax.set_yticks(range(7)); ax.set_yticklabels(DAYS, fontsize=15)
ax.set_xticks(range(0, 24, 3)); ax.set_xticklabels([f"{h:02d}:00" for h in range(0, 24, 3)], fontsize=13, color=INK2)
for s in ax.spines.values():
    s.set_visible(False)
ax.tick_params(length=0)
tx = fig.add_axes([0, 0, 1, 1]); tx.set_xlim(0, 16); tx.set_ylim(0, 6.72); tx.axis("off")
tx.text(1.28, 6.05, "When remote MCP servers change their tool lists (UTC)", fontsize=27, weight="bold", va="center")
hours = {h["h"]: 1000 * h["changes"] / h["pairs"] for h in T["hours"]}
peak = max(hours, key=hours.get); low = min(hours, key=hours.get)
tx.text(11.75, 4.4, f"{peak:02d}:00", fontsize=60, weight="bold", color=BLUE, va="center")
tx.text(11.8, 3.45, f"busiest hour: {hours[peak] / hours[low]:.1f}× the\nquietest ({low:02d}:00 UTC)", fontsize=18,
        va="center", linespacing=1.3)
tx.text(11.8, 2.2, "Friday is as busy as Monday;\nonly Sunday is quieter", fontsize=18, color=INK2, va="center",
        linespacing=1.3)
tx.text(1.28, 0.45, f"{T['timed_changes']:,} changes timed to within 2 hours · HISTOR · modelmarket.dev", fontsize=14,
        color=INK2)
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- hours ----------------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 4.8))
fig.subplots_adjust(left=0.10, right=0.97, top=0.72, bottom=0.14)
hs = sorted(hours)
ax.bar(hs, [hours[h] for h in hs], color=[BLUE if 13 <= h <= 19 else PALE for h in hs], width=0.75)
ax.set_xticks(range(0, 24, 3)); ax.set_xticklabels([f"{h:02d}" for h in range(0, 24, 3)], fontsize=12.5, color=INK2)
ax.set_xlabel("hour of day, UTC", fontsize=13, color=INK2)
ax.set_ylabel("changes per 1,000 reading pairs", fontsize=12.5, color=INK2)
ax.tick_params(axis="y", labelsize=12.5, colors=INK2)
ax.grid(axis="y", color=LIGHT, lw=0.7)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
ax.annotate(f"{peak:02d}:00  {hours[peak]:.1f}", (peak, hours[peak]), xytext=(0, 6), textcoords="offset points",
            ha="center", fontsize=12.5, color=BLUE)
fig.text(0.05, 0.94, "Tool-list changes by hour of day", fontsize=15, weight="bold")
fig.text(0.05, 0.905, "Remote endpoints; rate per 1,000 pairs of consecutive readings ≤2 h\napart, so hours with more readings do not count more. Blue: 13:00–19:59\nUTC (8 am–3 pm US Eastern, 2–9 pm Central Europe).",
         fontsize=12, color=INK2, va="top")
save(fig, "hours")

# ---- weekdays ---------------------------------------------------------------------------------------------------------------
wd = {w["d"]: 1000 * w["changes"] / w["pairs"] for w in T["weekdays"]}
fig, ax = plt.subplots(figsize=(7.2, 4.2))
fig.subplots_adjust(left=0.10, right=0.97, top=0.76, bottom=0.10)
ax.bar(range(7), [wd[d] for d in range(1, 8)], color=[PALE if d >= 6 else BLUE for d in range(1, 8)], width=0.7)
for i, d in enumerate(range(1, 8)):
    ax.text(i, wd[d] + 0.15, f"{wd[d]:.1f}", ha="center", fontsize=12.5)
ax.set_xticks(range(7)); ax.set_xticklabels(DAYS, fontsize=13.5)
ax.set_ylim(0, max(wd.values()) * 1.2)
ax.tick_params(axis="y", labelsize=12.5, colors=INK2)
ax.grid(axis="y", color=LIGHT, lw=0.7)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
fig.text(0.05, 0.94, "Tool-list changes by weekday", fontsize=15, weight="bold")
fig.text(0.05, 0.895, "Changes per 1,000 reading pairs, weekday of the change in UTC, 24 Sep – 14 Dec 2026",
         fontsize=12, color=INK2, va="top")
save(fig, "weekdays")
print("ok", peak, low)
