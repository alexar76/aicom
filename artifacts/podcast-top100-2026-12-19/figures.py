"""Figures for the top-100 podcasts article, drawn from results-2026-12-19.json (no other numbers).

python3 figures.py <post folder>   writes method.svg, costs.svg, spread.svg, trimmed.svg there; PNGs come from render.cjs.
Colors: one series in violet #6a4ce2 (validated, light surface); Apple's count is context in gray #767676.
"""
import json
import math
import sys
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = json.loads((HERE / 'results-2026-12-19.json').read_text())
VIOLET, GRAY, INK, MUTED, GRID, SURFACE = '#6a4ce2', '#767676', '#191919', '#5c5c5c', '#e6e6e6', '#ffffff'
FONT = "font-family=\"-apple-system, 'Segoe UI', Helvetica, Arial, sans-serif\""


def below_threshold(r):
    """Compare two counts without inferring access or completeness."""
    return r['apple_episodes'] is not None and r['feed']['episodes'] < 0.9 * r['apple_episodes']


READ = [r for r in DATA['rows'] if 'feed' in r]
REVIEW = [r for r in READ if below_threshold(r)]


def name(r, n=34):
    s = r['feed']['name'] or r['chart_name']
    return s if len(s) <= n else s[:n - 1].rstrip() + '…'


def svg(w, h, body, title, desc):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-labelledby="t d"><title id="t">{escape(title)}</title><desc id="d">{escape(desc)}</desc>'
            f'<rect width="{w}" height="{h}" fill="{SURFACE}"/><g {FONT}>{body}</g></svg>\n')


def text(x, y, s, size=15, fill=INK, anchor='start', weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>'


def money(v):
    return f'${v:,.0f}' if v >= 10 else f'${v:,.2f}'


def costs():
    rows = sorted(READ, key=lambda r: -r['feed']['card_usd'])[:15]
    w, left, top, row = 800, 40, 150, 66
    h = top + row * len(rows) + 90
    scale = (w - left - 40) / rows[0]['feed']['card_usd']
    b = [text(40, 52, '15 highest estimates among 95 feeds', 32, weight=700),
         text(40, 88, 'Declared durations on the first RSS page at $0.002 per audio minute', 22, MUTED),
         text(40, 118, '(Speech is Cheap, card price)', 22, MUTED)]
    for i, r in enumerate(rows):
        y = top + i * row
        f = r['feed']
        bw = max(6, f['card_usd'] * scale)
        b.append(text(left, y + 20, name(r, 40), 22, weight=600))
        b.append(text(w - 40, y + 20, f"{money(f['card_usd'])} · {f['hours']:,.0f} h", 22, INK, 'end'))
        b.append(f'<path d="M{left},{y + 30} h{bw - 4} a4,4 0 0 1 4,4 v12 a4,4 0 0 1 -4,4 h-{bw - 4} z" fill="{VIOLET}"/>')
    b.append(text(40, h - 46, f"Apple US top podcasts chart, {DATA['chart']['updated'][5:22]} UTC. Feeds read", 17, MUTED))
    b.append(text(40, h - 22, f"{DATA['measured_at'][:10]} via modelmarket.dev/services/podcast-catalogue.", 17, MUTED))
    return svg(w, h, ''.join(b), 'Highest estimates from the first RSS page of 95 shows',
               '; '.join(f"{name(r, 60)}: {money(r['feed']['card_usd'])} for {r['feed']['hours']:,.0f} hours" for r in rows))


def spread():
    vals = sorted((r['feed']['card_usd'], r) for r in READ)
    w, h, left, right, base = 800, 560, 50, 760, 380
    lo, hi = math.log10(0.01), math.log10(2000)
    x = lambda v: left + (math.log10(max(v, 0.01)) - lo) / (hi - lo) * (right - left)
    b = [text(40, 52, f'What {len(vals)} public feeds cost to transcribe', 32, weight=700),
         text(40, 88, 'One dot per first page · log scale · dashed median', 22, MUTED)]
    for t in (0.01, 0.1, 1, 10, 100, 1000):
        b.append(f'<line x1="{x(t):.1f}" y1="130" x2="{x(t):.1f}" y2="{base + 16}" stroke="{GRID}"/>')
        b.append(text(x(t), base + 46, {0.01: '1¢', 0.1: '10¢'}.get(t, f'${t:,.0f}'), 20, MUTED, 'middle'))
    cols = {}
    for v, r in vals:
        c = round(x(v) / 13)
        k = cols.get(c, 0)
        cols[c] = k + 1
        b.append(f'<circle cx="{x(v):.1f}" cy="{base - 9 - k * 17}" r="7" fill="{VIOLET}" stroke="{SURFACE}" stroke-width="2"/>')
    sv = sorted(v for v, _ in vals)
    med = sv[len(sv) // 2] if len(sv) % 2 else (sv[len(sv) // 2 - 1] + sv[len(sv) // 2]) / 2
    b.append(f'<line x1="{x(med):.1f}" y1="126" x2="{x(med):.1f}" y2="{base + 6}" stroke="{INK}" stroke-width="2" stroke-dasharray="6 5"/>')
    b.append(text(x(med) - 8, 150, f'median {money(med)}', 22, INK, 'end', 700))
    cheapest, dearest = vals[0], vals[-1]
    b.append(text(x(cheapest[0]) - 6, base - 34, f"{name(cheapest[1], 20)} {money(cheapest[0])}", 18, MUTED))
    top_y = base - 9 - (max(cols.values()) - 1) * 17
    b.append(text(x(dearest[0]) + 8, base - 52, money(dearest[0]), 18, MUTED, 'end'))
    under100 = sum(v < 100 for v, _ in vals)
    b.append(text(40, h - 62, f'{under100} of {len(vals)} cost less than $100. {sum(v > 500 for v, _ in vals)} cost more than $500.', 22, INK))
    b.append(text(40, h - 24, f"RSS · {DATA['measured_at'][:10]}, $0.002 per minute, durations as declared.", 17, MUTED))
    return svg(w, h, ''.join(b), 'Cost of the first RSS page per show',
               f'{len(vals)} shows from {money(vals[0][0])} to {money(vals[-1][0])}; median {money(med)}; {under100} under $100.')


def comparison_fig():
    rows = sorted(REVIEW, key=lambda r: -r['apple_episodes'])
    w, left, top, row = 800, 40, 170, 58
    h = top + row * len(rows) + 110
    xmax = 3200
    x = lambda v: left + 8 + v / xmax * (w - left - 56)
    b = [text(40, 52, f'{len(rows)} feeds below the 90% threshold', 32, weight=700),
         f'<circle cx="48" cy="92" r="8" fill="{VIOLET}"/>', text(64, 99, 'items on the first public RSS page', 21, MUTED),
         f'<circle cx="48" cy="126" r="8" fill="{SURFACE}" stroke="{GRAY}" stroke-width="2.5"/>', text(64, 133, "Apple lookup count (trackCount)", 21, MUTED)]
    for t in range(0, xmax + 1, 1000):
        b.append(f'<line x1="{x(t):.1f}" y1="{top - 6}" x2="{x(t):.1f}" y2="{top + row * len(rows)}" stroke="{GRID}"/>')
        b.append(text(x(t), top + row * len(rows) + 28, f'{t:,}', 19, MUTED, 'middle'))
    for i, r in enumerate(rows):
        y = top + i * row
        a, f = r['apple_episodes'], r['feed']['episodes']
        b.append(text(left, y + 18, name(r, 34), 20, weight=600))
        b.append(text(w - 40, y + 18, f'{f:,} of {a:,}', 20, INK, 'end'))
        cy = y + 38
        b.append(f'<line x1="{x(f):.1f}" y1="{cy}" x2="{x(a):.1f}" y2="{cy}" stroke="{GRAY}" stroke-width="2.5"/>')
        b.append(f'<circle cx="{x(a):.1f}" cy="{cy}" r="7" fill="{SURFACE}" stroke="{GRAY}" stroke-width="2.5"/>')
        b.append(f'<circle cx="{x(f):.1f}" cy="{cy}" r="7" fill="{VIOLET}" stroke="{SURFACE}" stroke-width="2"/>')
    b.append(text(40, h - 46, "US chart · 19 Dec 2026 · first page below 90% of Apple’s count.", 17, MUTED))
    b.append(text(40, h - 22, "Counts alone cannot tell us which episodes require payment.", 17, MUTED))
    return svg(w, h, ''.join(b), 'First RSS page compared with Apple lookup for 26 shows',
               '; '.join(f"{name(r, 60)}: {r['feed']['episodes']} of {r['apple_episodes']}" for r in rows))


def method():
    w, h = 800, 900
    errs = [r for r in DATA['rows'] if 'feed' not in r]
    main = [("Apple's chart", ['US top 100 shows', f"{DATA['chart']['updated'][5:22]} UTC"]),
            ('iTunes lookup', ['feed URL of each show', 'trackCount per show']),
            ('Public RSS feed', ['first page of items', 'its itunes:duration']),
            ('Price', ['minutes × $0.002', 'x402 per file · 1¢ / 5 min'])]
    side = [None,
            (f'{len(errs)} not read', [f"{sum('25 MB' in r['error'] for r in errs)} feeds over 25 MB", f"{sum('unknown' in r['error'] for r in errs)} without a URL"]),
            (f'{len(REVIEW)} to review', ["< 90% of Apple's count", 'included in price']),
            (f'{len(READ)} priced', [f"{sum(r['feed']['episodes'] for r in READ):,} episodes", f"{sum(r['feed']['seconds'] for r in READ) / 3600:,.0f} hours"])]
    b = [text(40, 52, 'How each number was made', 32, weight=700)]
    for i, (head, lines) in enumerate(main):
        y = 100 + i * 190
        b.append(f'<rect x="40" y="{y}" width="400" height="130" rx="12" fill="#f4f1fd" stroke="{VIOLET}" stroke-width="2.5"/>')
        b.append(text(64, y + 42, head, 26, weight=700))
        for j, line in enumerate(lines):
            b.append(text(64, y + 78 + j * 30, line, 21, MUTED))
        if i < 3:
            b.append(f'<path d="M240,{y + 136} v40 m-8,-10 l8,10 l8,-10" fill="none" stroke="{INK}" stroke-width="2.5"/>')
        if side[i]:
            shead, slines = side[i]
            b.append(f'<path d="M446,{y + 65} h28" stroke="{GRAY}" stroke-width="2.5" stroke-dasharray="5 5"/>')
            b.append(f'<rect x="480" y="{y + 8}" width="280" height="114" rx="12" fill="{SURFACE}" stroke="{GRAY}" stroke-width="2.5"/>')
            b.append(text(500, y + 44, shead, 24, weight=700))
            for j, line in enumerate(slines):
                b.append(text(500, y + 76 + j * 28, line, 20, MUTED))
    b.append(text(40, h - 24, 'No transcription. Each feed supplied its own durations.', 20, MUTED))
    return svg(w, h, ''.join(b), 'From the chart to a price',
               "We priced first-page durations for 95 of 100 shows. We reviewed the 26 below the threshold separately.")


def cover():
    """A shelf: one bar per first RSS page, its height the hours of audio, sorted. Data art, no axis."""
    w, h, base = 1600, 900, 760
    hours = sorted((r['feed']['hours'] for r in READ), reverse=True)
    left, gap = 760, 2
    bw = (w - left - 60) / len(hours) - gap
    b = [f'<rect width="{w}" height="{h}" fill="#14112b"/>']
    for i, v in enumerate(hours):
        bh = max(3, math.sqrt(v / hours[0]) * 640)
        x0 = left + i * (bw + gap)
        b.append(f'<rect x="{x0:.1f}" y="{base - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" rx="2" fill="#8f7bff" opacity="{0.55 + 0.45 * (1 - i / len(hours)):.2f}"/>')
    b.append(f'<line x1="{left}" y1="{base + 1}" x2="{w - 60}" y2="{base + 1}" stroke="#4b437a" stroke-width="2"/>')
    total_h = sum(r['feed']['seconds'] for r in READ) / 3600
    total_usd = sum(r['feed']['card_usd'] for r in READ)
    b += [text(80, 183, 'TOP 100 PODCASTS · US · 19 DEC 2026', 24, '#b8acff', weight=700),
          f'<text x="80" y="330" font-size="150" fill="#ffffff" font-weight="700" letter-spacing="-4">{total_h:,.0f}</text>',
          text(84, 400, 'hours across 95 public RSS feeds', 34, '#e8e4ff'),
          text(84, 520, f'${total_usd:,.0f}', 88, '#8f7bff', weight=700),
          text(84, 572, 'to transcribe all of it at $0.002 a minute', 30, '#e8e4ff'),
          text(84, 726, 'modelmarket.dev', 26, '#b8acff', weight=600)]
    return svg(w, h, ''.join(b), 'Hours from 95 public podcast feeds',
               f'{len(hours)} bars, one per first RSS page, height by hours (square-root scale).')


if __name__ == '__main__':
    (HERE / 'cover.svg').write_text(cover())
    out = Path(sys.argv[1])
    for fname, fn in (('method.svg', method), ('costs.svg', costs), ('spread.svg', spread), ('trimmed.svg', comparison_fig)):
        (out / fname).write_text(fn())
        print(fname)
