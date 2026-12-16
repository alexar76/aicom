"""Figures for the post-quantum TLS article (study 9).

    python3 make_figures.py OUTDIR

Reads summary.json (analyze.py) and client_offers.out (client_offers.sh) beside this file. Outputs cover.png
(1600x672), providers.{png,svg}, clients.{png,svg}. Blue = the host's TLS accepts the X25519MLKEM768 hybrid; orange =
TLS 1.3 with classical key exchange only; dark grey = TLS 1.2 only; light grey = no TLS answer. Every bar also carries
its numbers as text.
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = Path(sys.argv[1])
OUT.mkdir(parents=True, exist_ok=True)
BLUE, ORANGE, DARK, LIGHT = "#2a78d6", "#eb6834", "#6f6d68", "#dedcd5"
SURF, INK, INK2 = "#fcfcfb", "#0b0b0b", "#52514e"
plt.rcParams.update({"font.family": ["Helvetica", "Arial Unicode MS", "DejaVu Sans"], "svg.fonttype": "none",
                     "text.color": INK, "figure.facecolor": SURF, "axes.facecolor": SURF})
S = json.loads((HERE / "summary.json").read_text())
live = S["populations"]["live_hosts"]
CLASSES = [("TLS 1.3 + X25519MLKEM768", BLUE, "post-quantum hybrid"), ("TLS 1.3, classical only", ORANGE, "classical only"),
           ("TLS 1.2 only", DARK, "TLS 1.2 only"), ("no TLS answer", LIGHT, "no TLS answer")]
tot = dict(live["tls"])
N = live["hosts"]
hyb = tot["TLS 1.3 + X25519MLKEM768"]


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=200, facecolor=fig.get_facecolor())
    fig.savefig(OUT / f"{name}.svg", facecolor=fig.get_facecolor())
    plt.close(fig)


# ---- cover: one bar of every live host, split by key exchange ---------------------------------------------------------
fig = plt.figure(figsize=(16, 6.72), dpi=100)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 16); ax.set_ylim(0, 6.72); ax.axis("off")
ax.text(0.8, 4.55, f"{round(100 * hyb / N)}%", fontsize=170, weight="bold", color=BLUE, va="center")
ax.text(0.85, 2.55, "of remote MCP hosts accept a post-quantum\nkey exchange (X25519MLKEM768) today",
        fontsize=26, color=INK, va="center", linespacing=1.35)
pt = live["provider_tls"]
def pct(p):
    c = pt[p]; return 100 * c.get("TLS 1.3 + X25519MLKEM768", 0) / sum(c.values())
for k, p in enumerate(["Cloudflare", "Amazon (AWS)", "Hetzner", "DigitalOcean"]):
    y = 5.55 - k * 0.78
    ax.text(10.2, y, p, fontsize=22, color=INK, va="center")
    v = pct(p)
    ax.text(15.15, y, f"{v:.1f}%" if 99 < v < 100 else f"{v:.0f}%", fontsize=26, weight="bold", va="center", ha="right",
            color=BLUE if v >= 75 else ORANGE)
x = 0.85
for key, color, label in CLASSES:
    w = 14.3 * tot.get(key, 0) / N
    ax.add_patch(FancyBboxPatch((x, 0.95), max(w, 0.02), 0.55, boxstyle="square,pad=0", fc=color, ec=SURF, lw=1.5))
    x += w
ax.text(0.85, 0.55, f"{N:,} hosts that served an MCP tool list in the two weeks to 14 December 2026", fontsize=15, color=INK2)
ax.text(15.15, 0.55, "modelmarket.dev", fontsize=15, color=INK2, ha="right")
fig.savefig(OUT / "cover.png", dpi=100, facecolor=SURF)
plt.close(fig)

# ---- providers: stacked horizontal bars, portrait for phones ------------------------------------------------------------
prov = dict(live["providers"])
order = [p for p, _ in sorted(prov.items(), key=lambda kv: -kv[1]) if p not in ("other", "no address", "unmapped")][:11]
order += ["other"]
rows = [(p, live["provider_tls"].get(p, {})) for p in order]
fig, ax = plt.subplots(figsize=(7.2, 9.4))
fig.subplots_adjust(left=0.30, right=0.97, top=0.86, bottom=0.08)
for i, (p, counts) in enumerate(rows):
    n = sum(counts.values())
    left = 0
    for key, color, _ in CLASSES:
        v = counts.get(key, 0) / n * 100
        ax.barh(i, v, left=left, color=color, height=0.68, edgecolor=SURF, linewidth=0.8)
        left += v
    share = counts.get("TLS 1.3 + X25519MLKEM768", 0) / n * 100
    label = "other networks" if p == "other" else p
    ax.text(-2, i, f"{label}\n{n:,} hosts", ha="right", va="center", fontsize=13, linespacing=1.15)
    txt = f"{share:.1f}%" if 99 < share < 100 else f"{share:.0f}%"
    ax.text(min(share, 96) - 1.5 if share > 12 else share + 1.5, i, txt, va="center",
            ha="right" if share > 12 else "left", fontsize=13, color="white" if share > 12 else INK, weight="bold")
ax.set_ylim(len(rows) - 0.5, -0.5)
ax.set_xlim(0, 100)
ax.set_yticks([])
ax.set_xticks([0, 25, 50, 75, 100]); ax.set_xticklabels(["0", "25%", "50%", "75%", "100%"], fontsize=12.5, color=INK2)
for s in ("top", "right", "left"):
    ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color(LIGHT)
fig.text(0.03, 0.965, "Who accepts a post-quantum key exchange", fontsize=15, weight="bold")
fig.text(0.03, 0.93, f"{N:,} live remote MCP hosts by network (origin AS of the host's address),\n"
         "share of each network's hosts by what their TLS accepts", fontsize=13, color=INK2, va="top")
lx = 0.03
for key, color, label in CLASSES:
    fig.patches.append(FancyBboxPatch((lx, 0.025), 0.022, 0.016, boxstyle="square,pad=0", fc=color, ec="none",
                                      transform=fig.transFigure, figure=fig))
    fig.text(lx + 0.028, 0.033, label, fontsize=12, va="center")
    lx += 0.028 + 0.0115 * len(label) + 0.04
save(fig, "providers")

# ---- clients: which runtimes offer the hybrid by default -------------------------------------------------------------
lines = [l for l in (HERE / "client_offers.out").read_text().splitlines() if "key shares offered" in l]
clients = []
for l in lines:
    name = l.split("key shares offered")[0].strip()
    offers = "X25519MLKEM768" in l.split("chosen:")[0]
    lib = l.split("chosen:")[1].split(None, 1)[1].strip()
    lib = " ".join(lib.split()[:2])
    clients.append((name, offers, lib))
fig = plt.figure(figsize=(7.2, 0.62 * len(clients) + 1.5))
H = 0.62 * len(clients) + 1.5
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 7.2); ax.set_ylim(0, H); ax.axis("off")
ax.text(0.3, H - 0.45, "What an MCP client offers by default", fontsize=15, weight="bold", va="center")
ax.text(0.3, H - 0.85, "Official Docker images, default TLS settings, against a server that prefers the hybrid",
        fontsize=12.5, color=INK2, va="center")
for i, (name, offers, lib) in enumerate(clients):
    y = H - 1.45 - i * 0.62
    ax.add_patch(FancyBboxPatch((0.3, y - 0.24), 6.6, 0.48, boxstyle="round,pad=0,rounding_size=0.08",
                                fc=BLUE if offers else LIGHT, ec="none"))
    ax.text(0.5, y, name.replace(" bookworm", " (Debian 12 image)"), fontsize=14, va="center",
            color="white" if offers else INK, weight="bold")
    ax.text(3.55, y, lib, fontsize=13, va="center", color="white" if offers else INK2)
    ax.text(6.75, y, "hybrid" if offers else "classical X25519", fontsize=13.5, va="center", ha="right",
            color="white" if offers else INK)
save(fig, "clients")
print("ok", N, hyb)
