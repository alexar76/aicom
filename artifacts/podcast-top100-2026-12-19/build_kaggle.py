"""Kaggle dataset from the 2026-12-19 measurement: one CSV row per show, the dataset description, and Kaggle metadata.

  python3 build_kaggle.py            writes kaggle/ and hf/ next to this file and checks the totals against the article

Upload (kaggle 2.2.4, KAGGLE_API_TOKEN may be the token file's path):
  kaggle datasets create -p kaggle            first time
  kaggle datasets version -p kaggle -m "..."  later versions
"""
import csv, json, pathlib

HERE = pathlib.Path(__file__).parent
OUT = HERE / 'kaggle'
DATA = json.loads((HERE / 'results-2026-12-19.json').read_text())
SLUG = 'alexar76/top-100-us-podcasts-rss-archives-2026'
ARTICLE = 'https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/'
CALC = 'https://modelmarket.dev/services/podcast-catalogue?ch=kaggle'

COLUMNS = [
    ('rank', "Position in Apple's US Top Shows chart at 19:43 UTC, 19 December 2026"),
    ('apple_id', 'Apple Podcasts collection id'),
    ('show', 'Show name as the chart gives it'),
    ('publisher', 'Publisher (artist name) as the chart gives it'),
    ('genre', "First genre in the chart entry"),
    ('status', 'full: the feed lists at least 90% of the episodes Apple counts; trimmed: fewer; not_read: the feed was not read'),
    ('not_read_reason', 'Why a feed was not read: feed_over_25mb or no_feed_in_lookup'),
    ('apple_episode_count', "Episode count from the iTunes lookup (trackCount); it seems to stop near 2,000 for long-running shows"),
    ('feed_episodes', 'Episodes listed in the public RSS feed'),
    ('episodes_with_duration', 'Feed episodes that declare a duration'),
    ('episodes_without_duration', 'Feed episodes with no declared duration; these are not priced'),
    ('first_episode', 'Date of the oldest episode in the feed (YYYY-MM-DD)'),
    ('last_episode', 'Date of the newest episode in the feed (YYYY-MM-DD)'),
    ('hours', 'Sum of declared durations, in hours'),
    ('average_minutes', 'Average declared episode length, minutes'),
    ('longest_minutes', 'Longest declared episode, minutes'),
    ('cost_usd_card', "Speech is Cheap card price: $0.002 per minute of total audio, rounded up to the cent"),
    ('cost_usd_x402', 'Speech is Cheap x402 price: one cent per started five minutes of each episode'),
]
REASON = {'the feed is larger than 25 MB': 'feed_over_25mb', 'unknown podcast': 'no_feed_in_lookup'}


def status(r):
    f = r.get('feed')
    if not f:
        return 'not_read'
    a = r['apple_episodes']
    return 'trimmed' if a is not None and f['episodes'] < 0.9 * a else 'full'


def row(r):
    f = r.get('feed') or {}
    reason = ''
    if not f:
        reason = next((v for k, v in REASON.items() if k in r.get('error', '')), 'error')
    return {'rank': r['rank'], 'apple_id': r['id'], 'show': r['chart_name'], 'publisher': r['artist'], 'genre': r['genre'],
            'status': status(r), 'not_read_reason': reason, 'apple_episode_count': r['apple_episodes'],
            'feed_episodes': f.get('episodes', ''), 'episodes_with_duration': f.get('with_length', ''),
            'episodes_without_duration': f.get('missing', ''), 'first_episode': f.get('first', ''),
            'last_episode': f.get('last', ''), 'hours': f.get('hours', ''), 'average_minutes': f.get('average_minutes', ''),
            'longest_minutes': f.get('longest_minutes', ''), 'cost_usd_card': f.get('card_usd', ''),
            'cost_usd_x402': f.get('x402_usd', '')}


rows = [row(r) for r in DATA['rows']]
full = [r for r in rows if r['status'] == 'full']
totals = {
    'full': len(full), 'trimmed': sum(r['status'] == 'trimmed' for r in rows),
    'not_read': sum(r['status'] == 'not_read' for r in rows),
    'episodes': sum(r['feed_episodes'] for r in full), 'hours': round(sum(r['hours'] for r in full)),
    'card': round(sum(r['cost_usd_card'] for r in full), 2), 'x402': round(sum(r['cost_usd_x402'] for r in full), 2),
    'missing': sum(r['episodes_without_duration'] or 0 for r in rows if r['status'] != 'not_read'),
}
# The article's numbers; a change in the rule above must not go out silently.
assert totals == {'full': 69, 'trimmed': 26, 'not_read': 5, 'episodes': 74123, 'hours': 82563,
                  'card': 9907.88, 'x402': 10286.01, 'missing': 42}, totals

OUT.mkdir(exist_ok=True)
CSV = 'top100-us-podcasts-2026-12-19.csv'
with open(OUT / CSV, 'w', newline='') as fh:
    w = csv.DictWriter(fh, [c for c, _ in COLUMNS])
    w.writeheader()
    w.writerows(rows)
(OUT / 'measure.py').write_text((HERE / 'measure.py').read_text())

desc = f"""Apple's US top 100 podcasts on 19 December 2026, with what each show's public RSS feed holds: how many episodes, how many hours of declared audio, how far back it goes, and what transcribing all of it would cost at one provider's list price.

Written up in the article [What Would It Cost to Transcribe the Top 100 Podcasts?]({ARTICLE}). Any single show can be checked again with the [podcast catalogue calculator]({CALC}).

## What is in it

One row per chart position, 100 rows. Nothing was transcribed: every number comes from the episode durations each publisher declares in its own feed (`itunes:duration`).

- **{totals['full']} full feeds** list at least 90% of the episodes Apple counts. Together: {totals['episodes']:,} episodes, {totals['hours']:,} hours, ${totals['card']:,.2f} by card, ${totals['x402']:,.2f} over x402.
- **{totals['trimmed']} trimmed feeds** list fewer than 90% of Apple's count (The Daily: 74 of 2,816). Their hours and costs cover only what the feed lists; the article leaves them out of totals.
- **{totals['not_read']} shows not read**: three feeds are larger than the 25 MB the calculator accepts, two had no feed in the iTunes lookup.
- {totals['missing']} episodes declare no duration (41 of The Glenn Beck Program, 1 of The Joe Budden Podcast) and are not priced.

## How it was made

1. Apple's chart JSON (`rss.marketingtools.apple.com/api/v2/us/podcasts/top/100/podcasts.json`), updated 19:43 UTC.
2. One iTunes lookup request for the 100 ids: each show's feed address and Apple's episode count.
3. Each feed read once by the podcast catalogue service on modelmarket.dev, one show at a time, at 19:46 UTC. `measure.py` is the script that ran.

## Columns

| Column | Meaning |
|---|---|
""" + '\n'.join(f'| `{c}` | {m} |' for c, m in COLUMNS) + f"""

## Limits

- A declared duration is a claim; nothing here checks it against the audio.
- Apple's chart moves every day; this is one snapshot.
- Prices are Speech is Cheap's list prices on 19 December 2026 and no one else's. ModelMarket lists this provider in its catalogue.
- Apple's lookup count appears capped near 2,000, so a few full feeds list more episodes than Apple counts (Joe Rogan: 2,802 against 2,000).

Data: CC BY 4.0. Show names, publishers and genres are as Apple's chart lists them.
"""
meta = {
    'title': 'Top 100 US Podcasts: RSS Archives and Costs',
    'subtitle': "Episodes, hours and transcription cost in each show's public feed, 19 Dec 2026",
    'id': SLUG,
    'licenses': [{'name': 'CC-BY-4.0'}],
    'keywords': ['audio', 'internet', 'text data', 'business'],
    'description': desc,
    'resources': [{'path': CSV, 'description': '100 shows, one row each; see the columns table',
                   'schema': {'fields': [{'name': c, 'description': m} for c, m in COLUMNS]}},
                  {'path': 'measure.py', 'description': 'The script that made the measurement'}],
}
(OUT / 'dataset-metadata.json').write_text(json.dumps(meta, indent=1, ensure_ascii=False) + '\n')
(OUT / 'README.md').write_text(desc)
print(json.dumps(totals))

# Hugging Face copy: the same files, the card with a YAML header (license, size, which file is the data).
HF = HERE / 'hf'
HF.mkdir(exist_ok=True)
(HF / CSV).write_text((OUT / CSV).read_text())
(HF / 'measure.py').write_text((HERE / 'measure.py').read_text())
header = f"""---
license: cc-by-4.0
pretty_name: "Top 100 US Podcasts: RSS Archives and Costs"
size_categories:
- n<1K
language:
- en
tags:
- podcasts
- rss
- audio
- transcription
configs:
- config_name: default
  data_files: {CSV}
---

# Top 100 US Podcasts: RSS Archives and Costs

"""
(HF / 'README.md').write_text(header + desc.replace('?ch=kaggle', '?ch=hf'))
