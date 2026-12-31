"""The pay-with-USDT page: readers, the sum and the text. No network. python3 -m unittest test_usdt"""
import json
import re
import unittest
from unittest import mock

import portal
import usdt
import usdt_data as data

SNAP = json.loads(usdt.SNAPSHOT.read_text())


def small(**prices):
    return dict(fees=dict(tron=dict(usd=1.94, high=3.83, trx=[6.8, 13.4], at='2026-12-24 20:00 UTC'), ethereum=dict(usd=.14, high=.2, at='2026-12-24 20:00 UTC'),
                          bnb=dict(usd=.002, high=.03, at='2026-12-24 20:00 UTC')),
                shops={k: {'turkey': [v, '2026-12-24 20:00 UTC']} for k, v in prices.items()})


class Readers(unittest.TestCase):
    def read(self, shop, page, slug='turkey'):
        with mock.patch.object(data, 'curl', lambda *a, **k: page):
            return data.SHOPS[shop](slug, data.COUNTRY[slug])

    def test_cryptorefills_takes_the_price_on_the_button(self):
        plan = '{\\"localized_denomination\\":\\"5 GB 30 Days\\",\\"coin_amount\\":\\"6.36\\",\\"coin\\":\\"USDT\\"}'
        page = '<script type="application/ld+json">{"offers":[{"name":"5 GB 30 Days","price":"2.89"}]}</script>' + plan
        self.assertEqual(self.read('cryptorefills', page + '<button aria-label="5 GB 30 Days. Traveler. $6.36">'), [[5, 30, 636]])
        with self.assertRaises(ValueError):
            self.read('cryptorefills', page + '<button aria-label="5 GB 30 Days. Traveler. $7.10">')

    def test_buyukesim_keeps_days_with_their_plans(self):
        page = '<h2>Plans and prices</h2> 7 days 1 GB Weekend trip 5G $ 1.99 ~$0.28/day 30 days 3 GB Most popular 5G $ 4.99 $1.66/GB 5 GB Extended stay 5G $ 8.99 $1.80/GB 180 days 50 GB 5G $ 51.99 $1.04/GB'
        self.assertEqual(self.read('buyukesim', page), [[1, 7, 199], [3, 30, 499], [5, 30, 899], [50, 180, 5199]])

    def test_esimwithcrypto_leaves_unlimited_out(self):
        offer = lambda n, p: dict(name=n, price=p, priceCurrency='USD', availability='https://schema.org/InStock')
        ld = {'@graph': [{'@type': 'Product', 'offers': dict(offers=[offer('Turkey eSIM — 5 GB, 30 days', 4.89), offer('Turkey eSIM — unlimited data, 7 days', 14.99)])}]}
        self.assertEqual(self.read('esimwithcrypto', f'<script type="application/ld+json">{json.dumps(ld)}</script>'), [[5, 30, 489]])

    def test_a_worse_plan_is_dropped_and_a_bad_price_refused(self):
        self.assertEqual(data.valid([[5, 7, 600], [5, 30, 500], [1, 7, 100]]), [[1, 7, 100], [5, 30, 500]])
        with self.assertRaises(ValueError):
            data.cents('0')
        with self.assertRaises(ValueError):
            data.valid([[1, 7, 100]])

    def test_an_unread_shop_keeps_its_last_value_and_date(self):
        def fail(*a, **k):
            raise ValueError
        old = {'turkey': [[[1, 7, 100]], '2026-12-01 02:00 UTC']}
        with mock.patch.object(data, 'curl', fail), mock.patch.object(data.time, 'sleep', lambda s: None):
            rows, failed = data.read_shop('esimwithcrypto', old)
        self.assertEqual(rows, old)
        self.assertEqual(len(failed), len(data.COUNTRY))


class Sum(unittest.TestCase):
    def test_total_and_reasons(self):
        d = small(esimwithcrypto=[[1, 7, 89], [5, 30, 489]], cypher=[[5, 15, 915]], roamzy=102, anonesim=320, cryptorefills=[[5, 30, 636]])
        q = lambda shop, gb=5, days=7, net='any': usdt.quote(d, shop, 'turkey', gb, days, net)
        total, pay, fee, net, plan = q('esimwithcrypto')
        self.assertEqual((round(total, 6), pay, round(fee, 6), net, plan), (503, 489, 14, 'ethereum', [5, 30, 489]))
        self.assertEqual(q('esimwithcrypto', net='tron')[0], 489 + 194)
        self.assertEqual(q('esimwithcrypto', net='bnb'), 'noNetwork')
        self.assertEqual(q('cypher', days=20), 'noPlan')
        self.assertEqual(q('buyukesim'), 'noCountry')
        self.assertEqual(q('cryptorefills', net='ethereum'), 'tooSmall')
        self.assertEqual(q('roamzy')[1], 2000)                     # the smallest top-up
        self.assertEqual(q('anonesim')[1], 1600 + 500)             # 5 GB at 3.20 and the setup fee
        self.assertEqual(usdt.cheapest(d, 'turkey', 5, 7, 'any')[1], 'esimwithcrypto')

    def test_page_says_what_the_data_says(self):
        for lang in usdt.LANG:
            html = usdt.page(lang, portal.shell, SNAP, {})
            for left in ('{tron}', '{cheap}', '{share', '{trx', 'None'):
                self.assertNotIn(left, html.split('usdtData')[0])
            blob = json.loads(re.search(r'id="usdtData">(.*?)</script>', html, re.S)[1])
            self.assertEqual(blob['prices'], SNAP['shops'])
            self.assertIn(usdt.money(SNAP['fees']['tron']['usd'] * 100, lang), html)
            self.assertNotRegex(html, r' style=| on[a-z]+=')       # the page's policy allows neither
        self.assertEqual(usdt.money(.2, 'en'), '<$0.01')
        self.assertEqual(usdt.money(1234, 'fr'), '$12,34')

    def test_every_country_has_an_offer(self):
        for slug in data.COUNTRY:
            self.assertTrue(usdt.cheapest(SNAP, slug, 1, 7, 'any'), slug)


if __name__ == '__main__':
    unittest.main()
