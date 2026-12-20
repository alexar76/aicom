"""Structured data: every indexable tool page has one WebApplication and one breadcrumb, read from the page itself.
python3 test_structured.py <built portal folder>"""
import json, re, sys
from pathlib import Path
import structured

HERE = Path(__file__).resolve().parent
STATIC = {'audio': [HERE.parents[1]/'transcription-landing/index.html', HERE.parent/'podcast-catalogue/index.html'],
          'travel': [HERE.parent/'japan-esim/index.html']}


def found(html):
    return [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, re.S)]


def check(html, group):
    [[app, crumbs]] = found(html)
    url = re.search(r'<link rel="canonical" href="([^"]+)"', html)[1]
    assert app['@type'] == 'WebApplication' and app['url'] == url and app['offers']['price'] == '0', url
    assert app['applicationCategory'] == structured.CATEGORY[group] and 'aggregateRating' not in app, url
    assert app['inLanguage'] == re.search(r'<html lang="([a-z]+)"', html)[1], url
    trail = crumbs['itemListElement']
    assert [i['position'] for i in trail] == [1, 2, 3] and trail[-1]['item'] == url and trail[1]['item'].endswith('/' + group), url
    return url


def main(out):
    urls = []
    for p in sorted(Path(out).rglob('*.html')):
        html = p.read_text()
        group = re.search(r'data-page="([^"]+)"', html)
        tool = re.search(r'data-tool="([^"]+)"', html)
        if 'noindex' in html or not tool or tool[1] in structured.NOT_TOOLS or not group or group[1] not in structured.SECTION:
            assert not found(html), p
            continue
        urls.append(check(html, group[1]))
    assert len(urls) == len(set(urls)) and len(urls) >= 130, len(urls)
    for group, files in STATIC.items():
        for f in files:
            html = f.read_text()
            check(html, group)
            stripped = re.sub(r'<script type="application/ld\+json">.*?</script>', '', html, flags=re.S)
            assert found(html)[0] == structured.read(stripped, group), f'{f}: rerun structured.py --static {group} {f}'
    print('structured data ok:', len(urls), 'portal tool pages +', sum(map(len, STATIC.values())), 'standalone')


main(sys.argv[1])
