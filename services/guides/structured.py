"""Structured data for every tool page: each free tool is its own schema.org WebApplication, with a breadcrumb.

Owner, 2026-12-19 («Для людей: - делай»): let search engines and assistants list each service on its own. The block is
read from the finished page (title, description, canonical address, language, section), so it cannot drift from what
the page says. No ratings or reviews: we have none, and Google shows no rating stars without them.
Run after the whole build: python3 structured.py <out>, or add(out) from build.py. Pages kept as their own files
(podcast catalogue, transcription, Japan eSIM): python3 structured.py --static <section> <file>, then commit the file.
"""
import json
import re
import sys
from html import unescape
from pathlib import Path

from catalogue import text

ROOT = 'https://modelmarket.dev'
SECTION = ('travel', 'audio', 'documents', 'research')
CATEGORY = {'travel': 'TravelApplication', 'audio': 'MultimediaApplication', 'documents': 'UtilitiesApplication',
            'research': 'ReferenceApplication'}
NOT_TOOLS = {'home', 'widgets', *SECTION}


def blocks(name, description, url, lang, group):
    """The two JSON-LD objects for one tool page."""
    services = ROOT + '/services' + ('' if lang == 'en' else '/' + lang)
    app = {'@context': 'https://schema.org', '@type': 'WebApplication', 'name': name, 'description': description,
           'url': url, 'inLanguage': lang, 'applicationCategory': CATEGORY[group], 'operatingSystem': 'Any',
           'browserRequirements': 'Requires JavaScript', 'isAccessibleForFree': True,
           'offers': {'@type': 'Offer', 'price': '0', 'priceCurrency': 'USD'},
           'provider': {'@type': 'Organization', 'name': 'ModelMarket', 'url': ROOT}}
    trail = [(text(lang, 'home'), services), (text(lang, group), services + '/' + group), (name, url)]
    crumbs = {'@context': 'https://schema.org', '@type': 'BreadcrumbList', 'itemListElement': [
        {'@type': 'ListItem', 'position': i, 'name': n, 'item': u} for i, (n, u) in enumerate(trail, 1)]}
    return [app, crumbs]


def script(objects):
    data = json.dumps(objects, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    return f'<script type="application/ld+json">{data}</script>'


def meta(html, pattern):
    m = re.search(pattern, html)
    return unescape(m[1]) if m else None


def read(html, group):
    """The blocks for a tool page in the given section, from its own title, description, address and language."""
    name = meta(html, r'<meta property="og:title" content="([^"]*)"') or meta(html, r'<title>([^<]*?)(?: [·|] ModelMarket)?</title>')
    description = meta(html, r'<meta name="description" content="([^"]*)"')
    url = meta(html, r'<link rel="canonical" href="([^"]+)"')
    lang = meta(html, r'<html lang="([a-z]+)"')
    if not (name and description and url and lang):
        raise ValueError(f'tool page {url or name} lacks a title, description, canonical address or language')
    return blocks(name, description, url, lang, group)


def page_blocks(html):
    """None for pages that are not a tool (home, sections, widgets, embeds) or already carry structured data."""
    if 'application/ld+json' in html or 'name="robots" content="noindex"' in html:
        return None
    tool, group = meta(html, r'data-tool="([^"]+)"'), meta(html, r'data-page="([^"]+)"')
    if not tool or tool in NOT_TOOLS or group not in SECTION:
        return None
    return read(html, group)


def static(path, group):
    """Write (or rewrite) the block of a page kept as its own file, outside the portal build."""
    p = Path(path)
    html = re.sub(r'<script type="application/ld\+json">.*?</script>', '', p.read_text(), flags=re.S)
    p.write_text(html.replace('</head>', script(read(html, group)) + '</head>', 1))


def mark(html):
    """The page with its block, if it is a tool page without one. prices.py uses it for the country pages it rewrites."""
    objects = page_blocks(html)
    return html.replace('</head>', script(objects) + '</head>', 1) if objects else html


def add(out):
    done = []
    for p in sorted(Path(out).rglob('*.html')):
        html = p.read_text()
        marked = mark(html)
        if marked != html:
            p.write_text(marked)
            done.append(p)
    return done


if __name__ == '__main__':
    if sys.argv[1] == '--static':  # --static <section> <file>...: pages served from their own folders
        for f in sys.argv[3:]:
            static(f, sys.argv[2])
    else:
        print(len(add(sys.argv[1])), 'tool pages')
