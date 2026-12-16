"""Figures for the mass-publishing / clones article (study 3).

    python3 make_figures_clones.py OUTDIR

Reads hosts.json (hosts.py) and summary.json (analyze.py) beside this file. Outputs cover.png (1600x672),
hostsize.{png,svg} and anatomy.{png,svg}. Colours: the three mass hosts in blue, orange and dark grey; every other
endpoint light grey. Numbers on every bar.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, DARK, LIGHT, PALE = "#2a78d6", "#eb6834", "#4a4946", "#dedcd5", "#9cc0ec"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
H = json.loads((HERE / "hosts.json").read_text())
S = json.loads((HERE / "summary.json").read_text())
MASS = H["mass_hosts"]
ORDER = sorted(MASS, key=lambda h: -MASS[h]["live_endpoints"])
COL = dict(zip(ORDER, (BLUE, ORANGE, DARK)))
SHORT = {"agent-observatory-sensor.nolimit-observatory.workers.dev": "one workers.dev host",
         "gateway.pipeworx.io": "gateway.pipeworx.io", "api.mcp.ai": "api.mcp.ai"}


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: every live remote endpoint as one cell; the three mass hosts coloured ------------------------------------
N = H["live_endpoints"]
cols, rows = 220, (N + 219) // 220
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0.04, 0.17, 0.92, 0.55]); ax.set_xlim(0, cols); ax.set_ylim(rows, 0); ax.axis("off")
cells = []
for h in ORDER:
    cells += [COL[h]] * MASS[h]["live_endpoints"]
cells += [LIGHT] * (N - len(cells))
for i, c in enumerate(cells):
    ax.add_patch(Rectangle((i % cols, i // cols), 0.86, 0.86, fc=c, ec="none"))
tx = fig.add_axes([0, 0, 1, 1]); tx.set_xlim(0, 16); tx.set_ylim(0, 6.72); tx.axis("off")
share = sum(MASS[h]["live_endpoints"] for h in ORDER) / N
tx.text(0.64, 6.05, f"{N:,} live remote MCP servers. Three hosts serve {sum(MASS[h]['live_endpoints'] for h in ORDER):,} of them "
        f"({100 * share:.0f}%).", fontsize=27, weight="bold", va="center")
x = 0.64
for h in ORDER:
    tx.add_patch(Rectangle((x, 0.62), 0.3, 0.3, fc=COL[h], ec="none"))
    lab = f"{SHORT[h]}  {MASS[h]['live_endpoints']:,}"
    tx.text(x + 0.42, 0.77, lab, fontsize=16, va="center")
    x += 0.42 + 0.115 * len(lab) + 0.5
tx.text(15.36, 0.77, "modelmarket.dev", fontsize=14, color=INK2, ha="right", va="center")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- host size: endpoints by how many endpoints their host serves ---------------------------------------------------
B = H["buckets"]
labels = {"1": "1 endpoint", "2-9": "2–9", "10-99": "10–99", "100-999": "100–999", "1000+": "over 1,000"}
fig, ax = plt.subplots(figsize=(7.2, 5.2))
fig.subplots_adjust(left=0.30, right=0.92, top=0.78, bottom=0.08)
keys = list(B)
ax.barh(range(len(keys)), [B[k]["endpoints"] for k in keys], color=[LIGHT, LIGHT, LIGHT, LIGHT, BLUE], height=0.66)
for i, k in enumerate(keys):
    ax.text(B[k]["endpoints"] + 250, i, f"{B[k]['endpoints']:,} endpoints\non {B[k]['hosts']:,} host{'s' if B[k]['hosts'] != 1 else ''}",
            va="center", fontsize=12.5, linespacing=1.1)
ax.set_yticks(range(len(keys))); ax.set_yticklabels([labels[k] for k in keys], fontsize=13.5)
ax.invert_yaxis(); ax.set_xticks([]); ax.set_xlim(0, 28000)
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
fig.text(0.05, 0.94, "Endpoints by the size of the host that serves them", fontsize=15, weight="bold")
fig.text(0.05, 0.90, f"{N:,} live remote MCP endpoints on {H['live_hosts']:,} hosts; rows group hosts by how many\n"
         "registry endpoints each one serves (14 Dec 2026)", fontsize=12.5, color=INK2, va="top")
fig.text(0.05, 0.86 - 0.075, "endpoints per host", fontsize=12, color=INK2)
save(fig, "hostsize")

# ---- anatomy: shared core vs specific tools per endpoint, and tokens -------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 5.0))
fig.subplots_adjust(left=0.05, right=0.97, top=0.70, bottom=0.08)
for i, h in enumerate(ORDER):
    m = MASS[h]
    core = len(m["core_names"])
    own = max(m["median_tools"] - core, 0)
    y = i * 1.25
    ax.barh(y, core, color=COL[h], height=0.5)
    ax.barh(y, own, left=core, color=PALE if COL[h] == BLUE else LIGHT, height=0.5, hatch="//", edgecolor=SURF)
    ax.text(0, y - 0.47, f"{SHORT[h]}: {m['live_endpoints']:,} endpoints, {m['distinct_tool_sets']:,} different lists",
            fontsize=13, weight="bold", va="center")
    ax.text(core + own + 0.5, y, f"{core} shared + {own} own  ·  {m['median_tokens']:,} tokens each", fontsize=12.5,
            va="center")
ax.set_ylim(len(ORDER) * 1.25 - 0.4, -0.9); ax.set_xlim(0, 60); ax.axis("off")
fig.text(0.05, 0.94, "One catalogue, thousands of registry entries", fontsize=15, weight="bold")
fig.text(0.05, 0.90, "Tools on a typical endpoint of each host: the names on at least\n90% of that host's endpoints (solid) and the rest (hatched).\nTokens: median list, o200k_base.", fontsize=12.5, color=INK2, va="top")
save(fig, "anatomy")
print("ok", share)
