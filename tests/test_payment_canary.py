"""The payment canary must fail on the regressions it exists to catch.

A monitor that passes when the thing it watches is broken is worse than no monitor: it
converts an outage into a documented all-clear. Payment enforcement on modelmarket.dev
has regressed twice already, both times silently, so each case below is a shape the hub
has actually been in — or one step away from.

Enforcement is decided per provider, not once: `AIMARKET_SELLS_FOR` gates each federated
peer and the local branch has a gate of its own. Probing a single capability once let a
$0.03 atlas capability be served free while the oracle family was correctly answering 402,
so the canary probes one capability per provider and each gets its own verdict.
"""
from __future__ import annotations

import json
import sys

import pytest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import payment_canary as canary  # noqa: E402


HEALTHY_MANIFEST = {
    "name": "modelmarket.dev",
    "payment_configured": True,
    "payment_testnet": False,
    "mcp_servers": [
        {"name": "aimarket-hub", "transport": "streamable-http",
         "url": "https://modelmarket.dev/mcp", "tools": ["market_search", "market_invoke"]},
        {"name": "aimarket-oracle-gateway", "transport": "stdio"},
    ],
}
HEALTHY_PROBES = [
    {"status": 402, "body": {"error": "payment_required", "needed": 0.001},
     "capability_id": "ablation.verify@v1", "source_hub": "https://oracles.modelmarket.dev/family",
     "price_usd": 0.001},
    {"status": 402, "body": {"error": "payment_required", "needed": 0.03},
     "capability_id": "atlas.nearest.read@v1", "source_hub": "https://atlas.modelmarket.dev",
     "price_usd": 0.03},
]
HEALTHY_MCP = {"service": "aimarket-hub-mcp", "tools": ["market_search", "market_invoke"],
               "trial": "per-caller", "transport": "streamable-http"}


def _by_name(checks):
    return {c.name: c for c in checks}


def _failed(checks):
    return {c.name for c in checks if not c.ok and c.critical}


def _gated(checks):
    return [c for c in checks if c.name.startswith("priced_capability_gated")]


def test_a_healthy_hub_passes_everything():
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP)
    assert not _failed(checks)
    assert all(c.ok for c in checks)


def test_paid_work_served_for_free_is_a_failure():
    """The 2026-07-31 shape: the hub kept answering, it just stopped charging."""
    probes = [dict(HEALTHY_PROBES[0], status=200, body={"success": True, "output": {}})]
    checks = canary.evaluate(HEALTHY_MANIFEST, probes, HEALTHY_MCP)
    assert _failed(checks)
    assert "SERVED FOR FREE" in _gated(checks)[0].detail


def test_one_free_provider_among_gated_ones_still_fails():
    """The live atlas case: oracles correctly 402, atlas served $0.03 work for nothing.

    A single averaged verdict would have called this healthy, which is exactly what a
    per-capability probe did before.
    """
    probes = [HEALTHY_PROBES[0], dict(HEALTHY_PROBES[1], status=200, body={"ok": True})]
    checks = canary.evaluate(HEALTHY_MANIFEST, probes, HEALTHY_MCP)
    failed = _failed(checks)
    assert len(failed) == 1
    assert "atlas.modelmarket.dev" in next(iter(failed))
    assert any(c.ok for c in _gated(checks)), "the gated provider must still read as passing"


def test_the_self_reported_flag_alone_cannot_pass_the_canary():
    """payment_configured=true while a priced capability is free — the 2026-08-04 shape."""
    probes = [dict(HEALTHY_PROBES[0], status=200, body={"success": True})]
    checks = canary.evaluate(HEALTHY_MANIFEST, probes, HEALTHY_MCP)
    assert _by_name(checks)["payment_configured"].ok is True
    assert _failed(checks), "the manifest's own claim must not be able to carry the verdict"


def test_payment_switched_off_is_a_failure():
    manifest = dict(HEALTHY_MANIFEST, payment_configured=False)
    assert "payment_configured" in _failed(canary.evaluate(manifest, HEALTHY_PROBES, HEALTHY_MCP))


def test_testnet_money_is_a_failure():
    manifest = dict(HEALTHY_MANIFEST, payment_testnet=True)
    assert "mainnet" in _failed(canary.evaluate(manifest, HEALTHY_PROBES, HEALTHY_MCP))


def test_an_inconclusive_probe_is_not_a_pass():
    """A 500, a 429 or a timeout proves nothing; treating it as green is how outages hide."""
    for status in (0, 404, 500, 429):
        probes = [dict(HEALTHY_PROBES[0], status=status, body={})]
        checks = canary.evaluate(HEALTHY_MANIFEST, probes, HEALTHY_MCP)
        assert _failed(checks), f"HTTP {status} passed"


def test_no_priced_capability_to_probe_is_not_a_pass():
    for empty in (None, []):
        checks = canary.evaluate(HEALTHY_MANIFEST, empty, HEALTHY_MCP)
        assert "priced_capability_gated" in _failed(checks)


def test_a_single_probe_dict_is_still_accepted():
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES[0], HEALTHY_MCP)
    assert not _failed(checks)


def test_an_unreachable_hub_reports_one_clear_failure():
    checks = canary.evaluate(None, None, None)
    assert [c.name for c in checks] == ["manifest_served"]
    assert not checks[0].ok


def test_a_dead_mcp_endpoint_is_a_failure():
    """The registry listings hand strangers this URL; silence there is an outage."""
    assert "mcp_endpoint_live" in _failed(canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, None))


def test_a_disabled_trial_is_a_failure():
    """A redeploy that drops AIMARKET_SANDBOX_ENABLED makes every newcomer meet the wall."""
    mcp = dict(HEALTHY_MCP, trial="disabled")
    assert "mcp_trial_per_caller" in _failed(canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, mcp))


def test_losing_the_hosted_listing_warns_without_failing():
    """Worth knowing, but it does not mean the endpoint is down."""
    manifest = dict(HEALTHY_MANIFEST, mcp_servers=[{"name": "x", "transport": "stdio"}])
    checks = canary.evaluate(manifest, HEALTHY_PROBES, HEALTHY_MCP)
    assert _by_name(checks)["mcp_advertised"].ok is False
    assert "mcp_advertised" not in _failed(checks)


# --- peer liveness -----------------------------------------------------------------------
#
# The payment probes are structurally blind to a dead satellite: the hub answers 402 before
# it ever contacts the provider, so a priced capability reads as perfectly gated while the
# thing behind it is in the ground. That is not hypothetical — on 2026-08-16 GAIA served its
# manifest with a clean 200 while its invoke endpoint hung, every gaia capability answered
# 502 through the hub, and this canary reported all-green for the whole outage.

ALIVE = {"url": "https://iot.modelmarket.dev", "sells": True, "manifest_ok": True,
         "alive": True, "status": 200, "error": None, "endpoint_routable": True}
GAIA_SHAPE = {"url": "https://iot.modelmarket.dev", "sells": True, "manifest_ok": True,
              "alive": False, "status": None, "error": "no response within 12s",
              "endpoint_routable": True}
GONE = {"url": "https://hunt.modelmarket.dev", "sells": False, "manifest_ok": False,
        "alive": False, "status": None, "error": "no response within 12s",
        "endpoint_routable": True}


def test_a_live_peer_passes_on_any_http_answer():
    """A 404 for a capability that cannot exist still proves the service is serving."""
    for status in (200, 400, 404, 422, 500):
        checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP,
                                 [dict(ALIVE, status=status)])
        assert not _failed(checks), f"HTTP {status} was treated as dead"


def test_a_served_manifest_does_not_make_a_peer_alive():
    """The exact 2026-08-16 GAIA shape — and the reason this check probes the invoke path."""
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP, [GAIA_SHAPE])
    failed = _failed(checks)
    assert "peer_alive[https://iot.modelmarket.dev]" in failed
    detail = _by_name(checks)["peer_alive[https://iot.modelmarket.dev]"].detail
    assert "manifest is served" in detail and "502" in detail


def test_payment_checks_stay_green_while_a_peer_is_dead():
    """Pins the blindness this check exists to cover: gated and alive are independent."""
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP, [GAIA_SHAPE])
    assert all(c.ok for c in _gated(checks)), "the 402 probes cannot see a dead provider"
    assert _failed(checks), "and yet the run must fail"


def test_a_dead_peer_that_sells_is_critical_and_a_free_one_is_not():
    selling = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP, [GAIA_SHAPE])
    free = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP, [GONE])
    assert _failed(selling), "a satellite whose capabilities are sold must page someone"
    assert not _failed(free), "a free peer going quiet is worth knowing, not worth waking"
    assert not _by_name(free)["peer_alive[https://hunt.modelmarket.dev]"].ok


def test_no_peers_means_no_peer_checks():
    before = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP)
    assert not any(c.name.startswith("peer_alive") for c in before)


def test_an_unroutable_advertised_endpoint_warns():
    """magic-ai-factory.com publishes http://localhost:9080/... to the whole internet."""
    peer = dict(ALIVE, endpoint_routable=False,
                advertised_endpoint="http://localhost:9080/ai-market/mcp")
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES, HEALTHY_MCP, [peer])
    name = "peer_endpoint_routable[https://iot.modelmarket.dev]"
    assert _by_name(checks)[name].ok is False
    assert name not in _failed(checks), "a bad advertisement is not an outage"


@pytest.mark.parametrize("endpoint,unroutable", [
    ("http://localhost:9080/ai-market/mcp", True),
    ("http://127.0.0.1:9083/x", True),
    ("http://10.1.2.3:9083/x", True),
    ("http://192.168.0.5/x", True),
    ("https://iot.modelmarket.dev/ai-market/v2/invoke", False),
    ("https://203.0.113.80:9083/x", False),
    ("", False),
])
def test_unroutable_detection(endpoint, unroutable):
    assert canary._is_unroutable(endpoint) is unroutable


def test_the_probe_asks_the_standard_invoke_path_not_the_advertised_one(monkeypatch):
    """Trusting mcp_endpoint reported three healthy peers as dead, because one of them
    advertises localhost — the probe dialled the machine running the canary."""
    posted: list = []
    monkeypatch.setattr(canary, "_get", lambda url, timeout: (
        200, {"mcp_endpoint": "http://localhost:9080/ai-market/mcp"}))
    monkeypatch.setattr(canary, "_post",
                        lambda url, payload, timeout: (posted.append(url), (404, {}))[1])
    out = canary.probe_peer({"url": "https://factory.test", "sells": False})
    assert posted == ["https://factory.test/ai-market/v2/invoke"]
    assert out["alive"] is True and out["status"] == 404
    assert out["endpoint_routable"] is False


def test_a_single_blink_does_not_report_an_outage(monkeypatch):
    """A satellite that misses one packet should not page anyone at 06:17."""
    calls = {"n": 0}

    def flaky(url, payload, timeout):
        calls["n"] += 1
        return (0, None) if calls["n"] == 1 else (404, {})

    monkeypatch.setattr(canary, "_get", lambda url, timeout: (200, {}))
    monkeypatch.setattr(canary, "_post", flaky)
    assert canary.probe_peer({"url": "https://x.test"})["alive"] is True
    assert calls["n"] == 2, "the probe must retry before declaring a peer dead"


def test_a_sustained_outage_survives_the_retry(monkeypatch):
    monkeypatch.setattr(canary, "_get", lambda url, timeout: (200, {"mcp_endpoint": ""}))
    monkeypatch.setattr(canary, "_post", lambda url, payload, timeout: (0, None))
    out = canary.probe_peer({"url": "https://dead.test", "sells": True})
    assert out["alive"] is False and out["manifest_ok"] is True
    assert "no response" in out["error"]


def test_peers_reach_the_published_report(monkeypatch, tmp_path):
    """A conductor needs the machine-readable half: one dead peer names one host."""
    monkeypatch.setattr(canary, "observe", lambda *a, **k: {
        "manifest": HEALTHY_MANIFEST, "probes": HEALTHY_PROBES, "mcp_info": HEALTHY_MCP,
        "peers": [GAIA_SHAPE],
    })
    out = tmp_path / "status.json"
    canary.main(["--publish", str(out), "--timestamp", "2026-08-16T00:00:00Z"])
    published = json.loads(out.read_text())
    assert published["ok"] is False
    assert published["peers"][0]["url"] == "https://iot.modelmarket.dev"
    assert published["peers"][0]["alive"] is False


# --- capability selection ----------------------------------------------------------------

PRICES = {"prices": [
    {"capability_id": "cheap.oracle@v1", "product_id": "p1", "price_usd": 0.001,
     "source_hub": "https://oracles.modelmarket.dev/family"},
    {"capability_id": "dear.oracle@v1", "product_id": "p1", "price_usd": 0.5,
     "source_hub": "https://oracles.modelmarket.dev/family"},
    {"capability_id": "atlas.nearest@v1", "product_id": "p2", "price_usd": 0.03,
     "source_hub": "https://atlas.modelmarket.dev"},
    {"capability_id": "local.thing@v1", "product_id": "p3", "price_usd": 0.4,
     "source_hub": "local"},
    {"capability_id": "free.thing@v1", "product_id": "p4", "price_usd": 0,
     "source_hub": "local"},
]}


def test_one_probe_per_provider_cheapest_first():
    picked = canary.pick_priced_capabilities(PRICES)
    assert [p["capability_id"] for p in picked] == [
        "cheap.oracle@v1", "atlas.nearest@v1", "local.thing@v1"]


def test_every_provider_is_represented():
    """The atlas gap existed because only one provider was ever probed."""
    hubs = {p["source_hub"] for p in canary.pick_priced_capabilities(PRICES)}
    assert hubs == {"https://oracles.modelmarket.dev/family", "https://atlas.modelmarket.dev",
                    "local"}


def test_free_capabilities_are_never_probed():
    """A free capability answers 200 legitimately and would report a false regression."""
    picked = canary.pick_priced_capabilities(PRICES)
    assert "free.thing@v1" not in {p["capability_id"] for p in picked}


def test_the_probe_list_is_bounded():
    many = {"prices": [{"capability_id": f"c{i}@v1", "product_id": "p", "price_usd": 0.01 * (i + 1),
                        "source_hub": f"hub{i}"} for i in range(canary.MAX_PROBES + 8)]}
    assert len(canary.pick_priced_capabilities(many)) == canary.MAX_PROBES


def test_the_limit_covers_todays_providers():
    """2026-10-16: 13 priced providers against a limit of 12 left one unproven on every run."""
    assert canary.MAX_PROBES >= 24


def test_malformed_price_rows_do_not_crash_the_canary():
    for bad in (None, {}, {"prices": None}, {"prices": [{"price_usd": "abc"}]},
                {"prices": [{"price_usd": 1.0}]}):        # priced but no ids
        assert canary.pick_priced_capabilities(bad) == []


def test_search_fallback_still_works_when_prices_is_unavailable():
    search = {"matches": [
        {"capability_id": "a@v1", "product_id": "p", "price_per_call_usd": 0.5},
        {"capability_id": "b@v1", "product_id": "p", "price_per_call_usd": 0.001},
    ]}
    assert canary.pick_priced_capability(search)["capability_id"] == "b@v1"
    assert canary.pick_priced_capability({"matches": []}) is None


# --- reporting ---------------------------------------------------------------------------

def _observing(probes, mcp=HEALTHY_MCP, manifest=HEALTHY_MANIFEST):
    return lambda *a, **k: {"manifest": manifest, "probes": probes, "mcp_info": mcp}


def test_exit_code_is_non_zero_when_a_critical_check_fails(monkeypatch, capsys):
    monkeypatch.setattr(canary, "observe",
                        _observing([dict(HEALTHY_PROBES[0], status=200, body={})]))
    assert canary.main(["--timestamp", "2026-08-16T00:00:00Z"]) == 1
    assert "VERDICT: 1 critical check(s) failed" in capsys.readouterr().out


def test_exit_code_is_zero_when_healthy(monkeypatch, capsys):
    monkeypatch.setattr(canary, "observe", _observing(HEALTHY_PROBES))
    assert canary.main(["--timestamp", "2026-08-16T00:00:00Z"]) == 0
    assert "VERDICT: ok" in capsys.readouterr().out


def test_published_status_is_written_atomically(monkeypatch, tmp_path):
    monkeypatch.setattr(canary, "observe", _observing(HEALTHY_PROBES))
    out = tmp_path / "status.json"
    canary.main(["--publish", str(out), "--timestamp", "2026-08-16T00:00:00Z"])
    published = json.loads(out.read_text())
    assert published["ok"] is True
    assert published["checked_at"] == "2026-08-16T00:00:00Z"
    assert any(c["name"].startswith("priced_capability_gated") for c in published["checks"])
    assert not list(tmp_path.glob("*.tmp")), "the temp file must not be left behind"


def test_a_publish_failure_is_not_reported_as_a_payment_regression(monkeypatch, capsys):
    """Cron sees only the exit code; 1 must keep meaning 'the hub stopped charging'."""
    monkeypatch.setattr(canary, "observe", _observing(HEALTHY_PROBES))
    code = canary.main(["--publish", "/nonexistent-dir-for-test/status.json",
                        "--timestamp", "2026-08-16T00:00:00Z"])
    assert code == 2
    assert "could not publish" in capsys.readouterr().err


def test_the_probe_never_sends_a_trial_header(monkeypatch):
    """Sending one would get a legitimate 200 and hide a real regression."""
    sent: list = []

    def fake_get(url, timeout):
        if "prices" in url:
            return 200, PRICES
        return 200, {"name": "hub"}

    def fake_post(url, payload, timeout):
        sent.append(payload)
        return 402, {"error": "payment_required"}

    monkeypatch.setattr(canary, "_get", fake_get)
    monkeypatch.setattr(canary, "_post", fake_post)
    seen = canary.observe("https://hub.test", 5.0)
    assert len(seen["probes"]) == 3, "one probe per provider"
    assert all(p["status"] == 402 for p in seen["probes"])
    # _post takes a payload only; a trial identity would have to be a header, and the
    # canary's _post sets exactly two: Content-Type and User-Agent.
    assert sent and all("input" in payload for payload in sent)


def test_local_capabilities_are_probed_without_a_source_hub(monkeypatch):
    posted: list = []
    monkeypatch.setattr(canary, "_get", lambda url, timeout: (200, PRICES if "prices" in url else {"name": "h"}))
    monkeypatch.setattr(canary, "_post", lambda url, payload, timeout: (posted.append(payload), (402, {}))[1])
    canary.observe("https://hub.test", 5.0)
    local = [p for p in posted if p["capability_id"] == "local.thing@v1"]
    assert local and "source_hub" not in local[0]


# ── every priced provider must be probed ──────────────────────────────────────────
# Added 2026-08-24. The canary picked one capability per provider and then truncated the list
# to MAX_PROBES=4 while six peers advertised prices, so two paywalls went untested on every
# run. An untested paywall is indistinguishable from a broken one, and a broken one is exactly
# how ATLAS's six priced capabilities were served free for as long as they were listed.

def _prices(*providers):
    return {"prices": [
        {"capability_id": f"cap.{i}@v1", "product_id": f"prod-{i}", "source_hub": hub,
         "price_usd": 0.01 * (i + 1)}
        for i, hub in enumerate(providers)]}


def test_priced_providers_is_the_denominator():
    from scripts.payment_canary import priced_providers
    prices = _prices("https://a.example", "https://b.example", "local")
    prices["prices"].append({"capability_id": "free@v1", "product_id": "p", 
                             "source_hub": "https://free.example", "price_usd": 0})
    assert priced_providers(prices) == {"https://a.example", "https://b.example", "local"}


def test_no_provider_is_dropped_silently():
    from scripts.payment_canary import MAX_PROBES, pick_priced_capabilities
    providers = [f"https://p{i}.example" for i in range(6)]
    picked = pick_priced_capabilities(_prices(*providers))
    assert len(picked) == 6, "a provider was dropped — the old ceiling truncated the list"
    assert MAX_PROBES >= 6, "MAX_PROBES is below the number of priced peers in production"


def test_an_unprobed_priced_provider_fails_the_run():
    from scripts.payment_canary import evaluate
    manifest = {"name": "hub", "payment_configured": True, "payment_testnet": False,
                "_priced_providers": ["https://a.example", "https://b.example"]}
    probes = [{"status": 402, "body": {}, "capability_id": "cap.0@v1",
               "source_hub": "https://a.example", "price_usd": 0.01}]
    checks = {c.name: c for c in evaluate(manifest, probes, {"service": "aimarket-hub-mcp",
                                                            "trial": "per-caller"})}
    check = checks["every_priced_provider_probed"]
    assert check.ok is False
    assert "https://b.example" in check.detail


def test_all_providers_probed_passes():
    from scripts.payment_canary import evaluate
    manifest = {"name": "hub", "payment_configured": True, "payment_testnet": False,
                "_priced_providers": ["https://a.example"]}
    probes = [{"status": 402, "body": {}, "capability_id": "cap.0@v1",
               "source_hub": "https://a.example", "price_usd": 0.01}]
    checks = {c.name: c for c in evaluate(manifest, probes, {"service": "aimarket-hub-mcp",
                                                            "trial": "per-caller"})}
    assert checks["every_priced_provider_probed"].ok is True


# ── brokered peers, and probes that prove nothing ────────────────────────────────────────
# Added 2026-10-16. modelmarket.dev only BROKERS Independent's KOVA (not in AIMARKET_SELLS_FOR):
# the hub forwards the unpaid probe under its shared federation identity and the peer decides.
# KOVA answered 402 at 06:17 and 200 (its free trial) at 08:36, and the canary paged "SERVED FOR
# FREE" for a paywall that is not this hub's. Meanwhile attested's cheapest capability needs
# `memory_id`, so the hub's input check answered 400 and the whole provider went unproven.

KOVA = "https://independentai.network/hub"
TRIAL_BODY = {"success": True, "price_usd": 0.0, "sandbox": True,
              "receipt": {"price_usd": 0.0, "list_price_usd": 0.002, "sandbox": True}}


def _probe(status, body, hub, sold):
    p = {"status": status, "body": body, "capability_id": "kova.network.status@v1",
         "source_hub": hub, "price_usd": 0.002}
    if sold is not None:
        p["seller_of_record"] = sold
    return p


def test_a_brokered_peers_free_trial_warns_but_does_not_fail():
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES + [_probe(200, TRIAL_BODY, KOVA, False)],
                             HEALTHY_MCP)
    c = _by_name(checks)[f"priced_capability_gated[{KOVA}]"]
    assert c.ok is False and c.critical is False and "free trial" in c.detail
    assert not _failed(checks)


def test_a_sold_peer_served_free_still_fails():
    """The regression the canary exists for must stay critical."""
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES + [_probe(200, TRIAL_BODY, KOVA, True)],
                             HEALTHY_MCP)
    assert f"priced_capability_gated[{KOVA}]" in _failed(checks)


def test_without_the_sells_for_list_every_provider_is_held_to_the_sellers_standard():
    checks = canary.evaluate(HEALTHY_MANIFEST, HEALTHY_PROBES + [_probe(200, TRIAL_BODY, KOVA, None)],
                             HEALTHY_MCP)
    assert f"priced_capability_gated[{KOVA}]" in _failed(checks)


def test_a_brokered_peer_that_bills_passes():
    checks = canary.evaluate(HEALTHY_MANIFEST,
                             HEALTHY_PROBES + [_probe(402, {"error": "payment_required"}, KOVA, False)],
                             HEALTHY_MCP)
    assert _by_name(checks)[f"priced_capability_gated[{KOVA}]"].ok is True
    assert not _failed(checks)


def test_seller_of_record_follows_the_hubs_own_prefix_rule():
    sold = ["https://oracles.modelmarket.dev/family/", "https://iot.modelmarket.dev"]
    assert canary.sells_for_matches("https://oracles.modelmarket.dev/family", sold)
    assert canary.sells_for_matches("https://IOT.modelmarket.dev/sub", sold)
    assert not canary.sells_for_matches("https://oracles.modelmarket.dev/familyx", sold)
    assert not canary.sells_for_matches(KOVA, sold)


def test_observe_marks_who_is_seller_of_record(monkeypatch):
    prices = {"prices": [
        {"capability_id": "kova.network.status@v1", "product_id": "kova-network", "price_usd": 0.002,
         "source_hub": KOVA},
        {"capability_id": "gaia.power.price.read@v1", "product_id": "gaia.gateway", "price_usd": 0.001,
         "source_hub": "https://iot.modelmarket.dev"},
        {"capability_id": "local.thing@v1", "product_id": "p", "price_usd": 0.05, "source_hub": "local"},
    ]}
    monkeypatch.setattr(canary, "_get", lambda url, t: (200, prices if "prices" in url else {"name": "h"}))
    monkeypatch.setattr(canary, "_post", lambda url, payload, t: (402, {}))
    seen = canary.observe("https://hub.test", 5.0, sells_for=["https://iot.modelmarket.dev"])
    by_hub = {p["source_hub"]: p["seller_of_record"] for p in seen["probes"]}
    assert by_hub == {KOVA: False, "https://iot.modelmarket.dev": True, "local": True}
    # Brokered unpaid invoke is skipped: it would spend a peer trial, not test our paywall.
    assert next(p for p in seen["probes"] if p["source_hub"] == KOVA).get("skipped") == (
        "brokered_unpaid_trial")
    # And without the list nothing is marked: the strict, pre-2026-10-16 behaviour.
    assert all("seller_of_record" not in p for p in canary.observe("https://hub.test", 5.0)["probes"])


def test_an_inconclusive_probe_tries_the_providers_next_capability(monkeypatch):
    prices = {"prices": [
        {"capability_id": "memory.score@v1", "product_id": "a", "price_usd": 0.003,
         "source_hub": "https://hub.attestedmemory.net"},
        {"capability_id": "memory.search@v1", "product_id": "b", "price_usd": 0.004,
         "source_hub": "https://hub.attestedmemory.net"},
        {"capability_id": "memory.read@v1", "product_id": "c", "price_usd": 0.006,
         "source_hub": "https://hub.attestedmemory.net"},
    ]}
    asked = []

    def fake_post(url, payload, t):
        asked.append(payload["capability_id"])
        if payload["capability_id"] == "memory.score@v1":
            return 400, {"error": "incomplete_input"}
        return 402, {"error": "payment_required"}

    monkeypatch.setattr(canary, "_get", lambda url, t: (200, prices if "prices" in url else {"name": "h"}))
    monkeypatch.setattr(canary, "_post", fake_post)
    seen = canary.observe("https://hub.test", 5.0)
    assert asked == ["memory.score@v1", "memory.search@v1"]       # stops at the first answer
    (probe,) = seen["probes"]
    assert probe["status"] == 402 and probe["capability_id"] == "memory.search@v1"
    assert probe["tried"] == ["memory.score@v1", "memory.search@v1"]


def test_retries_are_bounded_per_provider(monkeypatch):
    prices = {"prices": [{"capability_id": f"c{i}@v1", "product_id": f"p{i}", "price_usd": 0.01 * (i + 1),
                          "source_hub": "https://one.test"} for i in range(8)]}
    asked = []
    monkeypatch.setattr(canary, "_get", lambda url, t: (200, prices if "prices" in url else {"name": "h"}))
    monkeypatch.setattr(canary, "_post", lambda url, payload, t: (asked.append(1), (400, {}))[1])
    seen = canary.observe("https://hub.test", 5.0)
    assert len(asked) == canary.MAX_TRIES_PER_PROVIDER
    assert seen["probes"][0]["status"] == 400                      # still reported as inconclusive


def test_sells_for_is_read_from_the_container_and_nothing_else(monkeypatch):
    import subprocess

    env = ["AIMARKET_ADMIN_TOKEN=secret-value", "AIMARKET_SELLS_FOR=https://a.test, https://b.test/x,"]

    class R:
        stdout = json.dumps(env)

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: R())
    assert canary.sells_for_from_container("modelmarket-hub") == ["https://a.test", " https://b.test/x"]

    def boom(*a, **k):
        raise FileNotFoundError("docker")

    monkeypatch.setattr(subprocess, "run", boom)
    assert canary.sells_for_from_container("modelmarket-hub") is None


def test_brokered_unpaid_invoke_is_skipped_when_sells_for_is_known(monkeypatch):
    """The canary must not sit on a peer trial, shared or otherwise."""
    prices = {"prices": [
        {"capability_id": "kova.network.status@v1", "product_id": "kova-network", "price_usd": 0.002,
         "source_hub": KOVA},
        {"capability_id": "gaia.power.price.read@v1", "product_id": "gaia.gateway", "price_usd": 0.001,
         "source_hub": "https://iot.modelmarket.dev"},
    ]}
    posted: list = []
    monkeypatch.setattr(canary, "_get", lambda url, t: (200, prices if "prices" in url else {"name": "h"}))
    monkeypatch.setattr(canary, "_post", lambda url, payload, t: (posted.append(payload), (402, {}))[1])
    seen = canary.observe("https://hub.test", 5.0, sells_for=["https://iot.modelmarket.dev"])
    invoked = [p["capability_id"] for p in posted if p.get("capability_id") != "canary.liveness.probe@v0"]
    assert invoked == ["gaia.power.price.read@v1"]
    assert "kova.network.status@v1" not in invoked
    by_hub = {p["source_hub"]: p for p in seen["probes"]}
    assert by_hub[KOVA]["skipped"] == "brokered_unpaid_trial"
    assert by_hub[KOVA]["seller_of_record"] is False
    checks = canary.evaluate(HEALTHY_MANIFEST, seen["probes"], HEALTHY_MCP)
    skipped = _by_name(checks)[f"priced_capability_gated[{KOVA}]"]
    assert skipped.ok is True and skipped.critical is False
    assert "skipped" in skipped.detail
    assert not _failed(checks)


def test_a_brokered_trial_quota_is_quota_not_provider_death():
    body = {"detail": "Provider returned 429 (trial_quota_exhausted)"}
    checks = canary.evaluate(
        HEALTHY_MANIFEST,
        HEALTHY_PROBES + [_probe(429, body, KOVA, False)],
        HEALTHY_MCP,
    )
    c = _by_name(checks)[f"priced_capability_gated[{KOVA}]"]
    assert c.ok is False and c.critical is False
    assert "quota" in c.detail
    assert "not a dead provider" in c.detail
    assert not _failed(checks)


def test_a_sold_trial_quota_does_not_read_as_a_provider_outage():
    body = {"error": "trial_quota_exhausted"}
    checks = canary.evaluate(
        HEALTHY_MANIFEST,
        [_probe(429, body, "https://iot.modelmarket.dev", True)],
        HEALTHY_MCP,
    )
    c = _gated(checks)[0]
    assert c.ok is False and c.critical is True
    assert "quota" in c.detail
    assert "provider outage" in c.detail
    assert _failed(checks)
