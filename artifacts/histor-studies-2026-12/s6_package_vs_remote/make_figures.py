"""Figures for the package-vs-remote article (study 6).

    python3 make_figures.py OUTDIR

Reads pairs.json (fields.py) beside this file. Outputs cover.png (1600x672), verdicts.{png,svg}, fields.{png,svg}.
Blue = the two halves serve the identical list; oranges and greys = they differ, by how.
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
BLUE, ORANGE, DARK, LIGHT, PALE, ORANGE2 = "#2a78d6", "#eb6834", "#6f6d68", "#dedcd5", "#9cc0ec", "#f4a582"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
D = json.loads((HERE / "pairs.json").read_text())
V = dict(D["verdicts"])
N = D["names"]
ORDER = [("identical", "identical list", BLUE), ("same names, other text or schemas", "same names, other text", ORANGE),
         ("package has more tools", "package has more tools", ORANGE2), ("remote has more tools", "remote has more tools", ORANGE2),
         ("overlap, each has tools the other lacks", "each has tools the other lacks", DARK),
         ("no tool in common", "no tool in common", LIGHT)]


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover ----------------------------------------------------------------------------------------------------------
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 16); ax.set_ylim(0, 6.72); ax.axis("off")
for x, title, sub in ((0.8, "npm / PyPI package", "run locally over stdio"), (9.4, "remote endpoint", "https, streamable HTTP")):
    ax.add_patch(plt.Rectangle((x, 3.35), 5.8, 2.6, fc="white", ec=LIGHT, lw=1.8))
    ax.text(x + 0.35, 5.25, title, fontsize=30, weight="bold", va="center")
    ax.text(x + 0.38, 4.45, sub, fontsize=19, color=INK2, va="center")
    ax.text(x + 0.38, 3.8, "same registry entry", fontsize=17, color=INK2, va="center")
ax.text(8.0, 4.65, "≠", fontsize=110, ha="center", va="center", color=ORANGE)
x = 0.8
for key, label, color in ORDER:
    w = 14.4 * V.get(key, 0) / N
    ax.add_patch(plt.Rectangle((x, 1.55), w, 0.6, fc=color, ec=SURF, lw=1.5))
    x += w
ax.text(0.8, 2.6, f"Only {V['identical']} of {N} entries ({100 * V['identical'] / N:.0f}%) serve the same tool list both ways",
        fontsize=23, va="center")
ax.text(0.8, 0.85, "registry entries with a live package and a live remote · HISTOR, 14 Dec 2026", fontsize=14, color=INK2)
ax.text(15.2, 0.85, "modelmarket.dev", fontsize=14, color=INK2, ha="right")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- verdicts -------------------------------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(7.2, 5.0))
fig.subplots_adjust(left=0.43, right=0.93, top=0.80, bottom=0.07)
vals = [V.get(k, 0) for k, _, _ in ORDER]
ax.barh(range(len(ORDER)), vals, color=[c for _, _, c in ORDER], height=0.66)
for i, v in enumerate(vals):
    ax.text(v + 4, i, f"{v}  ({100 * v / N:.0f}%)", va="center", fontsize=12.5)
ax.set_yticks(range(len(ORDER))); ax.set_yticklabels([l for _, l, _ in ORDER], fontsize=13)
ax.invert_yaxis(); ax.set_xticks([]); ax.set_xlim(0, max(vals) * 1.35)
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
fig.text(0.05, 0.94, "Package vs remote: how the two lists compare", fontsize=15, weight="bold")
fig.text(0.05, 0.905, f"{N} registry entries whose package and remote both served a tool list in the two weeks\n"
         "to 14 Dec 2026; one comparison per entry (its closest pair)", fontsize=12.5, color=INK2, va="top")
save(fig, "verdicts")

# ---- fields: what differs when the names match --------------------------------------------------------------------------
S = D["same_names_other_text"]
rows = [("description", "description"), ("inputSchema", "input schema"), ("outputSchema", "output schema")]
fig, ax = plt.subplots(figsize=(7.2, 3.8))
fig.subplots_adjust(left=0.24, right=0.93, top=0.70, bottom=0.08)
vals = [S["names_differing_by_field"].get(k, 0) for k, _ in rows]
tv = [S["tools_differing_by_field"].get(k, 0) for k, _ in rows]
ax.barh(range(3), vals, color=ORANGE, height=0.6)
for i, (v, t) in enumerate(zip(vals, tv)):
    ax.text(v + 2, i, f"{v} of {S['names']} entries · {t:,} tools", va="center", fontsize=12.5)
ax.set_yticks(range(3)); ax.set_yticklabels([l for _, l in rows], fontsize=13.5)
ax.invert_yaxis(); ax.set_xticks([]); ax.set_xlim(0, S["names"] * 1.45)
for s in ("top", "right", "bottom"):
    ax.spines[s].set_visible(False)
ax.spines["left"].set_color(LIGHT)
fig.text(0.05, 0.92, "Same tool names, different definitions", fontsize=15, weight="bold")
fig.text(0.05, 0.86, f"The {S['names']} entries whose two halves list the same names: which fields differ\n"
         f"({S['tools_compared']:,} tools compared one by one)", fontsize=12.5, color=INK2, va="top")
save(fig, "fields")
print("ok")
