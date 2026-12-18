"""Read the public retail catalogues. No account, payment, referral or purchase calls."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import sys
import time

# Country code, name, illustrative trip, days, daily MB, one-off MB, and a travel tip.
TRIPS = {
    'france': ('fr','France','From Paris to Lyon by train', 6, 125, 150,
        'Save your rail tickets and the maps for both city centres before leaving. Include photo uploads from the train if you plan to use mobile data between stops.'),
    'germany': ('de','Germany','A trade fair in Berlin', 5, 280, 450,
        'Add the full size of a slide deck if you need to download it again at the venue. Check whether the package allows tethering before relying on your laptop.'),
    'indonesia': ('id','Indonesia','A week in Bali and a weekend in Java', 9, 170, 250,
        'Download both sets of maps before leaving. Check coverage at each overnight stop, especially if you need the connection to find a driver.'),
    'italy': ('it','Italy','Rome, Florence and Venice', 10, 210, 600,
        'Museum audio guides can be one-off downloads. Check their sizes on your phone and count only the ones you will download over mobile data.'),
    'netherlands': ('nl','Netherlands','Amsterdam and Rotterdam by rail', 5, 135, 250,
        'Save your journey planner and rail tickets for offline access where possible. Count live route updates and a separate map download for Rotterdam if you are changing trains.'),
    'portugal': ('pt','Portugal','A working week in Lisbon and Porto', 8, 320, 900,
        'If your accommodation has unreliable Wi-Fi, include one backup call in the allowance. Use the data counter from a similar call to estimate it.'),
    'south-korea': ('kr','South Korea','Seoul and Busan with a translation app', 7, 115, 160,
        'Download your translation language pack on Wi-Fi. Keep a little spare data for live map searches and addresses that need online translation.'),
    'spain': ('es','Spain','Barcelona to Madrid with friends', 7, 200, 400,
        'If everyone shares one connection, add up the group’s daily use. Confirm hotspot permission and remember that people who split up will need their own connection.'),
    'thailand': ('th','Thailand','Bangkok and an island stay', 7, 190, 500,
        'Save ferry confirmations and the location of your accommodation before boarding. Count the transfer days too, even if you expect Wi-Fi at both ends.'),
    'turkey': ('tr','Turkey','An Istanbul stopover', 3, 210, 200,
        'Save installation instructions and your hotel address before flying. Check the activation rule before installing early, particularly if you are stopping elsewhere first.'),
    'uae': ('ae','United Arab Emirates','Dubai to Abu Dhabi over a long weekend', 4, 180, 240,
        'Save the addresses of both hotels and your onward tickets. If you have a second stop on the same journey, check whether you need coverage outside the UAE.'),
    'uk': ('gb','United Kingdom','London with a weekend in Edinburgh', 8, 100, 120,
        'Count the last day when you will need your return ticket. Even a small data budget can outlast a seven-day plan. Check UK coverage separately on a European itinerary.'),
    'usa': ('us','United States','A California road trip', 12, 340, 820,
        'Download the driving route over Wi-Fi. Check coverage along rural stretches, and include music streaming or a passenger’s hotspot use in the daily figure.'),
}
ATLI = 'https://api.heyatli.com/explore/plans'
TUTU = 'https://tutuesim.com/en/esim/'
SIZES = (1, 3, 5, 10, 20)


def cents(value):
    price = Decimal(str(value))
    if not price.is_finite() or not 0 < price < 1000 or price * 100 != int(price * 100):
        raise ValueError('invalid price')
    return int(price * 100)


def pair(slug, html, catalogue, stamp):
    cc = TRIPS[slug][0]
    products = [json.loads(raw) for raw in re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)]
    product, = [v for v in products if isinstance(v, dict) and v.get('@type') == 'Product']
    country, = [c for c in catalogue if c['id'] == cc and c['countries'] == [cc] and c.get('category') == 'local']
    rows = {}
    for gb in SIZES:
        days = 7 if gb == 1 else 30
        left = [o for o in product['offers'] if o['name'] == f'{gb} GB · {days} days'
                and o['priceCurrency'] == 'USD' and o['availability'] == 'https://schema.org/InStock'
                and o['sku'].startswith(cc.upper()+'-') and o['url'].startswith(TUTU+slug+'/?plan=')]
        right = [o for o in country['packages'] if o.get('data_amount_gb') == gb and o.get('validity_days') == days
                 and not o.get('is_unlimited')]
        if len(left) > 1 or len(right) > 1:
            raise ValueError('ambiguous offer')
        if not (left or right):
            continue
        row = dict(gb=gb, days=days)
        if left:
            code = left[0]['url'].split('?plan=')[1]
            if not re.fullmatch('[a-zA-Z0-9_-]{1,80}',code):
                raise ValueError('unexpected Tutu plan')
            row['tutu'] = [cents(left[0]['price']), code]
        if right:
            code = right[0]['id']
            if not re.fullmatch('[a-f0-9-]{36}',code):
                raise ValueError('unexpected Atli plan')
            row['atli'] = [cents(right[0]['price_usd']),code]
        rows[gb] = row
    if not all(k in rows.get(1,{}) for k in ('tutu','atli')) or len(rows) < 3:
        raise ValueError('incomplete country data')
    networks = country.get('carrier_networks') or []
    return dict(checked=stamp, plans=list(rows.values()), networks=[n for n in networks if isinstance(n,str) and len(n)<60][:5])


def download(url):
    return subprocess.check_output(['curl','-fsS','--max-time','14','--max-filesize','4194304',url]).decode()


def refresh(out):
    from explore import country_page
    data = json.loads(download(ATLI))
    failures = []
    for slug in TRIPS:
        try:
            time.sleep(1)
            raw = download(TUTU+slug+'/')
            stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
            info = pair(slug,raw,data,stamp)
            from portal import country_versions
            for filename, body in country_versions(slug, info, country_page(slug, info)).items():
                p = out/filename
                temp = p.with_suffix('.next')
                temp.write_text(body,encoding='utf-8')
                temp.replace(p)
            print(slug, stamp, len(info['plans']))
        except (ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
            print(slug,'keeping last verified page',type(err).__name__,file=sys.stderr)
            failures.append(slug)
    if failures:
        raise SystemExit('incomplete refresh: '+', '.join(failures))


if __name__ == '__main__':
    refresh(Path(sys.argv[1]))
