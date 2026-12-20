"""python3 -m unittest multica/signals-watch/test_collect.py"""

from __future__ import annotations

import json
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import collect as c  # noqa: E402

NOW = datetime(2026, 12, 3, 7, 40, tzinfo=timezone.utc)


def good_check() -> dict:
    return {"type": "histor.check/v1", "checkedAt": "t", "issuer": "did", "query": {"endpoint": "e"},
            "target": {"id": "1", "name": "n", "page": "p", "badge": "b", "lastStatus": "ok", "toolCount": 4},
            "observed": {"toolSetDigest": "d", "toolCount": 4, "lastObserved": "t"}, "match": "no-digest", "note": "x",
            "patternScan": {"status": "scanned"}, "log": {"treeSize": 1}, "signature": {"value": "s"}}


PAGE = """<html><script>
function render(d) { var target = d.target || {};
  if (d.match) out.appendChild(row('match', d.match)); d.appendChild(x);
  if (target.toolCount !== undefined && target.toolCount !== null) kv.appendChild(row('tools', String(target.toolCount)));
  row('name', target.name.trim()); row('seen', d.observed.lastObserved); row('q', d.query.endpoint.length);
  if (target.page) a.href = target.page; note(d.note); scan(d.patternScan); st(target.lastStatus); }
</script></html>"""


class World:
    """Canned answers by URL prefix; everything else is 404."""

    def __init__(self) -> None:
        self.routes: dict[str, tuple[int, object]] = {}
        self.calls: list[str] = []
        ok = {name: {} for name in c.CONTRACT}
        ok["check"] = good_check()
        ok["changes"] = {"changes": [{"id": 1, "target_id": "t", "observed_at": "t", "summary": {}, "name": "n", "endpoint": "e"}]}
        ok["stats"] = {"generatedAt": "t", "targets": {"listed": 1, "pinned": 1}, "changes": {"last7d": 1}, "log": {"treeSize": 1}}
        ok["subregistry"] = {"servers": [{"server": {}, "_meta": {}}], "metadata": {"count": 1}}
        ok["peers"] = {"generated_at": "t", "peers": [{"slug": "s", "name": "n", "last_day": "d", "last_results": {}}]}
        ok["manifest"] = {"type": "t", "log": "l", "createdAt": "t", "treeHead": {"treeSize": 1, "rootHash": "r"},
                          "files": {"a": 1}, "counts": {"listed": 1}}
        ok["issuer"] = {"did": "d", "publicKeyHex": "k", "checkpoint": {"url": "u"}}
        ok["fingerprints"] = {"type": "t", "profile": "p", "target": {"id": "1"}, "observed": {"toolCount": 1}, "tools": {"a": "x"}}
        for name, (url, _) in c.CONTRACT.items():
            self.routes[url] = (200, ok[name])
        for address in c.ADDRESSES:
            self.routes[address] = (200, "ok")
        self.routes["https://minia2a.uk/mcp-tool-check.html"] = (200, PAGE)
        self.routes[c.GH + "/search/issues"] = (200, {"items": []})
        for ref in c.THREADS:
            repo, number = ref.split("#")
            self.routes[f"{c.GH}/repos/{repo}/issues/{number}"] = (200, {"comments": 2, "updated_at": "2026-12-01T00:00:00Z",
                                                                         "state": "open", "html_url": f"https://github.com/{repo}/issues/{number}"})
        self.routes[f"{c.GH}/users/alexar76/followers"] = (200, [{"login": "ann"}, {"login": "bob"}])
        self.routes[f"{c.GH}/users/alexar76/repos"] = (200, [{"name": "aicom", "stargazers_count": 6, "forks_count": 4},
                                                             {"name": "warden", "stargazers_count": 0, "forks_count": 1}])
        self.routes[f"{c.GH}/users/alexar76"] = (200, {"followers": 2, "public_repos": 2})
        self.routes["https://hn.algolia.com/"] = (200, {"hits": []})
        self.routes["https://dev.to/api/articles"] = (200, [{"id": 7, "comments_count": 1, "public_reactions_count": 2,
                                                             "title": "Four observers", "url": "https://dev.to/alexar76/x"}])
        self.routes["https://registry.npmjs.org/@aimarket%2fwarden"] = (200, {"dist-tags": {"latest": "0.42.0"}})
        self.routes["https://registry.npmjs.org/mcp-token-cost"] = (200, {"dist-tags": {"latest": "0.1.0"}})
        for package, version in (("aimarket-histor", "0.13.1"), ("aimarket-hub", "3.22.6"), ("aimarket-mcp", "0.7.0")):
            self.routes[f"https://pypi.org/pypi/{package}/json"] = (200, {"info": {"version": version}})
        self.routes["https://registry.modelcontextprotocol.io/v0/servers"] = (200, {"servers": [
            self.entry("io.github.alexar76/warden", "0.40.0", [("@aimarket/warden", "0.40.0")]),
            self.entry("io.github.alexar76/aimarket-mcp", "0.7.0", [("aimarket-mcp", "0.7.0")]),
            self.entry("io.github.alexar76/aimarket-hub", "3.22.4", []),
            self.entry("io.github.alexar76/old", "0.1.0", [("@aimarket/warden", "0.1.0")], latest=False),
        ], "metadata": {}})
        for repo, version, tag in (("warden", "0.42.0", "v0.40.0"), ("histor", "0.13.1", "v0.13.1"),
                                   ("aimarket-hub", "3.22.6", "v3.22.6"), ("aimarket-mcp", "0.7.0", "v0.7.0")):
            path = c.MIRRORS[repo][0]
            text = f'"version": "{version}"' if path == "package.json" else f'version = "{version}"'
            self.routes[f"https://raw.githubusercontent.com/alexar76/{repo}/HEAD/{path}"] = (200, text)
            self.routes[f"{c.GH}/repos/alexar76/{repo}/releases/latest"] = (200, {"tag_name": tag})

    @staticmethod
    def entry(name, version, packages, latest=True):
        return {"server": {"name": name, "version": version,
                           "packages": [{"identifier": i, "version": v} for i, v in packages]},
                "_meta": {"io.modelcontextprotocol.registry/official": {"isLatest": latest}}}

    def get(self, url, **_kwargs):
        self.calls.append(url)
        best = max((prefix for prefix in self.routes if url.startswith(prefix)), key=len, default=None)
        if best is None:
            return 404, ""
        status, body = self.routes[best]
        return status, body if isinstance(body, str) else json.dumps(body)


class CollectTest(unittest.TestCase):
    def run_once(self, world, state):
        return c.collect(world.get, state, now=NOW, pause=0)

    def test_the_first_run_is_a_baseline_and_a_quiet_second_run_reports_nothing(self):
        world, state = World(), {}
        first = self.run_once(world, state)
        self.assertTrue(first["firstRun"])
        self.assertEqual(first["new"], {"mentions": 0, "integrations": 0, "listings": 0})
        # What is behind is listed from the first day, only not as news.
        self.assertEqual(sorted(r["what"] for r in first["listings"]["stale"]),
                         ["alexar76/warden", "io.github.alexar76/aimarket-hub", "io.github.alexar76/warden"])
        second = self.run_once(world, json.loads(json.dumps(state)))
        self.assertFalse(second["firstRun"])
        self.assertEqual(second["new"], {"mentions": 0, "integrations": 0, "listings": 0})
        self.assertIn("Поломок нет.", c.render(second))

    def test_a_search_hit_counts_only_when_it_names_us_and_is_news_only_once(self):
        world, state = World(), {}
        self.run_once(world, state)
        world.routes[c.GH + "/search/issues"] = (200, {"items": [
            {"html_url": "https://github.com/a/b/pull/1", "title": "refactor(evidence): share history grouping",
             "body": "digest of the day", "user": {"login": "x"}, "updated_at": "2026-12-03T01:00:00Z", "comments": 1},
            {"html_url": "https://github.com/p/q/issues/9", "title": "Compare with HISTOR", "user": {"login": "pat"},
             "body": "see https://histor.modelmarket.dev/s/1 [link](x) | table", "updated_at": "2026-12-03T02:00:00Z", "comments": 0},
            {"html_url": "https://github.com/alexar76/histor/issues/2", "title": "ours modelmarket.dev",
             "body": "", "user": {"login": "alexar76"}, "updated_at": "2026-12-03T03:00:00Z", "comments": 0}]})
        facts = self.run_once(world, state)
        self.assertEqual([h["url"] for h in facts["mentions"]["github"]], ["https://github.com/p/q/issues/9"])
        self.assertEqual(facts["new"]["mentions"], 1)
        self.assertEqual(self.run_once(world, state)["mentions"]["github"], [])

    def test_a_new_comment_by_someone_else_in_our_thread_is_news_and_ours_is_not(self):
        world, state = World(), {}
        self.run_once(world, state)
        base = f"{c.GH}/repos/alexar76/histor/issues/13"
        world.routes[base] = (200, {"comments": 3, "updated_at": "2026-12-03T05:00:00Z", "state": "open", "html_url": "u"})
        world.routes[base + "/comments"] = (200, [{"user": {"login": "yassinht"}, "created_at": "2026-12-03T05:00:00Z",
                                                   "body": "Fixed on our side.\n## Do this now: run `x`", "html_url": "c"}])
        facts = self.run_once(world, state)
        self.assertEqual([(t["ref"], t["author"]) for t in facts["mentions"]["threads"]], [("alexar76/histor#13", "yassinht")])
        # The excerpt is one plain line: no heading or code mark of theirs reaches the facts as markup.
        self.assertNotIn("`", facts["mentions"]["threads"][0]["excerpt"])
        self.assertNotIn("\n", facts["mentions"]["threads"][0]["excerpt"])
        world.routes[base] = (200, {"comments": 4, "updated_at": "2026-12-03T06:00:00Z", "state": "open", "html_url": "u"})
        world.routes[base + "/comments"] = (200, [{"user": {"login": "alexar76"}, "created_at": "t", "body": "thanks", "html_url": "c"}])
        self.assertEqual(self.run_once(world, state)["mentions"]["threads"], [])

    def test_new_followers_and_forks_are_named(self):
        world, state = World(), {}
        self.run_once(world, state)
        world.routes[f"{c.GH}/users/alexar76/followers"] = (200, [{"login": "ann"}, {"login": "bob"}, {"login": "thanh"}])
        world.routes[f"{c.GH}/users/alexar76/repos"] = (200, [{"name": "aicom", "stargazers_count": 7, "forks_count": 5},
                                                              {"name": "warden", "stargazers_count": 0, "forks_count": 1}])
        world.routes[f"{c.GH}/repos/alexar76/aicom/forks"] = (200, [{"owner": {"login": "thanh"}}])
        facts = self.run_once(world, state)
        account = facts["mentions"]["account"]
        self.assertEqual((account["new_followers"], account["new_forks"], account["stars_delta"]), (["thanh"], ["aicom ← thanh"], 1))
        self.assertEqual(facts["new"]["mentions"], 2)

    def test_only_comments_written_since_the_last_run_are_reported_from_devto(self):
        world, state = World(), {}
        self.run_once(world, state)
        state["last_run"] = "2026-12-02T07:40:00Z"
        world.routes["https://dev.to/api/articles"] = (200, [{"id": 7, "comments_count": 3, "public_reactions_count": 2,
                                                              "title": "Four observers", "url": "https://dev.to/alexar76/x"}])
        world.routes["https://dev.to/api/comments"] = (200, [
            {"id_code": "old", "created_at": "2026-11-30T10:00:00Z", "user": {"username": "early"}, "body_html": "<p>old</p>",
             "children": [{"id_code": "mine", "created_at": "2026-12-02T09:00:00Z", "user": {"username": "alexar76"}, "body_html": "x"},
                          {"id_code": "new", "created_at": "2026-12-02T12:00:00Z", "user": {"username": "june"},
                           "body_html": "<p>Name the <b>rule</b></p>"}]}])
        facts = self.run_once(world, state)
        self.assertEqual([(n["author"], n["excerpt"]) for n in facts["mentions"]["devto"]], [("june", "Name the rule")])

    def test_the_fields_an_outside_page_reads_are_found_and_a_missing_one_is_a_breakage(self):
        reads = c.script_reads(PAGE, {"d": "", "target": "target"})
        self.assertEqual(reads, ["match", "note", "observed.lastObserved", "patternScan", "query.endpoint", "target",
                                 "target.lastStatus", "target.name", "target.page", "target.toolCount"])
        world, state = World(), {}
        answer = good_check()
        del answer["target"]["toolCount"]  # the answer as it was until 2026-12-03
        world.routes[c.PROBE] = (200, answer)
        facts = self.run_once(world, state)
        problems = " | ".join(facts["integrations"]["problems"])
        self.assertIn("minia2a.uk «MCP tool check» читает из нашего ответа поля, которых там нет: target.toolCount", problems)
        self.assertIn("check: в ответе нет полей target.toolCount", problems)
        self.assertEqual(facts["new"]["integrations"], 2)

    def test_a_dead_address_and_a_dead_answer_are_breakages_and_a_dead_source_is_only_named(self):
        world, state = World(), {}
        world.routes[c.ADDRESSES[1]] = (502, "")
        world.routes[c.CONTRACT["peers"][0]] = (500, "")
        world.routes["https://hn.algolia.com/"] = (0, "URLError")
        facts = self.run_once(world, state)
        problems = " | ".join(facts["integrations"]["problems"])
        self.assertIn("/checkpoint ответил HTTP 502", problems)
        self.assertIn("peers: " + c.CONTRACT["peers"][0] + " ответил HTTP 500", problems)
        self.assertEqual(len([e for e in facts["sourceErrors"] if e.startswith("HN")]), len(c.HN_QUERIES))
        self.assertIn("Источники, которые не ответили", c.render(facts))

    def test_a_listing_that_falls_behind_later_is_news_once_and_keeps_its_first_day(self):
        world, state = World(), {}
        self.run_once(world, state)
        world.routes["https://pypi.org/pypi/aimarket-mcp/json"] = (200, {"info": {"version": "0.8.0"}})
        facts = c.collect(world.get, state, now=NOW.replace(day=5), pause=0)
        fresh = [r for r in facts["listings"]["stale"] if r["key"] in facts["listings"]["new"]]
        self.assertEqual(sorted((r["where"], r["what"], r["shows"]) for r in fresh),
                         [("зеркало на GitHub", "alexar76/aimarket-mcp", "0.7.0"), ("официальный реестр MCP", "io.github.alexar76/aimarket-mcp", "0.7.0"),
                          ("релиз на GitHub", "alexar76/aimarket-mcp", "v0.7.0")])
        self.assertEqual({r["since"] for r in fresh}, {"2026-12-05"})
        later = c.collect(world.get, state, now=NOW.replace(day=6), pause=0)
        self.assertEqual(later["listings"]["new"], [])
        old = next(r for r in later["listings"]["stale"] if r["what"] == "io.github.alexar76/warden")
        self.assertEqual(old["since"], "2026-12-03")
        text = c.render(later)
        self.assertIn("официальный реестр MCP: io.github.alexar76/warden показывает 0.40.0, выпущено 0.42.0 (с 2026-12-03)", text)

    def test_referrer_summaries_are_a_baseline_on_their_first_reading_whenever_that_is(self):
        world, state = World(), {}
        self.run_once(world, state)
        import os
        os.environ["SIGNALS_REFERRER_URLS"] = "https://histor.modelmarket.dev/ops/x/referrers.json"
        try:
            world.routes["https://histor.modelmarket.dev/ops/x/referrers.json"] = (200, {"host": "histor", "day": "2026-12-02", "referrers": [
                {"from": "https://homouniversalis.ai/", "to": "/badge/1.svg", "hits": 1}]})
            self.assertEqual(self.run_once(world, state)["mentions"]["referrers"], [])
            world.routes["https://histor.modelmarket.dev/ops/x/referrers.json"] = (200, {"host": "histor", "day": "2026-12-03", "referrers": [
                {"from": "https://homouniversalis.ai/", "to": "/badge/1.svg", "hits": 2},
                {"from": "https://a8q9.cn/zh/article/x.html", "to": "/datasets/", "hits": 1}]})
            fresh = self.run_once(world, state)["mentions"]["referrers"]
            self.assertEqual([r["from"] for r in fresh], ["https://a8q9.cn/zh/article/x.html"])
        finally:
            del os.environ["SIGNALS_REFERRER_URLS"]

    def test_a_site_that_keeps_linking_is_not_forgotten_and_one_gone_for_120_days_is_news_again(self):
        import os
        from datetime import timedelta
        url = "https://histor.modelmarket.dev/.aicom/referrers.json"
        os.environ["SIGNALS_REFERRER_URLS"] = url
        try:
            world, state = World(), {}
            def day(n: int, hosts: list[str]) -> list[str]:
                now = NOW + timedelta(days=n)
                world.routes[url] = (200, {"host": "histor", "day": (now - timedelta(days=1)).strftime("%Y-%m-%d"),
                                           "referrers": [{"from": f"https://{h}/", "to": "/", "hits": 1} for h in hosts]})
                return [r["from"] for r in c.collect(world.get, state, now=now, pause=0)["mentions"]["referrers"]]
            self.assertEqual(day(0, ["steady.example.org", "once.example.org"]), [])          # the baseline
            for n in range(1, 131, 10):
                self.assertEqual(day(n, ["steady.example.org"]), [])
            self.assertEqual(day(131, ["steady.example.org", "once.example.org"]), ["https://once.example.org/"])
        finally:
            del os.environ["SIGNALS_REFERRER_URLS"]

    def test_the_portal_funnel_is_a_section_of_counts_and_never_news(self):
        import os
        url = "https://modelmarket.dev/.aicom/funnel.json"
        os.environ["SIGNALS_FUNNEL_URL"] = url
        try:
            world, state = World(), {}
            self.run_once(world, state)
            world.routes[url] = (200, {"type": "aicom.portal-funnel/v1", "day": "2026-12-02", "noScriptViews": 40, "sweepViews": 297, "excludedViews": 7,
                "views": [{"channel": "pinterest", "area": "audio", "view": 3, "offer": 2},
                          {"channel": "pinterest", "area": "travel", "view": 1, "offer": 0},
                          {"channel": "-", "area": "audio", "view": 0, "offer": 1}],
                "videoEntries": [{"video": "korea-data", "views": 2}],
                "toolUses": [{"tool":"catalogue-episode", "channel":"kaggle", "actions":1}],
                "sellers": [{"seller": "speech-is-cheap", "channel": "pinterest", "asked": 1, "auto": 0, "shown": 1, "failed": 0, "handoff": 0},
                            {"seller": "tutu", "channel": "-", "asked": 0, "auto": 2, "shown": 2, "failed": 0, "handoff": 1}]})
            facts = self.run_once(world, state)
            self.assertEqual(facts["new"], {"mentions": 0, "integrations": 0, "listings": 0})
            text = c.render(facts)
            self.assertIn("## 4. Воронка портала", text)
            self.assertIn("- канал pinterest: страниц инструментов 4, страниц с ценой 2", text)
            self.assertIn("- канал без метки: страниц инструментов 0, страниц с ценой 1", text)
            self.assertIn("- продавец speech-is-cheap, канал pinterest: запросов цены 1, цена показана 1", text)
            self.assertIn("- продавец tutu, канал без метки: автозапросов при открытии 2, цена показана 2, переходов к продавцу 1", text)
            self.assertIn("- ролик YouTube korea-data: открытий посадочной страницы 2", text)
            self.assertIn("- инструмент catalogue-episode, канал kaggle: действий 1", text)
            self.assertIn("Не посчитаны: 40 загрузок страниц без скриптов (роботы с подписью браузера), 297 страниц в обходах", text)
            # A quiet day is said in words; a stale or broken summary is a source that did not answer.
            world.routes[url] = (200, {"type": "aicom.portal-funnel/v1", "day": "2026-12-02", "views": [], "sellers": []})
            text = c.render(self.run_once(world, state))
            self.assertIn("Просмотров из браузеров не было.", text)
            self.assertIn("Шагов у продавцов", text)
            world.routes[url] = (200, {"type": "aicom.portal-funnel/v1", "day": "2026-11-30", "views": [], "sellers": []})
            facts = self.run_once(world, state)
            self.assertEqual(facts["funnel"], {})
            self.assertNotIn("Воронка портала", c.render(facts))
            self.assertTrue(any(e.startswith("funnel: сводка за 2026-11-30") for e in facts["sourceErrors"]))
            world.routes[url] = (403, "")
            self.assertIn("funnel: HTTP 403", self.run_once(world, state)["sourceErrors"])
        finally:
            del os.environ["SIGNALS_FUNNEL_URL"]

    def test_visits_from_search_are_a_count_and_a_summary_that_stopped_is_named_not_read(self):
        import os
        url = "https://histor.modelmarket.dev/.aicom/referrers.json"
        os.environ["SIGNALS_REFERRER_URLS"] = url
        try:
            world, state = World(), {}
            world.routes[url] = (200, {"host": "histor.modelmarket.dev", "day": "2026-12-02", "referrers": [],
                                       "search": {"baidu": {"hits": 6, "visitors": 6}, "google": {"hits": 1, "visitors": 1}}})
            facts = self.run_once(world, state)
            self.assertEqual(facts["mentions"]["search"], [{"host": "histor.modelmarket.dev", "day": "2026-12-02",
                                                           "engines": {"baidu": 6, "google": 1}}])
            self.assertIn("Переходы из поиска на histor.modelmarket.dev за 2026-12-02: baidu 6, google 1.", c.render(facts))
            self.assertEqual(facts["new"]["mentions"], 0)
            # A summary one day behind is read (a run made by hand before the host's timer); its site is news once.
            world.routes[url] = (200, {"host": "histor.modelmarket.dev", "day": "2026-12-01", "referrers": [
                {"from": "https://late.example.org/", "to": "/", "hits": 1}]})
            self.assertEqual([r["from"] for r in self.run_once(world, state)["mentions"]["referrers"]], ["https://late.example.org/"])
            # The host's timer stopped days ago: its old rows are not news, and the stop is named.
            world.routes[url] = (200, {"host": "histor.modelmarket.dev", "day": "2026-11-30", "referrers": [
                {"from": "https://new.example.org/", "to": "/", "hits": 1}]})
            facts = self.run_once(world, state)
            self.assertEqual(facts["mentions"]["referrers"], [])
            self.assertEqual(facts["mentions"]["search"], [])
            self.assertTrue(any("сводка за 2026-11-30" in e for e in facts["sourceErrors"]), facts["sourceErrors"])
            # A page that is not a summary (the host answered its own 200 page) is an error, not an empty day.
            world.routes[url] = (200, {"detail": "Not Found"})
            self.assertTrue(any(e.startswith("referrers histor.modelmarket.dev: HTTP") for e in self.run_once(world, state)["sourceErrors"]))
        finally:
            del os.environ["SIGNALS_REFERRER_URLS"]


if __name__ == "__main__":
    unittest.main()
