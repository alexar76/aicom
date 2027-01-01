"""What nothing executes is not for sale: not listed, not found, not answered with a placeholder."""

import asyncio

import pytest

from web.backend.services.ai_market_protocol import catalog, config, invoke

PLAIN = {"name": "Sentinel", "idea": "a landing page"}
WORKING = {"name": "Claims", "idea": "checks claims", "capabilities": [
    {"id": "check@v1", "prompt_template": "Check {text}"}, {"id": "idle@v1"}]}


@pytest.fixture(autouse=True)
def as_the_live_factory(monkeypatch):
    """No production flag, no wish for placeholders: how the factory ran on 1 January 2027."""
    for name in ("AIFACTORY_AI_MARKET_PLACEHOLDERS", "AIFACTORY_ENV", "AIFACTORY_PROD", "AIFACTORY_PRODUCTION"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(catalog, "list_shipped_products", lambda: [
        {"id": "p-plain", "raw": PLAIN}, {"id": "p-working", "raw": WORKING}])


def _ids(caps):
    return [(c["product_id"], c["capability_id"]) for c in caps]


def test_only_what_something_executes_is_listed():
    assert _ids(catalog.list_capabilities()) == [("p-working", "check@v1")]


def test_it_cannot_be_looked_up_for_a_purchase(monkeypatch):
    monkeypatch.setattr(catalog, "list_factory_capabilities", lambda **_: [])
    assert catalog.get_capability("p-plain", "run@v1") is None
    assert catalog.get_capability("p-working", "check@v1")["prompt_template"]


def test_the_price_board_still_sees_every_product():
    assert ("p-plain", "run@v1") in _ids(catalog.list_capabilities(for_sale=False))


def test_no_placeholder_even_when_called_directly():
    cap = catalog._synthesize_capabilities("p-plain", PLAIN)[0]
    with pytest.raises(invoke.CapabilityExecutionError, match="no executable implementation"):
        asyncio.run(invoke._execute_capability(cap, PLAIN, {"text": "x"}))


def test_production_ignores_the_development_switch(monkeypatch):
    monkeypatch.setenv("AIFACTORY_AI_MARKET_PLACEHOLDERS", "1")
    assert config.placeholder_answers_allowed()
    monkeypatch.setenv("AIFACTORY_PROD", "1")
    assert not config.placeholder_answers_allowed()
    assert _ids(catalog.list_capabilities()) == [("p-working", "check@v1")]
