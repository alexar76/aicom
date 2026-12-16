"""Figures for the lifetime article (study 7).

    python3 make_figures.py OUTDIR

Reads outcomes.json (lifetime.sql) and survival.json (survival.py) beside this file. Outputs cover.png (1600x672),
outcomes.{png,svg} and survival.{png,svg}. Blue = answered and still answering; orange = answered, then stopped
(gone); greys = never answered or closed to crawlers. Every bar carries its number.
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
BLUE, ORANGE, DARK, MID, LIGHT = "#2a78d6", "#eb6834", "#6f6d68", "#b9b7b0", "#dedcd5"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
O = json.loads((HERE / "outcomes.json").read_text())
S = json.loads((HERE / "survival.json").read_text())


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


def steps(curve, until):
    xs, ys = [0], [1.0]
    for d, s in curve[1:]:
        xs += [d, d]; ys += [ys[-1], s]
    xs.append(until); ys.append(ys[-1])
    return xs, [100 * y for y in ys]


# ---- cover: the survival line, large -------------------------------------------------------------------------------
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0.52, 0.2, 0.43, 0.62])
xs, ys = steps(S["curve_all"], 67)
ax.plot(xs, ys, color=BLUE, lw=5)
ax.set_ylim(80, 100.5); ax.set_xlim(0, 68)
ax.set_yticks([80, 90, 100]); ax.set_yticklabels(["80%", "90%", "100%"], fontsize=15, color=INK2)
ax.set_xticks([0, 30, 60]); ax.set_xticklabels(["day 0", "30", "60 days"], fontsize=15, color=INK2)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
tx = fig.add_axes([0, 0, 1, 1]); tx.set_xlim(0, 16); tx.set_ylim(0, 6.72); tx.axis("off")
tx.text(0.8, 4.6, f"{100 * S['survival_all']['60']:.0f}%", fontsize=150, weight="bold", color=BLUE, va="center")
tx.text(0.85, 2.55, "of remote MCP servers that answered once\nstill answer 60 days later", fontsize=25,
        color=INK, va="center", linespacing=1.35)
tx.text(0.85, 1.25, f"{O['never_login'] + O['never_robots'] + O['never_other']:,} of {O['endpoints']:,} registered "
        "endpoints never answered at all", fontsize=17, color=ORANGE, va="center")
tx.text(0.85, 0.5, "HISTOR readings, 23 September to 14 December 2026", fontsize=14, color=INK2)
tx.text(15.2, 0.5, "modelmarket.dev", fontsize=14, color=INK2, ha="right")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- outcomes: what happened to every registered remote endpoint -------------------------------------------------------
rows = [
    ("Never answered", None, None),
    ("401: needs credentials", O["never_login"], MID),
    ("closed to crawlers (robots.txt)", O["never_robots"], LIGHT),
    ("broken: bad protocol, 404, private\naddress, refused, 5xx …", O["never_other"], DARK),
    ("Answered at least once", None, None),
    ("still answering (last 14 days)", O["answered_alive"], BLUE),
    ("then closed to crawlers", O["answered_then_robots"], LIGHT),
    ("then stopped answering", O["answered_gone"], ORANGE),
    ("not read enough lately to tell", O["answered_unknown"], MID),
]
fig, ax = plt.subplots(figsize=(7.2, 8.4))
fig.subplots_adjust(left=0.05, right=0.97, top=0.85, bottom=0.04)
y = 0
mx = max(r[1] or 0 for r in rows)
for label, n, color in rows:
    if n is None:
        ax.text(0, y, label, fontsize=13, weight="bold", va="center")
    else:
        ax.barh(y + 0.42, n / mx * 100, height=0.42, color=color, left=0)
        ax.text(0, y - 0.05, label, fontsize=13, va="center", color=INK, linespacing=1.1)
        ax.text(n / mx * 100 + 1, y + 0.42, f"{n:,}", fontsize=13.5, va="center", weight="bold")
    y += 1.15 if n is not None else 0.75
ax.set_ylim(y, -0.6); ax.set_xlim(0, 118); ax.axis("off")
fig.text(0.05, 0.955, f"What happened to {O['endpoints']:,} remote MCP endpoints", fontsize=15, weight="bold")
fig.text(0.05, 0.925, "Official registry entries read by HISTOR, 23 Sep – 14 Dec 2026.\nState at the last readings; three hosts with over 1,000 endpoints\neach left out.", fontsize=12.5, color=INK2, va="top")
save(fig, "outcomes")

# ---- survival curves ---------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 5.6))
fig.subplots_adjust(left=0.12, right=0.95, top=0.76, bottom=0.13)
xs, ys = steps(S["curve_all"], 67)
ax.plot(xs, ys, color=BLUE, lw=2.6)
xc, yc = steps(S["curve_cohort"], 60)
ax.plot(xc, yc, color=DARK, lw=1.8, ls=(0, (4, 2)))
ax.text(67, ys[-1] - 0.6, f"all {S['counts']['answered_once']:,}\nthat answered: {ys[-1]:.1f}%", fontsize=12.5,
        ha="right", va="top", color=BLUE)
ax.text(60, yc[-1] + 1.6, f"listed from 1 Oct\n({S['cohort_size']:,}): {yc[-1]:.1f}%", fontsize=12.5, ha="right",
        va="bottom", color=DARK)
ax.set_ylim(86, 100.3); ax.set_xlim(0, 69)
ax.set_yticks([86, 90, 95, 100]); ax.set_yticklabels(["86%", "90%", "95%", "100%"], fontsize=12.5, color=INK2)
ax.set_xlabel("days since the endpoint first answered", fontsize=13, color=INK2)
ax.tick_params(axis="x", labelsize=12.5, colors=INK2)
ax.grid(axis="y", color=LIGHT, lw=0.8)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
for s in ("left", "bottom"):
    ax.spines[s].set_color(LIGHT)
fig.text(0.05, 0.94, "Once an MCP endpoint answers, it keeps answering", fontsize=15, weight="bold")
fig.text(0.05, 0.905, "Kaplan-Meier: share still answering by age. Stopped = no answer\nin the last 14 days despite ≥3 readings; answering endpoints are\ncounted up to 30 Nov, the last moment a stop could be seen.", fontsize=12, color=INK2, va="top")
save(fig, "survival")
print("ok")
