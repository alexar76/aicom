"""ACEX Phase 2 integration tests."""

from __future__ import annotations

from pathlib import Path

import pytest

from acex.integrations.jupiter import (
    JupiterRouteError,
    build_swap_plan,
    synthetic_quote_for_tests,
)
from acex.integrations.pricing import build_pricing_snapshot


def test_build_pricing_snapshot_groups_by_product():
    caps = [
        {
            "product_id": "prod-alpha",
            "capability_id": "chat",
            "price_per_call_usd": 0.05,
            "success_rate_30d": 0.98,
            "trust_score": 0.9,
        },
        {
            "product_id": "prod-alpha",
            "capability_id": "summarize",
            "price_per_call_usd": 0.03,
            "success_rate_30d": 0.96,
            "trust_score": 0.88,
        },
        {
            "product_id": "prod-beta",
            "capability_id": "code",
            "price_per_call_usd": 0.12,
            "success_rate_30d": 0.94,
            "trust_score": 0.85,
        },
    ]
    body = build_pricing_snapshot(caps, chain="solana", limit=10)
    assert body["protocol"] == "acex"
    assert body["chain"] == "solana"
    assert len(body["listings"]) == 2
    assert body["liquidity"]["primary"]["provider"] == "jupiter"
    assert body["capsense"]["enabled"] is True
    assert body["pulse_terminal"]["pricing_endpoint"] == "/api/v2/capital/pricing"


def test_pricing_listing_filter():
    caps = [
        {"product_id": "prod-a", "capability_id": "x", "price_per_call_usd": 0.1},
        {"product_id": "prod-b", "capability_id": "y", "price_per_call_usd": 0.2},
    ]
    body = build_pricing_snapshot(caps, listing_id="prod-a")
    assert len(body["listings"]) == 1
    assert body["listings"][0]["listing_id"] == "prod-a"


def test_jupiter_synthetic_quote_and_swap_plan():
    quote = synthetic_quote_for_tests(
        input_mint="ShareMint111",
        output_mint="USDcMint222",
        amount=1_000_000,
    )
    plan = build_swap_plan(quote, user_public_key="BuyerPubkey")
    assert plan["provider"] == "jupiter"
    assert plan["out_amount"] == str(int(1_000_000 * 0.99))


def test_acex_phase2_files_present():
    root = Path(__file__).resolve().parents[1]
    required = [
        root / "acex" / "integrations" / "pricing.py",
        root / "acex" / "integrations" / "jupiter.py",
        root / "acex" / "docs" / "jupiter-routing.md",
        root / "apps" / "pulse-terminal" / "README.md",
    ]
    if not all(p.is_file() for p in required):
        pytest.skip("acex/pulse-terminal paths not present (factory trimmed tree)")
    lib = (root / "acex" / "contracts" / "solana" / "programs" / "acex-capital" / "src" / "lib.rs").read_text()
    assert "create_capsense_series" in lib
    assert "buy_capsense_option" in lib
    assert "stake_audit" in lib
    assert "fund_audit_rewards" in lib


def test_factory_capital_pricing_route_source():
    src = (Path(__file__).resolve().parents[1] / "web" / "backend" / "api" / "acex_capital.py").read_text()
    assert "/pricing" in src
    assert "/pricing/ws" in src
    assert "/pricing/stream" in src
    assert "build_pricing_snapshot" in src
    # Stuck catalog refresh must not hold the shared lock forever (Pulse hang).
    assert "_snapshot_inflight" in src
    assert "ACEX_SNAPSHOT_BUILD_TIMEOUT_SEC" in src
    assert "wait_for" in src


def test_pulse_terminal_app_present():
    root = Path(__file__).resolve().parents[1] / "apps" / "pulse-terminal"
    if not (root / "package.json").is_file():
        pytest.skip("pulse-terminal excluded from factory tree")
    assert (root / "src" / "App.tsx").is_file()
    assert (root / "src" / "hooks" / "usePricingStream.ts").is_file()


def test_pricing_audit_overlay():
    caps = [
        {"product_id": "prod-a", "capability_id": "x", "price_per_call_usd": 0.1},
    ]
    audit_overlay = {
        "prod-a": {
            "enabled": True,
            "aggregate_score_bps": 8000,
            "total_cover_usd": 10_000.0,
            "auditor_count": 1,
            "audit_fee_bps": 100,
            "accrued_audit_rewards_usd": 0.5,
            "suggested_note_spread_bps": 400,
            "default_risk": "none",
            "default": {"defaulted": False, "baseline_price_usd": None, "twap_price_usd": None, "drawdown_bps": None},
            "coverages": [],
        }
    }
    body = build_pricing_snapshot(caps, audit_overlay=audit_overlay)
    row = body["listings"][0]
    assert row["proof_of_audit"]["enabled"] is True
    assert body["proof_of_audit"]["listings_with_coverage"] == 1
    assert body["audit_standard"] == "ai-auditor:acex-v1"


def test_pricing_overlay_only_federated_listing():
    """Hub-federated products (atlas.products) are not in factory catalog."""
    body = build_pricing_snapshot(
        [{"product_id": "prod-factory", "capability_id": "x", "price_per_call_usd": 0.1}],
        ipo_overlay={
            "atlas.products": {
                "listing_id": "atlas.products",
                "status": "approved",
                "symbol": "CAPATLAS",
                "shares_outstanding": 1_000_000,
                "holder_count": 1,
                "auditor_id": "ai-auditor:acex-v1",
                "auditor_kind": "ai-agent",
                "audit_pack_sha256": "abc",
                "revenue": {},
            }
        },
        limit=10,
    )
    ids = [x["listing_id"] for x in body["listings"]]
    assert ids[0] == "atlas.products"
    listed = body["listings"][0]
    assert listed["acex_listed"] is True
    assert listed["nav_source"] == "unpriced_until_pool"
    assert listed["auditor_id"] == "ai-auditor:acex-v1"
    assert body["acex_listings_live"] == 1


def test_pricing_reports_what_nobody_measured_as_null():
    """Sixteen products used to mean 4 open CapSense series, trust 0.95 a rise of 1 % in 24 hours,
    and a capability without figures 97 % success and 80 % trust."""
    caps = [{"product_id": f"p{i}", "capability_id": "x", "price_per_call_usd": 0.1} for i in range(16)]
    body = build_pricing_snapshot(caps, limit=50)
    assert body["capsense"]["open_series_count"] is None
    assert {i["change_24h_pct"] for i in body["indices"]} == {None}
    row = body["listings"][0]
    assert row["avg_success_rate_30d"] is None and row["avg_trust_score"] is None
    # the estimate is still made, and says what it assumed
    assert row["share_price_usd"] > 0 and row["nav_assumed"] == ["success_rate_30d", "trust_score"]


def test_pricing_does_not_pass_on_a_catalogues_placeholder():
    """The factory's catalogue states 0.97 for every product and a hub 0.5 until the first call.
    Seen live on 2026-12-31, right after the first version of this fix: 97 % on all 19 listings."""
    from web.backend.services.ai_market_protocol.catalog import _synthesize_capabilities

    row = build_pricing_snapshot(_synthesize_capabilities("prod-x", {"name": "X", "idea": "y"}))["listings"][0]
    assert row["avg_success_rate_30d"] is None and row["nav_assumed"] == ["success_rate_30d", "trust_score"]
    hub = {"product_id": "h", "capability_id": "a", "price_per_call_usd": 0.1, "success_rate_30d": 0.5,
           "trust_score": 0.5, "observations_30d": 0, "reputation_basis": "unobserved"}
    unseen = build_pricing_snapshot([hub])["listings"][0]
    seen = build_pricing_snapshot([{**hub, "observations_30d": 4, "reputation_basis": "measured"}])["listings"][0]
    assert unseen["avg_success_rate_30d"] is None and unseen["avg_trust_score"] is None
    assert seen["avg_success_rate_30d"] == 0.5 and seen["avg_trust_score"] == 0.5 and seen["nav_assumed"] == []
    # what the estimate is made from did not change, only what is claimed about it
    assert unseen["share_price_usd"] == seen["share_price_usd"]


def test_pricing_averages_only_measured_figures():
    measured = {"product_id": "p", "price_per_call_usd": 0.1, "observations_30d": 2}
    caps = [
        {**measured, "capability_id": "a", "success_rate_30d": 0.0, "trust_score": 0.9},
        {**measured, "capability_id": "b", "success_rate_30d": 0.5, "trust_score": 0.0},
        {"product_id": "p", "capability_id": "c", "price_per_call_usd": 0.1, "success_rate_30d": 0.97, "trust_score": 0.1},
    ]
    row = build_pricing_snapshot(caps)["listings"][0]
    assert row["avg_success_rate_30d"] == 0.25, "a capability that always fails counted as 97 %"
    assert row["avg_trust_score"] == 0.9, "an unrated capability has no trust score to average in"
    assert row["nav_assumed"] == []


def test_hub_capital_pricing_route_source():
    # The capital routes live in hub_routes/capital.py since api.py was split into route modules.
    hub_api = Path(__file__).resolve().parents[1] / "aimarket-hub" / "aimarket_hub" / "hub_routes" / "capital.py"
    if not hub_api.is_file():
        pytest.skip("aimarket-hub excluded from factory tree")
    src = hub_api.read_text()
    assert "/capital/pricing" in src
    assert "/api/v2/capital" in src


def test_snapshot_cache_bounds_keys_and_new_refreshes(monkeypatch):
    import asyncio
    from web.backend.api import acex_capital as pricing

    async def run():
        started, release = asyncio.Event(), asyncio.Event()

        async def compute(*, chain, listing_id, limit):
            started.set()
            await release.wait()
            return {"listing_id": listing_id}

        monkeypatch.setattr(pricing, "_compute_pricing_snapshot", compute)
        monkeypatch.setattr(pricing, "_snapshot_cache", {})
        monkeypatch.setattr(pricing, "_snapshot_inflight", {})
        monkeypatch.setattr(pricing, "_snapshot_lock", asyncio.Lock())
        monkeypatch.setattr(pricing, "_MAX_SNAPSHOTS", 2)
        monkeypatch.setattr(pricing, "_MAX_REFRESHES", 1)

        def snapshot(name):
            return pricing._get_pricing_snapshot(chain="solana", listing_id=name, limit=1)

        first = asyncio.create_task(snapshot("first"))
        await started.wait()
        with pytest.raises(TimeoutError):
            await snapshot("second")
        release.set()
        await first
        for name in ("second", "third"):
            await snapshot(name)
        assert [key[1] for key in pricing._snapshot_cache] == ["second", "third"]
        assert not pricing._snapshot_inflight

    asyncio.run(run())
