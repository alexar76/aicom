"""Pages rendered whole on the server (histor.pages): who declares their tool sets, one page per publisher
namespace, the week in numbers, and the structured data of a server page."""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient

from histor import pages
from histor.app import create_app
from tests.conftest import make_target, tool

TOOLS = [tool("convert", "Convert a value between units."), tool("list_units", "List the units.")]


def _statement(state: str, contract: str | None, version: str = "1.4.0") -> str:
    return json.dumps({"state": state, "checkedAt": "2026-11-24T12:00:00Z", "inForce": {
        "format": "addon-declaration/0.2", "version": version, "issuedAt": "2026-11-24T09:00:00Z",
        "key": {"method": "http", "domain": "units.example", "alg": "ed25519"},
        "toolSetDigest": {"contract": contract, "extras": "sha256-x"}}})


@pytest.fixture
def site(world):
    """Three publishers in week 2026-W48: one signs and agrees, one signs something else, one declares unsigned."""
    world["clock"].advance(days=84, hours=10)          # 2026-11-24, a Tuesday
    served = {"/units": TOOLS, "/rates": TOOLS, "/other": [tool("drop", "Drop it.")], "/plain": TOOLS, "/solo": TOOLS,
              "/sneaky": TOOLS}
    world["mcp"].tools.update(served)
    targets = {
        "units": make_target("io.example/units", "/units"), "rates": make_target("io.example/rates", "/rates"),
        "other": make_target("com.other/thing", "/other"), "plain": make_target("dev.plain/a_b", "/plain"),
        "solo": make_target("org.solo/one", "/solo"),
        # A name that only a LIKE wildcard would match: "dev.plain" must not take "devXplain/…".
        "sneaky": make_target("devXplain/sneaky", "/sneaky"),
    }
    world["targets"] += list(targets.values())
    s = world["services"]
    s.crawler.run()
    world["clock"].advance(hours=2)
    world["mcp"].tools["/rates"] = [*TOOLS, tool("rates", "Exchange rates.")]      # one change, no version moving
    s.crawler.run()
    digest = {name: s.store.target(t.id)["current_toolset"] for name, t in targets.items()}
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        for name, contract, state in (("units", digest["units"], "verified"), ("other", "sha256-not-what-is-served", "verified"),
                                      ("rates", digest["rates"], "signature_invalid")):
            tx.execute("INSERT INTO declaration_urls(target_id, url, first_seen, last_fetched, last_ok, pointer, statement) "
                       "VALUES(?, ?, ?, ?, ?, ?, ?)",
                       (targets[name].id, f"https://{name}.example/.well-known/addon-declaration/x.json", now, now, now,
                        json.dumps({"hash": "sha256:" + "1" * 64}), _statement(state, contract)))
        for name, toolset, source in (("units", digest["units"], "signed"), ("plain", digest["plain"], "registry"),
                                      ("solo", "sha256-older-set", "registry")):
            tx.execute("INSERT INTO declared_toolsets(target_id, toolset, tool_count, first_declared, last_declared, source) "
                       "VALUES(?, ?, 2, ?, ?, ?)", (targets[name].id, toolset, now, now, source))
    with TestClient(create_app(s)) as client:
        yield client, world, targets, digest


def _view(html: str) -> str:
    return html[html.index('<div id="view"'):]


def test_the_declared_page_names_who_signed_and_whether_it_agrees_with_the_reading(site):
    client, _world, targets, digest = site
    r = client.get("/declared")
    assert r.status_code == 200 and "max-age=300" in r.headers["cache-control"]
    view = _view(r.text)
    assert "Signed statements that verify: 2 servers of 2 publishers" in view
    assert "For 1 of them the signed contract digest is the tool set HISTOR reads now" in view
    assert f'<a href="/s/{targets["units"].id}">' in view and "agrees with the tool set HISTOR reads" in view
    assert "differs from the tool set HISTOR reads" in view
    # A statement whose check failed is not listed as verified, whatever it declares.
    assert f'/s/{targets["rates"].id}' not in view
    assert "Declared without a signature: 2 servers of 2 publishers" in view
    assert "For 1 of these servers a declared set is the one HISTOR reads now" in view
    assert '<a href="/p/dev.plain">dev.plain</a>' in view
    assert "<title>Publishers who declare their MCP tool sets · HISTOR</title>" in r.text
    assert '<link rel="canonical" href="http://127.0.0.1:9490/declared"/>' in r.text
    assert "does not say a server is safe" in view
    assert "HISTOR's own operator" not in view and "published by HISTOR" not in view

    doc = client.get("/api/v1/declared").json()
    assert doc["type"] == "histor.declared-index/v1"
    assert {(row["name"], row["agrees"]) for row in doc["signed"]} == {("io.example/units", True), ("com.other/thing", False)}
    assert next(r for r in doc["signed"] if r["agrees"])["observedToolSetDigest"] == digest["units"]
    assert {(row["name"], row["agrees"]) for row in doc["unsigned"]} == {("dev.plain/a_b", True), ("org.solo/one", False)}


def test_the_operators_own_servers_are_marked_among_the_signed(site):
    """HISTOR's operator signs declarations for its own servers too: the page says which ones are its own."""
    client, world, targets, digest = site
    own = make_target("dev.modelmarket/weather", "/own")
    world["mcp"].tools["/own"] = TOOLS
    s = world["services"]
    now = world["clock"]()
    with s.store.db.transaction() as tx:
        tx.execute("INSERT INTO targets(id, name, endpoint, transport, registry, first_listed, last_listed, current_toolset, current_count) "
                   "VALUES(?, ?, ?, 'streamable-http', 'official', ?, ?, ?, 2)", (own.id, own.name, own.endpoint, now, now, digest["units"]))
        tx.execute("INSERT INTO declaration_urls(target_id, url, first_seen, last_fetched, last_ok, pointer, statement) VALUES(?, ?, ?, ?, ?, ?, ?)",
                   (own.id, "https://modelmarket.dev/.well-known/addon-declaration/x.json", now, now, now,
                    json.dumps({"hash": "sha256:" + "2" * 64}), _statement("verified", digest["units"])))
    r = client.get("/declared")
    view = _view(r.text)
    assert "Signed statements that verify: 3 servers of 3 publishers" in view
    assert "1 of the 3 are servers of HISTOR's own operator and are marked." in view
    assert "1 server · key at units.example · published by HISTOR's operator" in view
    assert "(2 of them not HISTOR&#x27;s own)" in r.text or "(2 of them not HISTOR's own)" in r.text


def test_a_publisher_page_lists_its_servers_and_nothing_of_another_namespace(site):
    client, _world, targets, _digest = site
    r = client.get("/p/io.example")
    view = _view(r.text)
    assert r.status_code == 200 and "MCP servers published as io.example" in view
    assert "2 entries of the official MCP registry under this name are listed" in view
    assert "1 changed them at least once" in view
    assert f'/s/{targets["units"].id}' in view and "signed declaration verifies" in view
    assert f'/s/{targets["rates"].id}' in view and "3 tools" in view and "1 change," in view
    assert targets["plain"].id not in view
    plain = _view(client.get("/p/dev.plain").text)
    assert "sneaky" not in plain and "declares its tool set" in plain and "1 entry of the official MCP registry" in plain
    assert client.get("/p/nobody.here").status_code == 404
    assert client.get("/p/bad%20name").status_code == 404
    assert client.head("/p/io.example").status_code == 200


def test_a_finished_week_is_counted_once_and_served_as_page_json_and_feed(site):
    client, world, targets, _digest = site
    doc = client.get("/api/v1/weekly/2026-W48").json()
    assert (doc["week"], doc["complete"], doc["from"], doc["until"]) == ("2026-W48", True, "2026-11-23T00:00:00Z", "2026-11-30T00:00:00Z")
    assert (doc["changes"], doc["serversChanged"], doc["serversChangedWithoutVersionChange"]) == (1, 1, 1)
    assert doc["firstListed"] == 6 and doc["firstRead"] == 6
    assert doc["mostChanged"] == [{"id": targets["rates"].id, "changes": 1, "name": "io.example/rates", "title": "rates"}]
    assert "securityEvents" not in doc   # counting them takes nine seconds a week on the production log
    # Counted once: what happens later in the database does not move a finished week.
    with world["services"].store.db.transaction() as tx:
        tx.execute("DELETE FROM changes")
    assert client.get("/api/v1/weekly/2026-W48").json()["changes"] == 1
    assert world["services"].store.get_meta("weekly.numbers/1:2026-W48")

    r = client.get("/weekly/2026-W48")
    view = _view(r.text)
    assert r.status_code == 200 and "MCP tool definitions, week 2026-W48" in view and "2026-11-23 to 2026-11-29, UTC" in view
    assert "this week is not over" not in view
    assert f'<a href="/s/{targets["rates"].id}">rates</a>' in view
    assert '<a href="/weekly/2026-W47">2026-W47</a>' in view and 'Next: <a href="/weekly/2026-W49">' in view
    assert "<title>MCP tool definitions, week 2026-W48: 1 servers changed · HISTOR</title>" in r.text

    feed = client.get("/weekly/feed.xml")
    assert feed.status_code == 200 and feed.headers["content-type"].startswith("application/atom+xml")
    assert "<id>http://127.0.0.1:9490/weekly/" in feed.text and feed.text.count("<entry>") >= 1
    latest = client.get("/weekly")
    slug = pages.last_complete_week(datetime.now(UTC))
    assert latest.status_code == 200 and f'<link rel="canonical" href="http://127.0.0.1:9490/weekly/{slug}"/>' in latest.text


def test_weeks_that_do_not_exist_are_404(site):
    client = site[0]
    for slug in ("2026-W38", "2026-W54", "2026-W1", "nonsense", "2099-W01"):
        assert client.get(f"/weekly/{slug}").status_code == 404, slug
        assert client.get(f"/api/v1/weekly/{slug}").status_code == 404, slug


def test_the_sitemap_names_the_new_pages_and_only_publishers_with_more_than_one_server(site):
    client = site[0]
    assert "/sitemap-publishers.xml</loc>" in client.get("/sitemap.xml").text
    site_map = client.get("/sitemap-site.xml").text
    assert "/declared</loc>" in site_map and "/weekly</loc>" in site_map and "/weekly/2026-W48</loc>" in site_map
    publishers = client.get("/sitemap-publishers.xml").text
    assert "/p/io.example</loc>" in publishers and "/p/org.solo</loc>" not in publishers


def test_a_server_page_carries_its_own_structured_data_and_links_to_its_publisher(site):
    client, _world, targets, _digest = site
    html = client.get(f"/s/{targets['units'].id}").text
    blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html, flags=re.S)
    doc = json.loads(blocks[-1])
    assert doc["@type"] == "WebPage" and doc["url"].endswith(f"/s/{targets['units'].id}")
    assert doc["about"]["identifier"] == "io.example/units" and doc["about"]["@type"] == "SoftwareApplication"
    assert [i["name"] for i in doc["breadcrumb"]["itemListElement"]] == ["Servers", "io.example", "units"]
    assert doc["breadcrumb"]["itemListElement"][1]["item"].endswith("/p/io.example")
    assert '<a href="/p/io.example">io.example</a>' in _view(html)


def test_structured_data_cannot_close_its_script_element():
    block = pages.server_jsonld({"id": "a" * 16, "name": "io.x/</script><script>alert(1)</script>", "title": "T & <b>",
                                 "description": "d", "version": "1", "endpoint": "https://x.example/mcp", "last_ok": None},
                                "https://histor.example")
    assert "<" not in block and ">" not in block and "&" not in block
    assert json.loads(block)["about"]["name"] == "T & <b>"


def test_week_arithmetic():
    assert pages.week_bounds("2026-W48") == ("2026-11-23T00:00:00Z", "2026-11-30T00:00:00Z")
    assert pages.week_bounds("2026-W53") == ("2026-12-28T00:00:00Z", "2027-01-04T00:00:00Z")
    assert pages.week_bounds("2025-W53") is None and pages.week_bounds("2026-W00") is None
    assert pages.week_slug(date(2027, 1, 3)) == "2026-W53" and pages.week_slug(date(2027, 1, 4)) == "2027-W01"
    assert pages.last_complete_week(datetime(2026, 12, 3, 12, tzinfo=UTC)) == "2026-W48"
    assert pages.last_complete_week(datetime(2026, 11, 30, 0, 0, tzinfo=UTC)) == "2026-W48"
    assert pages.previous_weeks("2027-W01", 3) == ["2027-W01", "2026-W53", "2026-W52"]


def test_publisher_namespaces_skip_single_servers_and_odd_names():
    names = ["io.a/x", "io.a/y", "io.b/z", "no-namespace", "bad name/x", "bad name/y", "io.c/1", "io.c/2", "io.c/3"]
    assert pages.publisher_namespaces(names) == [("io.c", 3), ("io.a", 2)]
