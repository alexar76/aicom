"""python3 -m unittest multica/signals-watch/test_referrers.py"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import nginx_include as n  # noqa: E402
import referrers as r  # noqa: E402

BROWSER = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/141.0 Safari/537.36"
DAY = "2026-12-02"


def line(client: str, path: str, referer: str = "-", *, status: int = 200, method: str = "GET",
         stamp: str = "02/Dec/2026:12:00:00 +0000", agent: str = BROWSER) -> str:
    return f'{client} - - [{stamp}] "{method} {path} HTTP/1.1" {status} 512 "{referer}" "{agent}"\n'


def summary(lines: list[str], **kw) -> dict:
    return r.summarize(lines, day=DAY, site="histor.modelmarket.dev", **kw)


class Referrers(unittest.TestCase):
    def test_an_outside_page_is_reported_without_its_query_string_and_without_the_visitor(self):
        doc = summary([
            line("203.0.113.7", "/badge/4604b80f59f25096.svg?v=2", "https://homouniversalis.ai/?utm_source=x&email=a@b.c"),
            line("203.0.113.8", "/badge/4604b80f59f25096.svg", "https://homouniversalis.ai/"),
            line("203.0.113.8", "/s/4604b80f59f25096", "https://homouniversalis.ai/"),
        ])
        self.assertEqual(doc["referrers"], [{"from": "https://homouniversalis.ai/", "host": "homouniversalis.ai",
                                             "to": "/badge/4604b80f59f25096.svg", "hits": 3}])
        text = json.dumps(doc)
        for private in ("203.0.113", "utm_source", "a@b.c", "Mozilla", "?v=2"):
            self.assertNotIn(private, text)
        self.assertEqual(doc["counted"]["referringSites"], 1)

    def test_our_own_sites_and_servers_are_not_outside_referrers(self):
        doc = summary([
            line("203.0.113.7", "/s/1", "https://modelmarket.dev/blog/x/"),
            line("203.0.113.7", "/s/1", "https://histor.modelmarket.dev/"),
            line("198.51.100.20", "/s/1", "https://example.org/list"),
            line("203.0.113.9", "/s/1", "https://notmodelmarket.dev/"),
        ], own_domains=("modelmarket.dev",), own_clients=("198.51.100.",))
        self.assertEqual([row["host"] for row in doc["referrers"]], ["notmodelmarket.dev"])

    def test_a_scanner_with_a_forged_referer_is_dropped_whole(self):
        scanner = [line("192.0.2.66", f"/{n}/.env", "https://duckduckgo.com/", status=404) for n in range(40)]
        scanner += [line("192.0.2.66", "/", "https://duckduckgo.com/"), line("192.0.2.66", "/", "https://evil.example.com/")]
        doc = summary(scanner + [line("203.0.113.7", "/datasets/", "https://duckduckgo.com/"), line("203.0.113.7", "/assets/desk.js")])
        self.assertEqual(doc["referrers"], [])
        self.assertEqual(doc["search"], {"duckduckgo": {"hits": 1, "visitors": 1}})
        self.assertEqual(doc["counted"]["scannersDropped"], 1)

    def test_a_busy_reader_with_few_refusals_is_not_a_scanner(self):
        reader = [line("203.0.113.7", f"/s/{n}", "https://ai.tn/fr/mcp/x") for n in range(30)]
        reader += [line("203.0.113.7", "/favicon.ico", status=404) for _ in range(3)]
        self.assertEqual(summary(reader)["referrers"][0]["hits"], 30)

    def test_search_and_answer_engines_are_counted_apart(self):
        doc = summary([
            line("203.0.113.1", "/", "https://www.google.com/"),
            line("203.0.113.1", "/s/1", "https://www.google.co.uk/"),
            line("203.0.113.2", "/", "https://gemini.google.com/"),
            line("203.0.113.3", "/", "https://www.bing.com/search?q=histor"),
            line("203.0.113.4", "/", "https://m.baidu.com/from=844b"),
            line("203.0.113.5", "/", "https://chatgpt.com/"),
        ] + [line(f"203.0.113.{n}", "/assets/desk.js") for n in range(1, 6)])
        self.assertEqual(doc["referrers"], [])
        self.assertEqual(doc["search"]["google"], {"hits": 2, "visitors": 1})
        self.assertEqual({k: v["hits"] for k, v in doc["search"].items()},
                         {"google": 2, "gemini": 1, "bing": 1, "baidu": 1, "chatgpt": 1})

    def test_a_search_visit_counts_only_when_the_client_drew_a_page(self):
        # A forged Referer: many addresses, a page each, nothing a browser would fetch next.
        farm = [line(f"198.51.100.{n}", f"/s/{n}", "https://www.google.com/") for n in range(60)]
        reader = [line("203.0.113.9", "/s/7", "https://www.google.com/"), line("203.0.113.9", "/assets/desk.js"),
                  line("203.0.113.9", "/assets/desk.css", status=304)]
        # A script that was refused, or fetched on another day, draws nothing.
        other = [line("203.0.113.10", "/", "https://www.bing.com/"), line("203.0.113.10", "/assets/desk.js", status=404),
                 line("203.0.113.11", "/", "https://www.bing.com/"), line("203.0.113.11", "/assets/desk.js", stamp="01/Dec/2026:12:00:00 +0000")]
        # An outside page that only calls the API is still a referring page.
        api = [line("203.0.113.12", "/api/v1/stats", "https://example.org/dashboard")]
        doc = summary(farm + reader + other + api)
        self.assertEqual(doc["search"], {"google": {"hits": 1, "visitors": 1}})
        self.assertEqual(doc["counted"]["searchNotDrawn"], 62)
        self.assertEqual([row["host"] for row in doc["referrers"]], ["example.org"])

    def test_crawlers_failed_requests_and_other_methods_are_not_visits(self):
        doc = summary([
            line("203.0.113.1", "/", "https://example.org/a", agent="Mozilla/5.0 (compatible; AhrefsBot/7.0)"),
            line("203.0.113.2", "/", "https://example.org/b", agent="python-requests/2.32"),
            line("203.0.113.3", "/gone", "https://example.org/c", status=404),
            line("203.0.113.4", "/api/v1/check", "https://example.org/d", method="POST"),
            line("203.0.113.5", "/api/v1/check", "https://example.org/e", method="OPTIONS", status=204),
            line("203.0.113.6", "/", "https://example.org/f", status=304),
            line("203.0.113.7", "/go/x", "https://example.org/g", status=302),
            line("203.0.113.8", "/", "http://example.org/h", status=301),
            line("203.0.113.9", "/x402/price", "https://example.org/i", status=402),
        ])
        self.assertEqual([row["from"] for row in doc["referrers"]],
                         ["https://example.org/f", "https://example.org/g", "https://example.org/i"])

    def test_addresses_reverse_names_and_non_web_referers_are_not_sites(self):
        doc = summary([
            line("203.0.113.1", "/", "http://203.0.113.200/"),
            line("203.0.113.2", "/", "https://cpc123-abcd4-2-0-cust99.4-3.cable.virginm.net/"),
            line("203.0.113.3", "/", "android-app://com.google.android.gm/"),
            line("203.0.113.4", "/", "https://localhost/"),
            line("203.0.113.5", "/", "binance.com"),
            line("203.0.113.6", "/", "https://gitwal.com/modelcontextprotocol/ext-server-card"),
        ])
        self.assertEqual([row["host"] for row in doc["referrers"]], ["gitwal.com"])

    def test_the_day_is_a_utc_day_whatever_zone_the_log_is_written_in(self):
        doc = summary([
            line("203.0.113.1", "/", "https://a.example.org/", stamp="01/Dec/2026:18:59:59 -0500"),   # 23:59:59 on 12-01
            line("203.0.113.2", "/", "https://b.example.org/", stamp="01/Dec/2026:19:00:00 -0500"),   # 00:00:00 on 12-02
            line("203.0.113.3", "/", "https://c.example.org/", stamp="02/Dec/2026:18:59:59 -0500"),   # 23:59:59 on 12-02
            line("203.0.113.4", "/", "https://d.example.org/", stamp="02/Dec/2026:19:00:00 -0500"),   # 00:00:00 on 12-03
        ])
        self.assertEqual([row["host"] for row in doc["referrers"]], ["b.example.org", "c.example.org"])
        self.assertEqual(doc["counted"]["requests"], 2)
        # A zone that is not a whole hour off, and a stamp that is not one.
        self.assertEqual(r.utc_day("02/Dec/2026:05:29:59 +0530"), "2026-12-01")
        self.assertEqual(r.utc_day("02/Dec/2026:05:30:00 +0530"), "2026-12-02")
        self.assertEqual(r.utc_day("02/Dec/2026:23:59:59 +0000"), "2026-12-02")
        self.assertIsNone(r.utc_day("yesterday"))
        self.assertIsNone(r.utc_day("32/Dec/2026:05:30:00 +0000"))

    def test_a_redacted_log_format_and_broken_lines_are_read_or_skipped(self):
        redacted = ('203.0.113.1 - - [02/Dec/2026:10:00:00 +0000] "GET /blog/x/ HTTP/2.0" 200 9 '
                    '"https://nextfuture.io.vn/go/abc" "' + BROWSER + '"\n')
        doc = summary([redacted, "garbage\n", '203.0.113.2 - - [02/Dec/2026:10:00:00 +0000] "\\x16\\x03" 400 0 "-" "-"\n', ""])
        self.assertEqual([row["host"] for row in doc["referrers"]], ["nextfuture.io.vn"])

    def test_the_rows_are_ordered_by_hits_and_capped(self):
        lines = [line("203.0.113.1", "/", f"https://s{n:03}.example.org/") for n in range(r.MAX_ROWS + 20)]
        lines += [line("203.0.113.2", "/", "https://s150.example.org/")]
        doc = summary(lines)
        self.assertEqual(len(doc["referrers"]), r.MAX_ROWS)
        self.assertEqual(doc["referrers"][0], {"from": "https://s150.example.org/", "host": "s150.example.org", "to": "/", "hits": 2})
        self.assertEqual(doc["counted"]["referringPages"], r.MAX_ROWS + 20)

    def test_the_command_reads_rotated_logs_and_writes_the_summary(self):
        with tempfile.TemporaryDirectory() as folder:
            logs, out = Path(folder) / "nginx", Path(folder) / "out" / "referrers.json"
            logs.mkdir()
            (logs / "access.log").write_text(line("203.0.113.1", "/", "https://new.example.org/", stamp="03/Dec/2026:00:00:01 +0000"))
            (logs / "access.log.1").write_text(line("203.0.113.1", "/", "https://one.example.org/"))
            with gzip.open(logs / "access.log.2.gz", "wt") as stream:
                stream.write(line("203.0.113.1", "/", "https://two.example.org/", stamp="02/Dec/2026:00:00:00 +0000"))
            code = r.main(["--logs", str(logs), "--site", "histor.modelmarket.dev", "--out", str(out), "--day", DAY])
            self.assertEqual(code, 0)
            doc = json.loads(out.read_text())
            self.assertEqual((doc["type"], doc["host"], doc["day"]), ("aicom.referrers/v1", "histor.modelmarket.dev", DAY))
            self.assertEqual(sorted(row["host"] for row in doc["referrers"]), ["one.example.org", "two.example.org"])
            self.assertEqual(out.stat().st_mode & 0o777, 0o644)
            self.assertEqual(r.main(["--logs", str(Path(folder) / "none"), "--site", "x", "--out", str(out)]), 1)


SITE = """# comment
server {
    listen 80;
    server_name modelmarket.dev www.modelmarket.dev;
    return 301 https://$host$request_uri;
}
server {
    server_name hub.modelmarket.dev;
    listen 443 ssl;
}
server {
    server_name modelmarket.dev www.modelmarket.dev;
    include snippets/emporion.conf;
    location / { proxy_pass http://127.0.0.1:9083; }
    listen [::]:443 ssl; # managed by Certbot
    listen 443 ssl; # managed by Certbot
}
"""


class NginxInclude(unittest.TestCase):
    def test_the_include_goes_under_the_server_name_of_the_tls_block_that_names_the_site(self):
        new = n.add_include(SITE, "modelmarket.dev")
        added = [i for i, text in enumerate(new.splitlines()) if "aicom-referrers" in text]
        lines = new.splitlines()
        self.assertEqual(len(added), 1)
        self.assertEqual(lines[added[0]], "    " + n.INCLUDE)
        self.assertEqual(lines[added[0] - 2], "    server_name modelmarket.dev www.modelmarket.dev;")
        self.assertEqual(lines[added[0] + 1], "    include snippets/emporion.conf;")
        self.assertEqual(new.replace("    " + n.COMMENT + "\n    " + n.INCLUDE + "\n", ""), SITE)

    def test_a_site_that_has_it_is_left_alone_and_a_site_without_a_tls_block_is_refused(self):
        once = n.add_include(SITE, "modelmarket.dev")
        self.assertEqual(n.add_include(once, "modelmarket.dev"), once)
        self.assertIsNone(n.add_include(SITE, "market.dev"))
        self.assertIsNone(n.add_include(SITE.replace("443", "8443"), "modelmarket.dev"))
        self.assertIn(n.INCLUDE, n.add_include(SITE, "hub.modelmarket.dev").split("listen 443 ssl;\n}")[0].split("hub.modelmarket.dev;")[1])


if __name__ == "__main__":
    unittest.main()
