"""python3 -I make_page.py CSS_FROM.html OUTDIR : index.html beside OUTDIR/summary.json and first-changes.csv."""
import json
import re
import sys
from pathlib import Path

css = re.search(r"<style>(.*?)</style>", Path(sys.argv[1]).read_text(), re.S).group(1)
out = Path(sys.argv[2])
r = json.loads((out / "summary.json").read_text())
n, changed, curve = r["servers"], r["changed"], r["stillMatchingByDay"]
half = next(d for d, v in enumerate(curve) if v <= 100 - r["changedShare"] / 2)
pct = lambda a, b: f"{100 * a / b:.0f}"

# Figure 1: one series, y from 50 to 100 %.
X, Y = (lambda d: 52 + d * 20), (lambda v: 20 + (100 - v) * 5)
grid = "".join(f'<line x1="52" x2="652" y1="{Y(v)}" y2="{Y(v)}" stroke="#2c3d36"/><text x="44" y="{Y(v) + 5}" text-anchor="end">{v}%</text>' for v in (100, 90, 80, 70, 60))
ticks = "".join(f'<text x="{X(d)}" y="250" text-anchor="{"end" if d == 30 else "middle"}">{"20 Nov" if d == 0 else "20 Dec" if d == 30 else f"day {d}"}</text>' for d in (0, 10, 20, 30))
line = " ".join(f"{X(d)},{Y(v):.1f}" for d, v in enumerate(curve))
dots = "".join(f'<circle cx="{X(d)}" cy="{Y(v):.1f}" r="9" fill="transparent"><title>day {d}: {v}% still match</title></circle>' for d, v in enumerate(curve))
marks = "".join(f'<circle cx="{X(d)}" cy="{Y(curve[d]):.1f}" r="4.5" fill="#8fe0b8" stroke="#101817" stroke-width="2"/><text class="v" x="{X(d) + dx}" y="{Y(curve[d]) - 12:.1f}" text-anchor="{a}">{curve[d]:.0f}%</text>' for d, dx, a in ((7, 4, "start"), (30, 0, "end")))
fig1 = f'<svg viewBox="0 0 672 262" role="img" aria-label="Share of {n:,} remote MCP servers whose tool list still equals the one of 20 November: {curve[7]:.0f}% after a week, {curve[30]:.0f}% after 30 days">{grid}{ticks}<polyline points="{line}" fill="none" stroke="#8fe0b8" stroke-width="2"/>{marks}{dots}</svg>'
# Figure 2: counts by what changed first, largest first.
bars = ""
for i, (k, v) in enumerate(sorted(r["firstChange"].items(), key=lambda kv: -kv[1])):
    w = v / max(r["firstChange"].values()) * 520
    y = i * 46
    bars += f'<text x="0" y="{y + 14}">{k[0].upper() + k[1:]}</text><rect x="0" y="{y + 20}" width="{w:.0f}" height="14" rx="3" fill="#8fe0b8"><title>{k}: {v:,}</title></rect><text class="v" x="{w + 8:.0f}" y="{y + 32}">{v:,} · {pct(v, changed)}%</text>'
fig2 = f'<svg viewBox="0 0 672 {len(r["firstChange"]) * 46}" role="img" aria-label="What changed first on the {changed:,} servers">{bars}</svg>'
css += "figure{margin:1.6rem 0;max-width:43rem}svg{width:100%;height:auto;font:14px system-ui,sans-serif}svg text{fill:#a9bdb4}svg text.v{fill:#eef5f1;font-weight:600}figcaption{color:#a9bdb4;font-size:.92rem;margin-top:.5rem}pre{background:#0a1110;border:1px solid #2c3d36;border-radius:.4rem;padding:.9rem 1rem;overflow-x:auto;font-size:.88rem;line-height:1.5}ul{max-width:43rem;padding-left:1.2rem}@media(max-width:560px){svg{font-size:19px}}"
title = "A month of pinned MCP tools: a third no longer match"
desc = f"{n:,} remote MCP servers, 20 November to 20 December 2026: {changed:,} changed the tool list a gateway would have pinned, three quarters of them without a new server version."
url = "https://histor.modelmarket.dev/datasets/pins-2026-12/"
body = f'''<nav><a href="/">HISTOR</a> / <a href="/datasets/">Open data</a> / Pins, December 2026</nav>
<h1>{title}</h1>
<p>Suppose a gateway had pinned the tool list of every remote server in the official MCP Registry on 20 November 2026. By 20 December {changed:,} of {n:,} servers ({r["changedShare"]}%) had served a different list at least once. Half of those pins had tripped by day {half}.</p>
<figure>{fig1}<figcaption>Share of servers that had not yet changed the list they served on 20 November. The scale starts at 60%, not at zero.</figcaption></figure>

<h2>What a pin trips on first</h2>
<figure>{fig2}<figcaption>The first change on each of the {changed:,} servers. When several things changed at once, the server is counted in the first group that fits: removed, added, input schema, output schema, description.</figcaption></figure>
<p>On {r["serverVersionDidNotMove"]:,} of them ({pct(r["serverVersionDidNotMove"], changed)}%) the version the server reports was the same before and after, so watching <code>serverInfo.version</code> would have missed it.</p>
<p>A gateway whose pin leaves out the output schema would not notice the {r["firstChange"]["an output schema changed, no input schema"]:,} servers where that came first, until something else changed.</p>

<h2>One change, twenty alerts</h2>
<p>Google’s Kubernetes Engine server (<code>container.googleapis.com/mcp</code>) added one word, <code>maintenancePolicy</code>, to the default field list in the description of a <code>get_cluster</code> parameter. From 17 to 21 December HISTOR read the old and the new list in turns, at least twenty switches between the same two digests. It looks like two versions behind one address while the new one rolled out. A pin compared at every connection reports a change each time; <a href="/s/2a09892d1d0e48c9">the server’s page</a> has the readings.</p>
<p>It rarely goes back for good: {r["backToThePinnedSet"]} of the {changed:,} servers ended the month on the list they started with.</p>

<h2>What to do with an alert</h2>
<p>An alert says that the list changed. It does not say whether it changed for everyone or only for you. The <a href="/datasets/baseline/">signed daily baseline</a> answers that on your own machine:</p>
<pre><code>python3 histor_baseline.py check https://mcp.context7.com/mcp
https://mcp.context7.com/mcp: same (2 tools, the public set since 2026-12-07)</code></pre>
<p><code>same</code> means the publisher changed it for every client without an account: read the change and pin again. <code>different</code> means HISTOR was given another list: look before you approve.</p>

<h2>How it was counted</h2>
<ul>
<li>Remote servers in the official MCP Registry that HISTOR had read before 20 November 16:30 UTC and still read on 17–20 December, without an account. Servers that want a sign-in are not here, and they may behave differently.</li>
<li>A change is a different <a href="https://github.com/alexar76/mcp-tool-set-digest">tool-set digest</a>: name, description, input schema and output schema of every tool. The order of tools and the annotations do not count.</li>
<li>Four hosts with more than 1,000 endpoints each are left out: {", ".join(f"<code>{h}</code>" for h in r["hostsLeftOut"])}. With every remaining host counted once, the share is {r["meanShareWithEachHostOnce"]}%.</li>
<li>HISTOR reads a server from once a day to every half hour. A change that came and went between two readings is not counted.</li>
<li>npm and PyPI packages are not in this report. A package’s tools change with its version, and a gateway can pin the version.</li>
</ul>
<h2>Data</h2>
<p><a class="download" href="first-changes.csv">First change of each server (CSV)</a></p>
<p><a href="summary.json">summary.json</a> has the numbers behind both figures. CC BY 4.0. Current totals are on <a href="/mcp-statistics">MCP statistics</a>.</p>
<footer>Published 23 December 2026. Corrections: <a href="mailto:qwezzy721@gmail.com">qwezzy721@gmail.com</a>.</footer>'''
(out / "index.html").write_text(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} | HISTOR</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article"><meta property="og:url" content="{url}">
<meta property="og:title" content="{title}"><meta property="og:description" content="{desc}">
<meta property="og:image" content="https://histor.modelmarket.dev/assets/og.png"><meta name="twitter:card" content="summary_large_image">
<style>{css}</style></head>
<body><main>{body}</main></body></html>
''')
print(half, desc)
