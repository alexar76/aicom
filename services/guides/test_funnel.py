import re
import unittest
from pathlib import Path

import count
import funnel

HERE = Path(__file__).resolve().parent
LOG = '{ip} - - [17/Dec/2026:{time} +0000] "{method} {target} HTTP/2.0" {status} 0 "-" "{agent}"'
BROWSER = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) Safari/604.1"


def line(target, status=200, method="GET", time="10:00:00", ip="203.0.113.7", agent=BROWSER):
    return LOG.format(ip=ip, time=time, method=method, target=target, status=status, agent=agent)


class FunnelTest(unittest.TestCase):
    def test_plan_handoffs_keep_the_placement_but_never_free_text(self):
        for event, place in (("/services/event?page=france&action=tutu", "esim/france"),
                             ("/services/esim/japan/event?provider=tutu&action=outbound", "japan")):
            for label in ("recommendation", "table", "card", "faq", "invalid"):
                result = funnel.classify("GET", event + "&placement=" + label, "204")
                self.assertEqual(result[-3:], ("tutu", "handoff", place + ("" if label == "invalid" else "." + label)))

    def test_one_channel_list(self):
        # Each page script is deployed on its own, so each keeps a copy of the list.
        for path in ("portal.js", "../japan-esim/app.js", "../../transcription-landing/app.js", "../podcast-catalogue/app.js"):
            copy = re.search(r"""['"](school metis [a-z0-9 -]+)['"]\.split""", (HERE / path).read_text())[1]
            self.assertEqual(set(copy.split()), funnel.CHANNELS, path)
            self.assertEqual(len(copy.split()), len(funnel.CHANNELS), path)
        self.assertEqual(count.PLACEMENTS, funnel.CHANNELS)
        self.assertEqual(funnel.CHANNELS & funnel.STEPS, {"japan-guide", "podcast-quote"})
        steps = set()
        for path in ("build.py", "explore.py", "pilots.py", "portal.py"):
            steps.update(re.findall(r"[?]from=([a-z-]+)", (HERE / path).read_text()))
        # Older links in the logs remain valid after the two placement changes.
        self.assertEqual(steps - {"widget"} | {"travel", "podcast"}, funnel.STEPS)

    def test_pages(self):
        public = {count.PAGE + ("/" + page if page else "") for page in funnel.PAGES if not page.startswith("embed/")}
        self.assertEqual(public, set(count.BASE_ROUTES))
        for route in count.ROUTES:
            event = funnel.classify("GET", route + "?from=youtube", "200")
            self.assertEqual(event[:2], ("youtube", "entry"), route)
            self.assertIn(event[4], ("view", "offer"))
        self.assertIsNone(funnel.classify("GET", "/services/portal.js", "200"))
        self.assertIsNone(funnel.classify("GET", "/services/esim/atlantis", "200"))
        self.assertIsNone(funnel.classify("GET", "/services/audio", "404"))

    def test_pilot_placements_preserve_earlier_channels(self):
        japan = "/services/esim/japan?from=japan-guide"
        request = "/tools/mcp/x402?via=transcription&from=podcast-quote&kind=custom"
        click = "/services/esim/japan/event?from=japan-guide&provider=tutu&action=outbound"
        self.assertEqual(funnel.classify("GET", japan, "200")[:2], ("japan-guide", "japan-guide"))
        self.assertEqual(funnel.classify("GET", click, "204"),
                         ("japan-guide", "japan-guide", "travel", "tutu", "handoff", "japan"))
        self.assertEqual(funnel.classify("POST", request, "200")[:2], ("podcast-quote", "podcast-quote"))
        self.assertEqual(funnel.classify("POST", request + "&ch=youtube", "200"),
                         ("youtube", "podcast-quote", "audio", "speech-is-cheap", "price_request", "custom"))

    def test_japan_widget_placement_through_handoff(self):
        embed = "/services/embed/esim?country=japan&from=widget-not-so-innocents-japan"
        follow = "from=widget&ch=widget-not-so-innocents-japan"
        event = "/services/esim/japan/event?" + follow
        self.assertEqual(funnel.classify("GET", embed, "200"),
                         ("widget-not-so-innocents-japan", "entry", "travel", "-", "view", "embed/esim"))
        self.assertEqual(funnel.classify("GET", "/services/esim/japan?" + follow, "200"),
                         ("widget-not-so-innocents-japan", "nav", "travel", "-", "offer", "esim/japan"))
        self.assertEqual(funnel.classify("GET", "/services/esim/japan?from=widget-not-so-innocents-japan", "200"),
                         ("widget-not-so-innocents-japan", "entry", "travel", "-", "offer", "esim/japan"))
        self.assertEqual(funnel.classify("GET", event + "&action=estimate&provider=-", "204"),
                         ("widget-not-so-innocents-japan", "nav", "travel", "-", "use", "esim/japan"))
        for seller in ("tutu", "atli"):
            self.assertEqual(funnel.classify("GET", event + "&action=outbound&provider=" + seller, "204"),
                             ("widget-not-so-innocents-japan", "nav", "travel", seller, "handoff", "japan"))

    def test_saascity_esim_placement_through_handoffs(self):
        landing = "/services/esim?from=saascity"
        self.assertEqual(funnel.classify("GET", landing, "200"),
                         ("saascity", "entry", "travel", "-", "view", "esim"))
        self.assertEqual(count.placement(landing, "esim"), "saascity")
        for seller in ("tutu", "atli"):
            self.assertEqual(funnel.classify("GET", f"/services/event?page=france&action={seller}&from=saascity", "204"),
                             ("saascity", "-", "travel", seller, "handoff", "esim/france"))
            self.assertEqual(funnel.classify(
                "GET", f"/services/esim/japan/event?from=destinations&ch=saascity&action=outbound&provider={seller}", "204"),
                ("saascity", "destinations", "travel", seller, "handoff", "japan"))

    def test_carrier_pilot_funnel(self):
        landing = "/services/es/freight/carrier-authority-check?from=freight-majana"
        self.assertEqual(funnel.classify("GET", landing, "200"),
                         ("freight-majana", "entry", "freight", "nibiashara", "offer", "freight/carrier-authority-check"))
        prefix = "/services/event?page=carrier-authority-check&from=freight-booker&action="
        for action, seller, stage in (
            ("carrier-request", "nibiashara", "price_request"),
            ("carrier-quoted", "nibiashara", "price_shown"),
            ("carrier-unavailable", "nibiashara", "price_failed"),
            ("carrier-official", "-", "use"),
            ("carrier-command", "nibiashara", "use"),
            ("carrier-payment-instructions", "nibiashara", "handoff"),
        ):
            self.assertEqual(funnel.classify("GET", prefix + action, "204"),
                             ("freight-booker", "-", "freight", seller, stage, "freight/carrier-authority-check"))

    def test_the_podcast_catalogue(self):
        page = funnel.classify("GET", "/services/podcast-catalogue?from=youtube", "200")
        self.assertEqual((page[0], page[2]), ("youtube", "audio"))
        event = "/services/podcast-catalogue/event?from=youtube&action={}&kind={}"
        for action, kind, stage in (("result", "catalogue", "price_shown"), ("outbound", "pricing", "handoff"),
                                    ("share", "card", "use")):
            row = funnel.classify("GET", event.format(action, kind), "204")
            self.assertEqual((row[0], row[3], row[4]), ("youtube", "speech-is-cheap", stage))
        self.assertIsNone(funnel.classify("GET", event.format("result", "other"), "204"))

    def test_a_shared_link_counts_as_share(self):
        # The share button on the transcription page hands out ?from=share (2026-12-19).
        self.assertEqual(funnel.classify("GET", "/services/transcription?from=share", "200")[0], "share")
        shared = funnel.classify("GET", "/services/transcription/event?from=share&action=share&kind=page", "204")
        self.assertEqual((shared[0], shared[4], shared[5]), ("share", "use", "share-page"))

    def test_pinterest_interview_route(self):
        ask = "/tools/mcp/x402?via=transcription&from=interview&kind=custom&ch=pinterest"
        event = "/services/transcription/event?from=interview&action={}&kind={}&ch=pinterest"
        counts = funnel.count([
            line("/services/audio/interview-transcription?from=pinterest"),
            line("/services/transcription?from=interview&ch=pinterest"),
            line(ask, method="POST"),
            line(event.format("quoted", "custom"), 204),
            line(event.format("copy", "request"), 204),
            line(event.format("copy", "curl"), 204),
            line("/services/transcription?from=interview&ch=pinterest", agent="curl/8.5"),
            line("/services/transcription?from=interview&ch=pinterest", ip="198.51.100.1"),
            line("/services/transcription?from=interview&ch=pinterest", time="23:30:00").replace("17/Dec", "15/Dec"),
        ], own={"198.51.100.1"})
        day = ("2026-12-17", "browser", "pinterest")
        sic = ("audio", "speech-is-cheap")
        self.assertEqual({k: n for k, n in counts.items() if k[1] == "browser"}, {
            (*day, "entry", "audio", "-", "view", "audio/interview-transcription"): 1,
            (*day, "interview", *sic, "offer", "transcription"): 1,
            (*day, "interview", *sic, "price_request", "custom"): 1,
            (*day, "interview", *sic, "price_shown", "custom"): 1,
            (*day, "interview", *sic, "handoff", "copy-request"): 1,
            (*day, "interview", *sic, "use", "copy-curl"): 1,
        })
        self.assertEqual(sum(n for k, n in counts.items() if k[1] == "excluded"), 2)
        report = funnel.render(counts)
        self.assertIn("pinterest audio 1 1", report)
        self.assertIn("speech-is-cheap pinterest 1 0 1 0 1", report)
        self.assertNotIn("203.0.113.7", report)
        self.assertEqual(sum(funnel.count([line("/services?from=x")], since="2026-12-18").values()), 0)

    def test_labels(self):
        for query, expected in {
            "from=pinterest": ("pinterest", "entry"),
            "from=interview&ch=pinterest": ("pinterest", "interview"),
            "from=pinterest&ch=pinterest": ("pinterest", "nav"),
            "from=youtube&ch=pinterest": ("pinterest", "nav"),
            "from=interview": ("-", "interview"),
            # Before ch existed the page saw the step label only.
            "from=other": ("-", "-"),
            "from=interview&ch=private": ("-", "interview"),
            "from=interview&ch=pinterest&ch=youtube": ("-", "interview"),
            "from=pinterest&from=youtube": ("-", "-"),
            "": ("-", "-"),
        }.items():
            self.assertEqual(funnel.classify("GET", "/services/transcription?" + query, "200")[:2], expected, query)

    def test_sellers(self):
        def seen(target, status="204", method="GET"):
            event = funnel.classify(method, target, status)
            return event and event[2:]
        japan = "/services/esim/japan/event?from=travel&ch=telegram&provider=atli&action="
        self.assertEqual(seen(japan + "outbound"), ("travel", "atli", "handoff", "japan"))
        self.assertEqual(seen(japan + "ready"), ("travel", "atli", "price_shown", "japan"))
        self.assertEqual(seen(japan + "unavailable"), ("travel", "atli", "price_failed", "japan"))
        self.assertIsNone(seen(japan + "paid"))
        site = "/services/transcription/event?from=interview&ch=pinterest&action=outbound&kind="
        self.assertEqual(funnel.classify("GET", site + "free", "204"),
                         ("pinterest", "interview", "audio", "speech-is-cheap", "handoff", "outbound-free"))
        self.assertEqual(seen(site + "pricing"), ("audio", "speech-is-cheap", "handoff", "outbound-pricing"))
        self.assertIsNone(seen(site + "elsewhere"))
        quote = "/ai-market/v2/external-services/tutu-esim/quote?via=japan&from=travel&ch=telegram&mode="
        self.assertEqual(funnel.classify("GET", quote + "auto", "200"),
                         ("telegram", "travel", "travel", "tutu", "price_request", "auto"))
        self.assertIsNone(seen(quote + "auto", method="POST"))
        self.assertIsNone(seen("/ai-market/v2/external-services/tutu-esim/quote", "200"))
        page = "/services/event?from=youtube&page="
        self.assertEqual(funnel.classify("GET", page + "uk&action=tutu", "204"),
                         ("youtube", "-", "travel", "tutu", "handoff", "esim/uk"))
        self.assertEqual(seen(page + "scan-to-text&action=ocr-quoted"), ("documents", "halowerk", "price_shown", "documents/scan-to-text"))
        self.assertEqual(seen(page + "pdf-info&action=agent402"), ("documents", "agent402", "handoff", "documents/pdf-info"))
        self.assertEqual(seen(page + "web-search&action=tavily"), ("research", "tavily", "handoff", "research/web-search"))
        self.assertEqual(seen(page + "prepaid-budget&action=laso"), ("travel", "laso", "handoff", "travel/prepaid-budget"))
        self.assertEqual(seen(page + "compare-text&action=copy"), ("research", "-", "use", "research/compare-text"))
        self.assertIsNone(seen(page + "uk&action=bought"))
        self.assertIsNone(seen(page + "atlantis&action=tutu"))
        self.assertIsNone(seen("/tools/mcp/x402?via=transcription&kind=custom", "200"))
        self.assertIsNone(seen("/tools/mcp/x402?kind=custom", "200", "POST"))
        # Japan's automatic price requests are kept apart from a visitor's own.
        counts = funnel.count([line(quote + "auto"), line(quote + "refresh"), line(japan + "outbound", 204)])
        self.assertIn("tutu telegram 1 1 0 0 0", funnel.render(counts))
        self.assertIn("atli telegram 0 0 0 0 1", funnel.render(counts))

    def test_a_page_that_was_not_drawn_is_not_a_browser(self):
        page = "/services/transcription?from=interview&ch=pinterest"
        counts = funnel.count([
            # A fetcher with a browser's user agent: the page and nothing else.
            line(page, ip="203.0.113.1"),
            # A browser: the page, then its script.
            line(page, ip="203.0.113.2"), line("/services/transcription/app.js", ip="203.0.113.2"),
            # A browser with the script in its cache: the event shows the page ran.
            line(page, ip="203.0.113.3"),
            line("/services/transcription/event?from=interview&action=play&kind=sample&ch=pinterest", 204, ip="203.0.113.3"),
            # The script on another day, a missing script and another address do not count.
            line(page, ip="203.0.113.4"), line("/services/portal.js", ip="203.0.113.4").replace("17/Dec", "16/Dec"),
            line(page, ip="203.0.113.5"), line("/services/nothing.js", 404, ip="203.0.113.5"),
            line("/services/portal.js", ip="203.0.113.6"),
        ], since="2026-12-17")
        views = {k[1]: n for k, n in counts.items() if k[6] == "offer"}
        self.assertEqual(views, {"browser": 2, "no-script": 3})
        report = funnel.render(counts)
        self.assertIn("pinterest audio 0 2", report)
        self.assertIn("page views left out of the totals: no-script 3, sweep 0, excluded 0", report)
        self.assertEqual(funnel.summary(counts, "2026-12-17"), {
            "type": "aicom.portal-funnel/v1", "day": "2026-12-17",
            "views": [{"channel": "pinterest", "area": "audio", "view": 0, "offer": 2}],
            "sellers": [], "videoEntries": [],
            "toolUses": [{"channel": "pinterest", "tool": "play-sample", "actions": 1}],
            "noScriptViews": 3, "sweepViews": 0, "excludedViews": 0})
        # A crawler that runs scripts keeps the first link's label on every page it opens.
        pages = [p for p in funnel.PAGES if p][:funnel.SWEEP]
        crawl = [line("/services/portal.js", ip="203.0.113.8")] + [line("/services/" + p + "?from=bluesky&ch=bluesky", ip="203.0.113.8") for p in pages]
        counts = funnel.count(crawl + [line("/services/esim?from=bluesky", ip="203.0.113.9"), line("/services/portal.js", ip="203.0.113.9")])
        self.assertEqual(sum(n for k, n in counts.items() if k[1] == "sweep"), funnel.SWEEP)
        self.assertEqual(funnel.summary(counts, "2026-12-17")["views"], [{"channel": "bluesky", "area": "travel", "view": 1, "offer": 0}])
        self.assertEqual(sum(n for k, n in funnel.count(crawl[:-1]).items() if k[1] == "browser"), funnel.SWEEP - 1)

    def test_youtube_entry_breakdown_keeps_normal_totals(self):
        japan = "/services/esim/japan?from=japan-guide&ch=youtube&utm_content=japan-activation"
        korea = "/services/esim/south-korea?from=youtube&utm_content=korea-data"
        rows = [line("/services/portal.js"), line(japan), line(korea),
                line(korea.replace("south-korea", "france")),
                line(korea + "&utm_content=korea-data"),
                line(japan.replace("ch=youtube", "ch=bluesky")),
                line(japan, agent="Mozilla/5.0 HeadlessChrome"), line(korea, ip="203.0.113.8")]
        doc = funnel.summary(funnel.count(rows), "2026-12-17")
        self.assertEqual(doc["videoEntries"], [{"video": "japan-activation", "views": 1},
                                                {"video": "korea-data", "views": 1}])
        self.assertEqual(sum(row["offer"] for row in doc["views"]), 5)

    def test_explicit_calculator_actions(self):
        rows = [line("/services/esim/japan?from=kaggle"), line("/services/esim/japan/app.js"),
                line("/services/esim/japan/event?from=kaggle&action=estimate&provider=-", 204),
                line("/services/event?page=travel&from=kaggle&action=estimate", 204),
                line("/services/podcast-catalogue/event?from=other&ch=kaggle&action=episode&kind=quote", 204)]
        doc = funnel.summary(funnel.count(rows), "2026-12-17")
        self.assertEqual(doc["toolUses"], [
            {"channel":"kaggle","tool":"catalogue-episode","actions":1},
            {"channel":"kaggle","tool":"esim/japan","actions":1},
            {"channel":"kaggle","tool":"travel","actions":1}])
        self.assertEqual(doc["sellers"], [])

    def test_the_daily_summary_file(self):
        import json, tempfile
        from datetime import datetime, timedelta, timezone
        day = datetime.now(timezone.utc) - timedelta(days=1)
        stamp = day.strftime("%d/%b/%Y")
        quote = "/ai-market/v2/external-services/tutu-esim/quote?via=japan&from=travel&ch=telegram&mode=refresh"
        with tempfile.TemporaryDirectory() as folder:
            log = Path(folder) / "access.log"
            log.write_text("\n".join(x.replace("17/Dec/2026", stamp) for x in (
                line("/services/esim/japan?from=travel&ch=telegram"), line(quote),
                line("/services/esim/japan/event?from=travel&ch=telegram&provider=tutu&action=outbound", 204),
                line("/services/esim/japan?from=travel&ch=telegram", ip="198.51.100.9"))) + "\n")
            own = Path(folder) / "own.env"
            own.write_text('AICOM_OWN_IPS="198.51.100.9"\n')
            out = Path(folder) / "funnel.json"
            funnel.main(["--yesterday", "--json", str(out), "--logs", folder, "--own", str(own)])
            doc = json.loads(out.read_text())
        self.assertEqual(doc["day"], day.date().isoformat())
        self.assertEqual(doc["views"], [{"channel": "telegram", "area": "travel", "view": 0, "offer": 1}])
        self.assertEqual(doc["sellers"], [{"seller": "tutu", "channel": "telegram", "asked": 1, "auto": 0, "shown": 0,
                                           "failed": 0, "handoff": 1}])
        self.assertEqual((doc["noScriptViews"], doc["sweepViews"], doc["excludedViews"]), (0, 0, 1))
        self.assertNotIn("198.51.100.9", json.dumps(doc))


if __name__ == "__main__":
    unittest.main()
