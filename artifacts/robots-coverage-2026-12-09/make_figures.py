"""Figures for the robots.txt coverage article (scheduled for 2026-12-14).

    python3 make_figures.py SUMMARY_JSON OUTDIR

SUMMARY_JSON is aicom/artifacts/robots-coverage-2026-12-09/summary.json: HISTOR's database read on 2026-12-09 at 19:50
UTC (63,051 remote servers listed in the official MCP Registry, the status of HISTOR's last attempt for each, and for a
robots.txt refusal the deciding rule), and the other observers' published digest files fetched at 19:55 UTC. Outputs:
cover.png (1600x672), rules.{png,svg}, coverage.{png,svg}. Portrait figures with large type for phones. Blue #2a78d6 =
the servers closed to HISTOR, greys for the rest; every bar carries its number.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

S, OUT = json.loads(Path(sys.argv[1]).read_text()), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, BLUE2, GREY, GREY2 = "#2a78d6", "#9cc0ea", "#b9b7b0", "#e6e4de"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})


def save(fig, name, svg=True):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    if svg:
        fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


def bare(ax):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.tick_params(left=False, bottom=False)
    ax.set_xticks([])


# 1. What the rules close: whole site, an API prefix, the MCP path by name, another path.
kinds = S["kinds"]
order = ["whole site", "an API prefix", "the MCP path by name", "another path"]
label = {"whole site": "the whole site\n(Disallow: /)", "an API prefix": "an API prefix\n(/api/, /v1/ …)",
         "the MCP path by name": "the MCP path by name\n(/mcp, /mcp/, /api/mcp …)", "another path": "another path"}
note = {"whole site": "1,910 on one host", "the MCP path by name": "982 on one host",
        "an API prefix": "", "another path": ""}
fig, ax = plt.subplots(figsize=(7.2, 7.6))
vals = [kinds[k]["servers"] for k in order]
y = list(range(len(order)))[::-1]
ax.barh(y, vals, color=[BLUE, BLUE, BLUE, BLUE2], height=0.62)
for yi, k, v in zip(y, order, vals):
    ax.text(v + 80, yi + 0.08, f"{v:,}", va="center", fontsize=17, fontweight="bold")
    ax.text(v + 80, yi - 0.24, f"{kinds[k]['sites']:,} sites" + (f" · {note[k]}" if note[k] else ""),
            va="center", fontsize=11.5, color=INK2)
ax.set_yticks(y, [label[k] for k in order], fontsize=13)
ax.set_xlim(0, max(vals) * 1.95)
bare(ax)
fig.suptitle(f"{S['robots_disallowed']:,} remote MCP servers are closed to HISTOR.\nWhat the deciding robots.txt rule closes:",
             x=0.02, ha="left", fontsize=15)
fig.text(0.02, 0.015, "HISTOR's database, 2026-12-09 19:50 UTC. Every rule but one sits in a 'User-agent: *' group.",
         fontsize=10, color=INK2)
fig.tight_layout(rect=(0, 0.04, 1, 0.93))
save(fig, "rules")

# 2. Coverage: listed remote servers -> closed to HISTOR -> read by another observer.
remote, closed = S["remote_servers"], S["robots_disallowed"]
others = S["read_by_other_observers"]
rows = [("remote servers listed", remote, GREY),
        ("closed to HISTOR by robots.txt", closed, BLUE),
        ("…of those, read by another observer", others["any"], BLUE2),
        ("   MCP Transparency Log", others["MCP Transparency Log"], GREY2),
        ("   mcpwatch", others["mcpwatch"], GREY2),
        ("…read by none of these observers", closed - others["any"], BLUE)]
fig, ax = plt.subplots(figsize=(7.2, 7.8))
y = list(range(len(rows)))[::-1]
ax.barh(y, [r[1] for r in rows], color=[r[2] for r in rows], height=0.62)
for yi, (name, v, _c) in zip(y, rows):
    ax.text(v + 600, yi, f"{v:,}", va="center", fontsize=16, fontweight="bold")
ax.set_yticks(y, [r[0] for r in rows], fontsize=13)
ax.set_xlim(0, remote * 1.3)
bare(ax)
fig.suptitle("Who reads the servers HISTOR may not read", x=0.02, ha="left", fontsize=15)
fig.text(0.02, 0.015, "HISTOR's database 2026-12-09 19:50 UTC; the observers' published files 19:55 UTC.\n"
         "mcpwatch's file covers 32,753 servers, the MCP Transparency Log's 61,652;\na row whose digest is null (the observer could not read it) does not count.", fontsize=10, color=INK2)
fig.tight_layout(rect=(0, 0.08, 1, 0.95))
save(fig, "coverage")

# Cover: 1600x672.
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes((0, 0, 1, 1))
ax.set_xlim(0, 100)
ax.set_ylim(0, 42)
ax.axis("off")
cells, cols = 100, 25
closed_cells = round(100 * closed / remote)
for i in range(cells):
    r, c = divmod(i, cols)
    ax.add_patch(plt.Rectangle((52 + c * 1.85, 30 - r * 6.2), 1.5, 5.2, color=BLUE if i < closed_cells else GREY2))
ax.text(4, 27, f"{100 * closed / remote:.0f}%", fontsize=110, fontweight="bold", color=BLUE, va="center")
ax.text(4, 13.5, "of remote MCP servers tell crawlers\nto keep off their tool list", fontsize=30, va="center", color=INK)
ax.text(4, 4.5, "robots.txt, read for 63,051 servers · 2026-12-09", fontsize=17, color=INK2)
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)
print("ok", sorted(p.name for p in OUT.iterdir()))
