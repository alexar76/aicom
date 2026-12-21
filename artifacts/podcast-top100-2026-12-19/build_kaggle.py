"""Kaggle dataset from the 2026-12-19 measurement: 100 shows and the 26-show access review.

  python3 build_kaggle.py            writes kaggle/ and hf/ next to this file and checks the totals against the article

Upload (kaggle 2.2.4, KAGGLE_API_TOKEN may be the token file's path):
  kaggle datasets create -p kaggle            first time
  kaggle datasets version --keep-tabular -p kaggle -m "..."  later versions
"""
import csv, json, pathlib
from collections import Counter

HERE = pathlib.Path(__file__).parent
OUT = HERE / 'kaggle'
DATA = json.loads((HERE / 'results-2026-12-19.json').read_text())
SLUG = 'alexar76/top-100-us-podcasts-rss-archives-2026'
ARTICLE = 'https://modelmarket.dev/blog/what-would-it-cost-to-transcribe-the-top-100-podcasts/'
POST = HERE.parents[1] / 'modelmarket-blog' / 'posts' / ARTICLE.rstrip('/').split('/')[-1]
REVIEW = json.loads((POST / 'access-review.json').read_text())
assert DATA == json.loads((POST / 'data.json').read_text())
assert REVIEW['measured_at'] == DATA['measured_at']
CSV = 'top100-us-podcasts-2026-12-19.csv'
FOLLOW_UP = 'access-review-2026-12-21.csv'

COLUMNS = [
    ('rank', "Position in Apple's US Top Shows chart at 19:43 UTC, 19 December 2026"),
    ('apple_id', 'Apple Podcasts collection id'),
    ('show', 'Show name as the chart gives it'),
    ('publisher', 'Publisher (artist name) as the chart gives it'),
    ('genre', "First genre in the chart entry"),
    ('status', 'First-page RSS count relative to Apple trackCount (at_least_90_pct, below_90_pct or not_read)'),
    ('not_read_reason', 'Read failure (feed_over_25mb or no_feed_in_lookup)'),
    ('apple_episode_count', "iTunes lookup trackCount for this show"),
    ('feed_episodes', 'Items on the first public RSS page'),
    ('episodes_with_duration', 'Feed episodes that declare a duration'),
    ('episodes_without_duration', 'Items without usable durations, excluded from prices'),
    ('first_episode', 'Date of the oldest episode in the feed (YYYY-MM-DD)'),
    ('last_episode', 'Date of the newest episode in the feed (YYYY-MM-DD)'),
    ('hours', 'Declared hours on the first page rounded to one decimal'),
    ('average_minutes', 'Average declared episode length, minutes'),
    ('longest_minutes', 'Longest declared episode, minutes'),
    ('cost_usd_card', "Speech is Cheap card price of $0.002 per minute of total audio, rounded up to the cent"),
    ('cost_usd_x402', 'Speech is Cheap x402 price of one cent per started five minutes of each episode'),
    ('seconds', 'Declared seconds before rounding, used for the combined duration'),
]
REVIEW_COLUMNS = [
    ('rank', 'Original US chart position'),
    ('apple_id', 'Join key for the 19 December snapshot'),
    ('show', 'Show name'),
    ('group', 'Main finding from the review, with possible overlap between mechanisms'),
    ('evidence', 'Observed evidence and limits of the finding'),
    ('apple_us', 'US show page'),
    ('other_sources', 'Additional source URLs separated by spaces'),
    ('rss_url', 'Public RSS URL checked on 21 December'),
    ('first_page_dated_items', 'Items with dates on the first page on 21 December'),
    ('first', 'Earliest date on that page'),
    ('last', 'Latest date on that page'),
    ('linked_pages_including_first', 'Pages followed for feeds with explicit next links, otherwise blank'),
    ('distinct_guids', 'Distinct item IDs across those pages, otherwise blank'),
    ('apple_sample_size', 'Distinct episode IDs sampled on the first US All Episodes page'),
    ('apple_sample_without_free_version', 'Sampled IDs with hasFreeVersion false, including early releases'),
]
REASON = {'the feed is larger than 25 MB': 'feed_over_25mb', 'unknown podcast': 'no_feed_in_lookup'}


def status(r):
    f = r.get('feed')
    if not f:
        return 'not_read'
    a = r['apple_episodes']
    assert isinstance(a, int) and a > 0
    return 'below_90_pct' if 10 * f['episodes'] < 9 * a else 'at_least_90_pct'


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
            'cost_usd_x402': f.get('x402_usd', ''), 'seconds': f.get('seconds', '')}


def review_row(item):
    check = item['follow_up']
    pages = check['pagination']
    result = {k: item[k] for k in ('rank', 'apple_id', 'show', 'group', 'evidence', 'apple_us')}
    result.update({k: check[k] for k in ('rss_url', 'first_page_dated_items', 'first', 'last',
                                         'apple_sample_size', 'apple_sample_without_free_version')})
    result.update(other_sources=' '.join(item['other_sources']),
                  linked_pages_including_first=len(pages) if pages else '',
                  distinct_guids=sum(p['additional_guids'] for p in pages) if pages else '')
    return result


rows = [row(r) for r in DATA['rows']]
checks = [review_row(r) for r in REVIEW['rows']]
read = [r for r in rows if r['status'] != 'not_read']
assert Counter(r['status'] for r in rows) == {'at_least_90_pct': 69, 'below_90_pct': 26, 'not_read': 5}
assert len({r['apple_id'] for r in rows}) == 100
assert len(checks) == 26 and {r['apple_id'] for r in checks} == {
    r['apple_id'] for r in rows if r['status'] == 'below_90_pct'}
assert sum(r['group'].startswith('Archive or full') for r in checks) == 6
assert [r['distinct_guids'] for r in checks if r['distinct_guids']] == [1274, 1171]
assert sum(r['feed_episodes'] for r in read) == 85021
assert sum(r['episodes_with_duration'] for r in read) == 84979
assert round(sum(r['seconds'] for r in read) / 3600) == 90123
assert sum(round(r['cost_usd_card'] * 100) for r in read) == 1081521
assert sum(round(r['cost_usd_x402'] * 100) for r in read) == 1124728


def dictionary(columns):
    return '| Column | Meaning |\n|---|---|\n' + '\n'.join(f'| `{c}` | {m} |' for c, m in columns)


desc = f"""This dataset records two measurements of the same 100 US chart podcasts and an access review of 26 shows. On 19 December 2026 we could read 95 shows. Their 85,021 items included 84,979 usable durations totalling **90,123 hours**. At the pilot rates the estimates were **$10,815.21 by card** and **$11,247.28 over x402**.

## Version 3 · repeat measurement on 21 December 2026

We re-ran the deployed calculator for the original 100 show IDs at 10:37–10:38 UTC. It read 104 linked RSS pages for 95 shows and skipped 86 repeated entries. The same five shows returned errors. The new totals are **86,826 items, 91,256.2 hours, $10,951.19 by card and $11,393.34 over x402**. Compared with 19 December, the differences are +1,805 items, +1,133.4 hours and +$135.98 by card.

The same-response checks of four affected feeds confirm an additional 1,857 items from linked pages and 86 repeats removed. Together the net increase in those four is 1,771 items and $131.60 by card. Ordinary catalogue changes between dates also affect the historical comparison.

- `comparison-2026-12-21.csv` has 100 rows, joined by `apple_id`. `old_` and `new_` columns come from the original and repeat runs. `delta_` is new minus old, blank if a quote is unavailable. The original Apple count and original rank are retained. The `pages` and `duplicates` fields describe the new calculation. The timestamp columns bound the new API request. Prices are summed per show, durations are exact in seconds, and the cache may be up to six hours old.
- `rerun-2026-12-21.json` records the new responses and errors, with times. `paired-2026-12-21.json` records the direct comparison using identical RSS responses for the old and new rules on the four affected feeds.
- `rerun.py` reproduces the repeat requests given the original JSON and an output directory, using the deployed calculator on the ModelMarket host.

[Full repeat analysis and figures]({ARTICLE}#repeat-measurement-with-the-updated-calculator).

## Correction · 21 December 2026

The original labels inferred archive completeness from episode counts. Version 2 preserves the measurements and changes the values of `status` from `full` to `at_least_90_pct` and from `trimmed` to `below_90_pct`. The new `seconds` column preserves precision when adding durations. Existing readers filtering on the old labels should update their filters.

- 69 first pages reached at least 90% of Apple’s lookup count. Their card subtotal was $9,907.88.
- 26 fell below 90%. Their first pages add $907.33. Both groups contribute to the total.
- 5 rows retain `not_read`. Three feeds exceeded 25 MB and two lookups yielded no usable feed URL. Their prices are blank.
- 42 items lacked usable durations. The estimates exclude them.

[Read the article and all 26 reviews]({ARTICLE}#all-26-shows-checked-individually) or [check a current feed](https://modelmarket.dev/services/podcast-catalogue?ch=kaggle).

## What the two snapshots measure

**19 December** — `{CSV}` contains one row per chart position. Apple’s US chart updated at 19:43 UTC. The run ended at 19:46 UTC. Our service can cache a response for six hours. We compared RSS item counts with iTunes lookup `trackCount`. A count ratio cannot establish availability, archive completeness or a paywall. There is no assumed ceiling on Apple’s count.

We summed declared `itunes:duration` values and rounded the card quote per show. Use `sum(seconds) / 3600` for combined hours. The x402 quote uses per-item rounding. No audio was transcribed or checked against the declared durations. Estimates use Speech is Cheap’s 19 December pilot rates. ModelMarket built the calculator for that pilot.

**21 December** — `{FOLLOW_UP}` covers exactly the 26 flagged shows. Join on `apple_id`. Six shows explicitly offered past episodes or a full catalogue with a subscription. Some also offer free access elsewhere. Extra pages, release schedules and bonus episodes can also affect the counts. The review records uncertainty wherever the evidence does not explain the gap.

Following explicit next links yielded 1,171 distinct GUIDs for The Moth and 1,274 for Pod Save America. A GUID identifies a feed item. Multiple editions can share the same audio. These later pages are excluded from the 19 December prices. The Apple sample covers up to 25 IDs per show. Early releases can become free later. The original totals do not support retrospective item-by-item matching.

## Files and sources

- `data.json` is the [original snapshot]({ARTICLE}data.json). The chart URL, timestamps, per-show totals and errors are preserved.
- `access-review.json` contains [the follow-up evidence]({ARTICLE}access-review.json), including next-page URLs, per-page counts and source links.
- `measure.py` documents the original run. It requires the ModelMarket catalogue service on localhost and an Apple chart file. The article includes a standalone Python example for a current feed.

## Chart columns

{dictionary(COLUMNS)}

## Follow-up columns

{dictionary(REVIEW_COLUMNS)}

The dataset is licensed under CC BY 4.0. Names, publishers and genres come from Apple’s US chart. AI tools assisted with the scripts, analysis and writing.
"""


def resource(filename, description, columns):
    return {'path': filename, 'description': description,
            'schema': {'fields': [{'name': c, 'description': m} for c, m in columns]}}


meta = {
    'title': 'Top 100 US Podcasts: RSS Archives and Costs',
    'subtitle': '100 podcasts, linked RSS pages, duplicates and repeat quotes, 19–21 Dec 2026',
    'id': SLUG,
    'licenses': [{'name': 'CC-BY-4.0'}],
    'keywords': ['audio', 'internet', 'business'],
    'description': desc,
    'resources': [resource(CSV, '100 chart entries measured on 19 December', COLUMNS),
                  resource(FOLLOW_UP, '26 access checks on 21 December', REVIEW_COLUMNS),
                  {'path': 'data.json', 'description': 'Original chart results and feed totals'},
                  {'path': 'access-review.json', 'description': 'Evidence and page counts for the follow-up'},
                  {'path': 'measure.py', 'description': 'Measurement script requiring a local service'},
                  {'path': 'comparison-2026-12-21.csv', 'description': '100 paired rows for 19 and 21 December'},
                  {'path': 'rerun-2026-12-21.json', 'description': 'Deployed calculator results from 21 December'},
                  {'path': 'paired-2026-12-21.json', 'description': 'Four same-response comparisons'},
                  {'path': 'rerun.py', 'description': 'Repeat measurement runner'}],
}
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
- config_name: access_review
  data_files: {FOLLOW_UP}
- config_name: repeat_comparison
  data_files: comparison-2026-12-21.csv
---

# Top 100 US Podcasts: RSS Archives and Costs

"""
for folder in (OUT, HERE / 'hf'):
    folder.mkdir(exist_ok=True)
    for name, columns, records in ((CSV, COLUMNS, rows), (FOLLOW_UP, REVIEW_COLUMNS, checks)):
        with (folder / name).open('w', newline='', encoding='utf-8') as fh:
            writer = csv.DictWriter(fh, [c for c, _ in columns], lineterminator='\n')
            writer.writeheader()
            writer.writerows(records)
    for name in ('measure.py', 'data.json', 'access-review.json', 'comparison-2026-12-21.csv',
                 'rerun-2026-12-21.json', 'paired-2026-12-21.json', 'rerun.py'):
        (folder / name).write_bytes((POST / name).read_bytes())
    card = desc if folder == OUT else header + desc.replace('?ch=kaggle', '?ch=hf')
    (folder / 'README.md').write_text(card, encoding='utf-8')
(OUT / 'dataset-metadata.json').write_text(json.dumps(meta, indent=1, ensure_ascii=False) + '\n')
print('Built both datasets with 100 chart rows and 26 access reviews.')
