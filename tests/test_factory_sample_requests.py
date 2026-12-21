"""Synthesized Factory capabilities carry sample requests (representative_queries) in the manifest."""

from web.backend.services.ai_market_protocol.catalog import _sample_requests, _short_product_name


def test_short_name_drops_markdown_and_tagline():
    assert _short_product_name("**Chronos Beacon** — wow marketing landing") == "Chronos Beacon"
    assert _short_product_name("") == "this product"
    assert _short_product_name("Sentinel (670)") == "Sentinel"
    assert _short_product_name("For dental labs losing revenue to claim denials, this SaaS validates (686)") == (
        "For dental labs losing revenue to claim denials")


def test_every_template_has_two_clean_queries():
    for cap in ("run", "summarize", "translate.multi", "legal.review_localized", "legal.review",
                "score.risk", "desktop.install"):
        queries = _sample_requests(cap, "NebulaDesk — cosmic glass OS <b>landing</b> https://x.example")
        assert len(queries) == 2
        for q in queries:
            assert 3 <= len(q) <= 160 and "<" not in q and ">" not in q and "://" not in q
