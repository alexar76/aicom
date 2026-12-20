"""What it would cost to transcribe every episode of Apple's US top 100 podcasts (article data, 2026-12-19).

Runs on the modelmarket.dev host and asks our own podcast catalogue service (127.0.0.1:9471, the same code the public
page uses) for each show, one at a time; the service reads the show's public RSS feed. One extra request to Apple's
lookup gives the episode count Apple's directory holds, to spot feeds that list only recent episodes.
  python3 measure.py top100.json > results.json      (top100.json: Apple's chart JSON, fetched beforehand)
"""
import json, sys, time, urllib.request, urllib.error

chart = json.load(open(sys.argv[1]))['feed']
ids = [r['id'] for r in chart['results']]
UA = 'ModelMarket-podcast-catalogue/1.0 (+https://modelmarket.dev/services/podcast-catalogue)'


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={'User-Agent': UA, 'Accept': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())


apple = {str(x['collectionId']): x.get('trackCount') for x in
         get('https://itunes.apple.com/lookup?entity=podcast&id=' + ','.join(ids))['results'] if x.get('collectionId')}
rows = []
for rank, r in enumerate(chart['results'], 1):
    row = {'rank': rank, 'id': r['id'], 'chart_name': r['name'], 'artist': r.get('artistName'),
           'genre': (r.get('genres') or [{}])[0].get('name'), 'apple_episodes': apple.get(r['id'])}
    for attempt in range(3):
        try:
            row['feed'] = get(f'http://127.0.0.1:9471/services/podcast-catalogue/feed?id={r["id"]}')
            break
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors='replace')[:200]
            row['error'] = f'{e.code} {body}'
            if 'busy' not in body:
                break
            time.sleep(5)
        except Exception as e:  # timeout, connection
            row['error'] = type(e).__name__
            break
    rows.append(row)
    print(rank, r['name'][:40], row.get('feed', {}).get('card_usd'), row.get('error', ''), file=sys.stderr)
    time.sleep(1)
json.dump({'chart': {'title': chart['title'], 'country': 'us', 'updated': chart['updated'], 'url': chart['links'][0]['self'] if chart.get('links') else None},
           'measured_at': time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()), 'rows': rows}, sys.stdout, indent=1)
