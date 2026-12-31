"""Offline checks for matching retail offers and aggregate reporting."""
import json
import re
from html.parser import HTMLParser
from pathlib import Path
import tempfile
import unittest
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import build
import count
from prices import pair, TRIPS, TUTU
import explore


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == 'a':
            self.links.append(dict(attrs))


class SearchTests(unittest.TestCase):
    def setUp(self):
        self.offers = [
            dict(name=f"{gb} GB · {days} days", sku=f"FR-abc-{gb}", priceCurrency="USD", price="3.99",
                 availability="https://schema.org/InStock", url=TUTU+f"france/?plan=abc-{gb}")
            for gb, days in [(1,7),(3,30),(5,30)]]
        self.packages = [dict(id="ab12cdef-1122-3344-5566-123456789abc", price_usd=4.99,
                              data_amount_gb=gb,validity_days=days,is_unlimited=False)
                         for gb, days in [(1,7),(3,30),(5,30)]]

    def match(self):
        ld=json.dumps({"@type":"Product","offers":self.offers})
        return pair("france",'<script type="application/ld+json">'+ld+'</script>',
                    [dict(id="fr",countries=["fr"],category="local",packages=self.packages)],"snapshot")

    def test_exact(self):
        self.packages[1]["validity_days"]=15
        self.offers[2]["priceCurrency"]="EUR"
        plans=self.match()["plans"]
        self.assertEqual(plans[0]["tutu"][0],399)
        self.assertEqual(plans[0]["atli"][0],499)
        self.assertNotIn("atli",plans[1])
        self.assertNotIn("tutu",plans[2])

    def test_plan_code_from_sku(self):
        self.offers[0]["url"]=TUTU+"france/"
        self.offers[1]["url"]=TUTU+"france/?ref=x"
        plans=self.match()["plans"]
        self.assertEqual(plans[0]["tutu"],[399,"abc-1"])
        self.assertNotIn("tutu",plans[1])

    def test_reject(self):
        for update in ({"price":"0"},{"price":"4.999"},{"availability":"sold out"},
                       {"url":TUTU+"france/?plan=abc&redirect=other"}):
            with self.subTest(update=update):
                old=self.offers[0]
                self.offers[0]={**old,**update}
                with self.assertRaises(ValueError):
                    self.match()
                self.offers[0]=old
        self.packages.append(self.packages[0])
        with self.assertRaises(ValueError):
            self.match()

    def test_destination_attribution(self):
        snapshot = json.loads((build.HERE / "prices-20261217.json").read_text())
        self.assertIn("may earn a commission", explore.directory())
        self.assertIn("/services/esim/japan?from=destinations", explore.directory())
        for slug, (cc, *_) in TRIPS.items():
            with self.subTest(slug=slug):
                info = snapshot[slug]
                html = explore.country_page(slug, info)
                self.assertLess(html.index("may earn a commission"), html.index("<table>"))
                links = Links()
                links.feed(html)
                plans = [a for a in links.links if "data-action" in a]
                expected = []
                for row in info["plans"]:
                    if "tutu" in row:
                        # A code with "@" goes into the link encoded, as Tutu writes it on its own pages.
                        code = quote(row["tutu"][1], safe="")
                        expected.append(("tutu", f"{TUTU}{slug}/?src=aimarket&plan={code}"))
                    if "atli" in row:
                        code = row["atli"][1]
                        expected.append(("atli", f"https://app.heyatli.com/explore/{cc}/{code}?referral=MODELMARKET"))
                self.assertEqual([(a["data-action"], a["href"]) for a in plans], expected)
                self.assertTrue(all(a.get("rel") == "sponsored" for a in plans))
                self.assertIn(f"{TUTU}{slug}/?src=aimarket", [a["href"] for a in links.links])
                self.assertNotIn("mmq=", html)

    def test_placement(self):
        for label in count.PLACEMENTS:
            self.assertEqual(count.placement("/services/esim?from="+label, "esim"), label)
            self.assertEqual(count.placement("/services/event?page=uk&action=tutu&from="+label, "uk"), label)
            self.assertEqual(count.placement("/services/esim/japan?from="+label, "japan"), "-")
        for value in ("private", "qiita&from=", "qiita&from=blog-kit", ""):
            self.assertEqual(count.placement("/services/esim/usa?from="+value, "usa"), "-")

    def test_the_host_generator_gets_every_module_it_loads(self):
        # prices.py runs on the host from its own copy of these files (install_prices.sh).
        here = Path(__file__).resolve().parent
        listed = set(re.search(r'^MODULES="([^"]+)"', (here / "install_prices.sh").read_text(), re.M)[1].split())
        need, todo = set(), ["prices.py"]
        while todo:
            name = todo.pop()
            if name in need:
                continue
            need.add(name)
            for module in re.findall(r"^\s*(?:import|from) (\w+)", (here / name).read_text(), re.M):
                if (here / (module + ".py")).exists():
                    todo.append(module + ".py")
        self.assertEqual(listed, need)

    def test_reporting(self):
        with tempfile.TemporaryDirectory() as d:
            build.build(Path(d))
            sitemap=ElementTree.parse(Path(d)/"sitemap.xml")
            paths={urlsplit(node.text).path for node in sitemap.findall(".//{*}loc")}
            self.assertEqual(set(count.ROUTES),paths)
        for route,key in count.ROUTES.items():
            self.assertEqual(count.classify("GET",route+"?from=destinations","200"),(key,"view"))
        self.assertEqual(count.classify("GET","/services/event?page=france&action=tutu","204"),("france","tutu"))
        self.assertIsNone(count.classify("GET","/services/event?page=japan&action=tutu","204"))
        self.assertEqual(count.source("https://www.google.co.jp/"),"google")
        self.assertEqual(count.source("https://www.google.com.example.org/"),"external")
        self.assertEqual(count.source("-"),"unknown")


if __name__=="__main__":
    unittest.main()
