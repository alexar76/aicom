"""Prices of eSIM shops that take USDT, and what a USDT transfer costs on each network.

Public pages only: no account, no order, no payment. Each shop is asked about one country a second at most, and only
at addresses its robots.txt leaves open (checked 2026-12-24). Bitrefill refuses scripts, so it is never asked.
  python3 usdt_data.py <file.json>    read everything again; what cannot be read keeps its last value and date
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html import unescape
import json
from pathlib import Path
import re
import subprocess
import sys
import time

from prices import JAPAN, TRIPS

AGENT = 'Mozilla/5.0 (compatible; modelmarket-prices/1.0; +https://modelmarket.dev/services)'
COUNTRY = {**{slug: trip[0] for slug, trip in TRIPS.items()}, JAPAN[1]: JAPAN[0]}
# Where a shop shows a country, and the names it spells its own way.
ADDRESS = dict(
    cryptorefills=('https://www.cryptorefills.com/en/esim/{}', dict(
        turkey='turkiye', uk='united_kingdom', usa='united_states', uae='united_arab_emirates',
        **{s: s.replace('-', '_') for s in COUNTRY if '-' in s})),
    esimwithcrypto=('https://esimwithcrypto.com/esim/{}/', {}),
    cypher=('https://cypheresim.com/esim/{}', {}),
    buyukesim=('https://buyukesim.com/en/travel-esim/{}/', COUNTRY),
    roamzy=('https://roamzy.io/countries/esim-{}', dict(
        usa='united-states', uk='united-kingdom', uae='united-arab-emirates', **{'south-korea': 'republic-of-korea'},
        martinique='guadeloupe-martinique-french-guiana', **{'french-guiana': 'guadeloupe-martinique-french-guiana'})),
    anonesim=('https://anonesim.io/rates', {}))
NETWORKS = ('tron', 'ethereum', 'bnb', 'arbitrum', 'polygon', 'solana')


def now():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')


def curl(url, *more, size=4194304):
    return subprocess.check_output(['curl', '-fsSL', '--compressed', '--max-time', '20', '--max-filesize', str(size),
                                    '-A', AGENT, *more, url], stderr=subprocess.DEVNULL).decode()


def post(url, body, *headers):
    more = [x for h in ('content-type: application/json', *headers) for x in ('-H', h)]
    return curl(url, *more, '--data-binary', json.dumps(body))


def address(shop, slug):
    link, names = ADDRESS[shop]
    return link.format(names.get(slug, slug))


def cents(value):
    amount = round(float(value) * 100)
    if not 0 < amount < 100000:
        raise ValueError('price out of range')
    return amount


def plain(html):
    html = re.sub(r'<(script|style|svg)[\s\S]*?</\1>', ' ', html)
    return re.sub(r'\s+', ' ', unescape(re.sub(r'<[^>]+>', ' ', html)))


# --- shops: country -> [[GB, days, cents], ...] or, for a shop that charges by the gigabyte, cents per GB ---

def esimwithcrypto(slug, cc):
    html = curl(address('esimwithcrypto', slug))
    plans = []
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', html, re.S):
        for node in json.loads(block).get('@graph', []):
            if node.get('@type') != 'Product' and 'Product' not in (node.get('@type') or []):
                continue
            for o in (node.get('offers') or {}).get('offers', []):
                m = re.search(r'— (\d+) GB, (\d+) days$', o['name'])
                if m and o['priceCurrency'] == 'USD' and o['availability'].endswith('/InStock'):
                    plans.append([int(m[1]), int(m[2]), cents(o['price'])])
    return plans


def cryptorefills(slug, cc):
    # The page's search markup carries a lower number than the buyer sees; coin_amount is the price on the button.
    html = curl(address('cryptorefills', slug)).replace('\\"', '"')
    found = re.findall(r'"localized_denomination":"(\d+) GB (\d+) Days","coin_amount":"([\d.]+)","coin":"USDT"', html)
    shown = {f'{float(p):.2f}' for p in re.findall(r'aria-label="\d+ GB \d+ Days\.[^"]*?\$([\d.]+)"', html)}
    plans = [[int(g), int(d), cents(p)] for g, d, p in found]
    if not shown <= {f'{p[2] / 100:.2f}' for p in plans}:
        raise ValueError('button price differs from the plan list')
    return plans


def cypher(slug, cc):
    raw = post('https://cypheresim.com/mcp', {'jsonrpc': '2.0', 'id': 1, 'method': 'tools/call', 'params': {
        'name': 'list_plans', 'arguments': {'destination': cc.upper(), 'type': 'data'}}},
        'accept: application/json, text/event-stream')
    if not raw.lstrip().startswith('{'):
        raw = next(line[5:] for line in raw.splitlines() if line.startswith('data:'))
    result = json.loads(raw)['result']
    data = result.get('structuredContent') or json.loads(result['content'][0]['text'])
    return [[p['data_gb'], p['days'], cents(p['price_usd'])] for p in data['plans']
            if not p['data_unlimited'] and p['currency'] == 'USD' and p['data_gb'] and cc.upper() in p['countries']]


def buyukesim(slug, cc):
    text = plain(curl(address('buyukesim', slug)))
    text = text[text.index('Plans and prices'):].split('Where your data comes out')[0]
    plans, days = [], None
    for m in re.finditer(r'(\d+) days (?=\d+ GB)|(\d+) GB [^$]{0,60}?\$ ([\d.]+) [~$]', text):
        if m[1]:
            days = int(m[1])
        elif days:
            plans.append([int(m[2]), days, cents(m[3])])
    return plans


def roamzy(slug, cc):
    for block in re.findall(r'<script[^>]*ld\+json[^>]*>(.*?)</script>', curl(address('roamzy', slug)), re.S):
        for node in json.loads(block).get('@graph', []):
            for unit in (node.get('offers') or {}).get('priceSpecification', []) if isinstance(node.get('offers'), dict) else []:
                if unit.get('unitText') == 'GB' and unit.get('priceCurrency') == 'USD':
                    return cents(unit['price'])
    raise ValueError('no rate')


def anonesim():
    names = {'United Kingdom': 'uk', 'United States': 'usa', 'UAE': 'uae'}
    text = plain(curl(address('anonesim', '')))
    rates = {}
    for name, rate in re.findall(r'\W ([A-Z][A-Za-z ]+?) \$ ([\d.]+) [\d.]+ GB', text):
        slug = names.get(name, name.lower().replace(' ', '-'))
        if slug in COUNTRY:
            rates[slug] = cents(rate)
    if len(rates) < 10:
        raise ValueError('rates page changed')
    return rates


SHOPS = dict(cryptorefills=cryptorefills, esimwithcrypto=esimwithcrypto, cypher=cypher, buyukesim=buyukesim, roamzy=roamzy)


def valid(value):
    if isinstance(value, int):
        return value
    plans = sorted({tuple(p) for p in value})
    if len(plans) < 2:
        raise ValueError('too few plans')
    # A plan that costs no less than another with at least as much data and as many days is never the answer.
    return [list(p) for p in plans if not any(q != p and q[0] >= p[0] and q[1] >= p[1] and q[2] <= p[2] for q in plans)]


def read_shop(name, old):
    rows, failed = {}, []
    for slug, cc in COUNTRY.items():
        try:
            rows[slug] = [valid(SHOPS[name](slug, cc)), now()]
        except (ValueError, KeyError, TypeError, IndexError, StopIteration, subprocess.SubprocessError) as err:
            failed.append(f'{name}/{slug}:{type(err).__name__}')
            if slug in old:
                rows[slug] = old[slug]
        time.sleep(1)
    return rows, failed


# --- networks: what a plain USDT transfer costs the sender, in USD ---

EVM = dict(
    ethereum=('https://ethereum-rpc.publicnode.com', '0xdAC17F958D2ee523a2206206994597C13D831ec7', 'ETH', 8),
    bnb=('https://bsc-rpc.publicnode.com', '0x55d398326f99059fF775485246999027B3197955', 'BNB', 20),
    arbitrum=('https://arb1.arbitrum.io/rpc', '0xFd086bC7CD5C481DCC9C85ebE478A1C0b69FCbb9', 'ETH', 800),
    polygon=('https://polygon.drpc.org', '0xc2132D05D31c914a87C6611C10748AEb04B58e8F', 'POL', 40))
TRANSFER = '0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef'


def rate(coin):
    return float(json.loads(curl(f'https://api.coinbase.com/v2/prices/{coin}-USD/spot'))['data']['amount'])


def rpc(url, method, *params):
    return json.loads(post(url, {'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': list(params)}))['result']


def evm(name):
    """Median and 90th percentile over recent transfers sent straight to the USDT contract."""
    url, token, coin, span = EVM[name]
    head = int(rpc(url, 'eth_blockNumber'), 16)
    logs = rpc(url, 'eth_getLogs', dict(fromBlock=hex(head - span), toBlock=hex(head - 4), address=token, topics=[TRANSFER]))
    fees = []
    for tx in list(dict.fromkeys(log['transactionHash'] for log in logs))[:70]:
        got = rpc(url, 'eth_getTransactionReceipt', tx)
        if got and (got['to'] or '').lower() == token.lower() and int(got['gasUsed'], 16) < 110000:
            fees.append(int(got['gasUsed'], 16) * int(got['effectiveGasPrice'], 16) / 1e18)
    return spread(fees, rate(coin))


def spread(fees, price):
    if len(fees) < 8:
        raise ValueError('too few transfers')
    fees.sort()
    return dict(usd=fees[len(fees) // 2] * price, high=fees[int(len(fees) * .9)] * price, sample=len(fees))


def tron(name):
    """A sender with no staked TRX burns TRX for energy: twice as much when the recipient has never held USDT."""
    chain = {p['key']: p.get('value') for p in json.loads(post('https://api.trongrid.io/wallet/getchainparameters', {}))['chainParameter']}
    price = rate('TRX')
    trx = lambda energy: energy * chain['getEnergyFee'] / 1e6 + .345
    return dict(usd=trx(64285) * price, high=trx(130285) * price, trx=[round(trx(64285), 1), round(trx(130285), 1)])


def solana(name):
    url = 'https://solana-rpc.publicnode.com'
    slot, fees = rpc(url, 'getSlot', dict(commitment='finalized')), []
    for back in range(20, 60, 6):
        try:
            block = rpc(url, 'getBlock', slot - back, dict(encoding='jsonParsed', transactionDetails='full', maxSupportedTransactionVersion=1, rewards=False))
        except (KeyError, subprocess.SubprocessError):
            continue
        for t in block['transactions']:
            kinds = {i['parsed']['type'] for i in t['transaction']['message']['instructions']
                     if isinstance(i.get('parsed'), dict) and i.get('program') == 'spl-token'}
            if not t['meta']['err'] and kinds and kinds <= {'transfer', 'transferChecked'}:
                fees.append(t['meta']['fee'] / 1e9)
        if len(fees) >= 40:
            break
    return spread(fees, rate('SOL'))


def read_fee(name, old):
    try:
        got = (evm if name in EVM else dict(tron=tron, solana=solana)[name])(name)
        if not 0 < got['usd'] < 100:
            raise ValueError('fee out of range')
        return {**{k: round(v, 5) if isinstance(v, float) else v for k, v in got.items()}, 'at': now()}, []
    except (ValueError, KeyError, TypeError, IndexError, subprocess.SubprocessError) as err:
        return old, [f'{name}:{type(err).__name__}']


def collect(old):
    shops, fees, failed = {}, {}, []
    with ThreadPoolExecutor(12) as pool:
        jobs = {n: pool.submit(read_shop, n, old.get('shops', {}).get(n, {})) for n in SHOPS}
        costs = {n: pool.submit(read_fee, n, old.get('fees', {}).get(n)) for n in NETWORKS}
        for n, job in jobs.items():
            shops[n], bad = job.result()
            failed += bad
        for n, job in costs.items():
            got, bad = job.result()
            failed += bad
            if got:
                fees[n] = got
    try:
        stamp = now()
        shops['anonesim'] = {k: [v, stamp] for k, v in anonesim().items()}
    except (ValueError, subprocess.SubprocessError) as err:
        failed.append(f'anonesim:{type(err).__name__}')
        shops['anonesim'] = old.get('shops', {}).get('anonesim', {})
    return dict(checked=now(), fees=fees, shops=shops), failed


if __name__ == '__main__':
    path = Path(sys.argv[1])
    data, failed = collect(json.loads(path.read_text()) if path.exists() else {})
    if len(data['fees']) < 4 or sum(map(bool, data['shops'].values())) < 3:
        raise SystemExit('too little could be read: ' + ', '.join(failed))
    temp = path.with_suffix('.next')
    temp.write_text(json.dumps(data, separators=(',', ':')))
    temp.replace(path)
    print(data['checked'], {n: len(r) for n, r in data['shops'].items()}, 'not read:', failed or 'nothing')
