"""Read the public retail catalogues. No account, payment, referral or purchase calls."""
from datetime import datetime, timezone
from decimal import Decimal
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from urllib.parse import unquote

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
    # Added 2026-12-20: countries people search for on the demo shop's pages (Search Console, 20 Oct to 18 Dec) and
    # for which both sellers publish a 1 GB / 7 day plan.
    'india': ('in','India','Delhi, Agra and Jaipur by train', 8, 180, 400,
        'Save your train tickets and the hotel addresses before each leg. Count the hours on the train as well: maps and messages keep using data between cities.'),
    'saudi-arabia': ('sa','Saudi Arabia','Riyadh and Jeddah on business', 6, 250, 500,
        'Add one video call a day if the office Wi-Fi is not yours to use. Download the ride-hailing and maps apps on Wi-Fi before you fly.'),
    'pakistan': ('pk','Pakistan','Lahore and Islamabad with family', 10, 150, 300,
        'Family visits mean long video calls home: check what one hour costs on your phone’s data counter. Save the addresses offline before you go.'),
    'rwanda': ('rw','Rwanda','Kigali and three days in the national parks', 7, 120, 250,
        'The signal can be weaker near the parks, so download maps and permits in Kigali. Count photo uploads only for the days you are back in town.'),
    'bhutan': ('bt','Bhutan','Paro, Thimphu and a valley trek', 7, 90, 200,
        'Mountain valleys can go hours without a signal. Save the itinerary and your guide’s contact offline, and budget data for the evenings in town.'),
    'timor-leste': ('tl','Timor-Leste','Dili and the island of Atauro', 6, 100, 200,
        'Download the ferry times and maps in Dili in case the signal on the island is weak. A small plan is enough if you only message and check maps.'),
    'dominica': ('dm','Dominica','A week of hiking and hot springs', 7, 110, 200,
        'Trail maps work offline if you save them first. If you arrive by ferry from another island, check that your plan covers both.'),
    'tajikistan': ('tj','Tajikistan','Dushanbe and the Pamir Highway', 10, 80, 300,
        'Expect days without a signal on the mountain road. Download maps for the whole route in Dushanbe and count data only for the towns.'),
    'south-africa': ('za','South Africa','Cape Town and the Garden Route by car', 10, 220, 600,
        'Download the driving route on Wi-Fi and add navigation for each day on the road. A passenger sharing your hotspot adds to the daily figure.'),
    'guinea-bissau': ('gw','Guinea-Bissau','Bissau and the Bijagós islands', 6, 80, 150,
        'Save boat schedules and your lodge’s contact before leaving Bissau. Plan to be offline on the islands and keep the data for the capital.'),
    'morocco': ('ma','Morocco','Marrakech, the Atlas and Essaouira', 8, 160, 350,
        'The medina is easier with an offline map: download it before you arrive. Count a few video uploads if you post from the trip.'),
    'french-guiana': ('gf','French Guiana','Cayenne and a launch at Kourou', 5, 150, 250,
        'Save the transfer details and the launch-day schedule on Wi-Fi. Count live video if you plan to stream the launch to friends.'),
    'hungary': ('hu','Hungary','A long weekend in Budapest', 4, 200, 300,
        'Download the transit map and your thermal bath tickets on Wi-Fi. A 7-day plan covers a long weekend with days to spare, so choose by data, not by time.'),
    'malawi': ('mw','Malawi','Lilongwe and Lake Malawi', 8, 90, 200,
        'Save lodge directions and bus times before leaving the city. Keep a reserve for messages and payments on travel days.'),
    'martinique': ('mq','Martinique','Fort-de-France and the beaches by car', 7, 180, 350,
        'Download the island map for driving and save your ferry or flight details. If you hop to another island, check that the plan still works there.'),
    'canada': ('ca','Canada','Vancouver to Banff by road', 9, 250, 700,
        'Mountain highways have gaps in coverage: download the route on Wi-Fi. Add music streaming and a passenger’s hotspot use to the daily figure.'),
    'azerbaijan': ('az','Azerbaijan','Baku and a day trip to Gobustan', 5, 170, 250,
        'Save the tour pickup point and your hotel address. Ride-hailing and maps are the main daily use on a city trip like this.'),
    'kazakhstan': ('kz','Kazakhstan','Almaty and the mountains nearby', 6, 160, 300,
        'Download trail and cable-car information in the city. Count the drive days separately if you use live navigation.'),
    'mozambique': ('mz','Mozambique','Maputo and the coast at Tofo', 8, 100, 250,
        'Save bus or flight details for the trip up the coast. Keep photo uploads for evenings with a stable signal.'),
    'hong-kong': ('hk','Hong Kong','Four days in the city with a Macau day trip', 4, 300, 300,
        'Check whether the plan also works in Macau before the day trip. City days use more data than you expect: maps, tickets and payments all go through the phone.'),
    'vietnam': ('vn','Vietnam','Hanoi to Ho Chi Minh City with stops', 12, 190, 500,
        'Twelve days need a 30-day plan: a 7-day plan ends before the trip does. Save every booking offline before overnight trains or buses.'),
    'argentina': ('ar','Argentina','Buenos Aires and Patagonia', 11, 170, 500,
        'Download maps for Patagonia in Buenos Aires. Count the days in the south at a lower figure: you can be offline for hours at a time.'),
    'peru': ('pe','Peru','Lima, Cusco and Machu Picchu', 9, 140, 400,
        'Save your Machu Picchu entry ticket and train tickets offline. Count data for the evenings in Cusco rather than for the trail.'),
    'china': ('cn','China','Beijing and Shanghai by high-speed train', 8, 250, 500,
        'Install and set up your maps, translation and payment apps before you leave. Save train tickets and hotel addresses in Chinese characters.'),
}
# Japan has its own page with Tutu's live quote for 1 GB / 7 days (services/japan-esim). Its other plans are read here
# like a country's and written as plans.json for that page to show (2026-12-19), not as a country page.
JAPAN = ('jp', 'japan')
ATLI = 'https://api.heyatli.com/explore/plans'
TUTU = 'https://tutuesim.com/en/esim/'
SIZES = (1, 3, 5, 10, 20)


def cents(value):
    price = Decimal(str(value))
    if not price.is_finite() or not 0 < price < 1000 or price * 100 != int(price * 100):
        raise ValueError('invalid price')
    return int(price * 100)


def pair(slug, html, catalogue, stamp, cc=None):
    cc = cc or TRIPS[slug][0]
    products = [json.loads(raw) for raw in re.findall(
        r'<script type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)]
    product, = [v for v in products if isinstance(v, dict) and v.get('@type') == 'Product']
    country, = [c for c in catalogue if c['id'] == cc and c['countries'] == [cc] and c.get('category') == 'local']
    rows = {}
    for gb in SIZES:
        days = 7 if gb == 1 else 30
        left = [o for o in product['offers'] if o['name'] == f'{gb} GB · {days} days'
                and o['priceCurrency'] == 'USD' and o['availability'] == 'https://schema.org/InStock'
                and o['sku'].startswith(cc.upper()+'-') and re.fullmatch(re.escape(TUTU+slug+'/')+r'(\?plan=[^&]*)?', o['url'])]
        right = [o for o in country['packages'] if o.get('data_amount_gb') == gb and o.get('validity_days') == days
                 and not o.get('is_unlimited')]
        if len(left) > 1 or len(right) > 1:
            raise ValueError('ambiguous offer')
        if not (left or right):
            continue
        row = dict(gb=gb, days=days)
        if left:
            # Tutu writes some plan codes with an encoded "@" (P6RP7AV5S%40BT). The code is kept decoded and
            # encoded again wherever a link is built.
            # Since 2026-12-24 the offer's address no longer names the plan; its sku does (TR-CKH265). ?plan= still opens it.
            code = unquote(left[0]['url'].partition('?plan=')[2]) or left[0]['sku'].split('-', 1)[1]
            if not re.fullmatch('[a-zA-Z0-9_@-]{1,80}',code):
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
            from structured import mark
            for filename, body in country_versions(slug, info, country_page(slug, info)).items():
                p = out/filename
                temp = p.with_suffix('.next')
                temp.write_text(mark(body),encoding='utf-8')
                temp.replace(p)
            # The same offers for agents: /services/esim/<slug>/plans.json, read by the esim MCP door (okx-a2mcp).
            p = out/(slug+'.json')
            temp = p.with_suffix('.next')
            temp.write_text(json.dumps(country_plans(slug, info)), encoding='utf-8')
            temp.replace(p)
            print(slug, stamp, len(info['plans']))
        except (ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
            print(slug,'keeping last verified page',type(err).__name__,file=sys.stderr)
            failures.append(slug)
    try:
        time.sleep(1)
        cc, slug = JAPAN
        raw = download(TUTU+slug+'/')
        stamp = datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')
        info = pair(slug, raw, data, stamp, cc=cc)
        p = out/'japan.json'
        temp = p.with_suffix('.next')
        temp.write_text(json.dumps(country_plans(slug, info)), encoding='utf-8')
        temp.replace(p)
        print(slug, stamp, len(info['plans']))
    except (ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
        print('japan keeping last verified plans', type(err).__name__, file=sys.stderr)
        failures.append('japan')
    if failures:
        raise SystemExit('incomplete refresh: '+', '.join(failures))


def country_plans(slug, info):
    """plans.json for a country: each offer as its price in cents and the seller link, built the way
    explore.country_page builds a country's links (Tutu identifies us with src, Atli carries our referral code).
    The Japan page reads it for its table; the esim MCP door reads every country's."""
    from urllib.parse import urlencode
    cc = JAPAN[0] if slug == JAPAN[1] else TRIPS[slug][0]
    plans = []
    for row in info['plans']:
        plan = dict(gb=row['gb'], days=row['days'])
        if 'tutu' in row:
            plan['tutu'] = dict(cents=row['tutu'][0], url=TUTU+slug+'/?src=aimarket&'+urlencode({'plan': row['tutu'][1]}))
        if 'atli' in row:
            plan['atli'] = dict(cents=row['atli'][0], url=f"https://app.heyatli.com/explore/{cc}/{row['atli'][1]}?referral=MODELMARKET")
        plans.append(plan)
    return dict(checked=info['checked'], plans=plans, networks=info['networks'])


if __name__ == '__main__':
    refresh(Path(sys.argv[1]))
