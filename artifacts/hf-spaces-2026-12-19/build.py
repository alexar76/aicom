"""Hugging Face static Spaces, one per ModelMarket tool that runs entirely in the browser (owner, 2026-12-19: list every
service on its own where it can be added, «Для людей: - делай»).

python3 build.py <built portal folder> <out>   (the portal folder from services/guides/build.py)

Each Space is the English tool page from the portal build with its own copy of the scripts and styles: same code, same
behaviour, no server. Links back to modelmarket.dev carry from=hf; the canonical address stays modelmarket.dev, so the
copy does not compete with the original in search. Tools that need our servers or live prices (podcast catalogue, eSIM
prices, transcription quotes, OCR and PDF engines) are left out: on a Space they would not work.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = 'https://modelmarket.dev'
ASSETS = ('explore.js', 'explore.css', 'guides.css', 'portal.css', 'portal.js')
# route: (Space name, title, emoji, short description ≤ 60 characters, tags)
SPACES = {
    'audio/srt-to-text': ('srt-to-text', 'SRT to Text', '📝', 'Turn SRT or VTT subtitles into plain text, in your browser',
                          ['subtitles', 'srt', 'vtt', 'transcript']),
    'documents/remove-line-breaks': ('remove-line-breaks', 'Remove Line Breaks', '📄',
                                     'Join PDF text broken into short lines back into paragraphs',
                                     ['pdf', 'text', 'line-breaks']),
    'research/clean-tracking-links': ('clean-tracking-links', 'Clean Tracking Links', '🔗',
                                      'Remove utm and other tracking parameters from a URL',
                                      ['url', 'utm', 'privacy']),
    'research/compare-text': ('compare-text', 'Compare Two Texts', '🔍', 'See what changed between two versions of a text',
                              ['diff', 'text', 'compare']),
    'documents/image-to-pdf': ('image-to-pdf', 'Image to PDF', '🖼️', 'Turn a photo into a one-page PDF without uploading it',
                               ['pdf', 'image', 'scan']),
}


def page(html, route):
    html = re.sub(r'<script type="application/ld\+json">.*?</script>', '', html, flags=re.S)
    html = re.sub(r'<link rel="alternate"[^>]*>', '', html)
    for a in ASSETS:
        html = html.replace(f'"/services/{a}"', f'"{a}"')
    html = re.sub(r'"/services/art/([a-z-]+\.svg)"', r'"art/\1"', html)

    def outside(m):
        path = m[2]
        tag = ('&' if '?' in path else '?') + 'from=hf' if path.startswith('/services') else ''
        return f'{m[1]}="{ROOT}{path}{tag}"'
    html = re.sub(r'(href|src)="(/[^"]*)"', outside, html)
    # Language links lead to the other editions on modelmarket.dev; this copy is English only.
    html = re.sub(r'<nav class="langs">.*?</nav>', '', html, flags=re.S)
    note = (f'<p class="fine">A copy of the free tool at <a href="{ROOT}/services/{route}?from=hf">modelmarket.dev/services/'
            f'{route}</a>. It runs in your browser: nothing you paste or choose leaves this page.</p>')
    return html.replace('<main class="wrap">', '<main class="wrap">' + note, 1)


def readme(route, name, title, emoji, short, tags):
    return f"""---
title: {title}
emoji: {emoji}
colorFrom: purple
colorTo: gray
sdk: static
pinned: false
license: mit
short_description: {short}
tags:
{''.join(f'  - {t}' + chr(10) for t in tags)}---

# {title}

{short}. Everything happens in your browser; no file or text is uploaded.

This Space is a copy of ModelMarket's free tool: {ROOT}/services/{route}?from=hf. The code is the same
(`explore.js`, MIT licence). Other free tools for travel, recordings, documents and research:
{ROOT}/services?from=hf
"""


def build(portal, out):
    for route, (name, title, emoji, short, tags) in SPACES.items():
        assert len(short) <= 60, short
        d = out / name
        if d.exists():
            shutil.rmtree(d)
        (d / 'art').mkdir(parents=True)
        html = (portal / (route + '.html')).read_text()
        (d / 'index.html').write_text(page(html, route))
        for a in ASSETS:
            shutil.copy(portal / a, d / a)
        group = route.split('/')[0]
        shutil.copy(portal / 'art' / (group + '.svg'), d / 'art')
        (d / 'README.md').write_text(readme(route, name, title, emoji, short, tags))
        leftover = re.findall(r'(?:href|src)="/[^"]*"', (d / 'index.html').read_text())
        assert not leftover, (name, leftover)
        print(name, sorted(p.name for p in d.iterdir()))


if __name__ == '__main__':
    build(Path(sys.argv[1]), Path(sys.argv[2]))
