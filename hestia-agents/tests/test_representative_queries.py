"""Every agent's deploy body carries 2-5 sample requests that HESTIA's CapabilitySpec accepts
unchanged."""

from __future__ import annotations

from hestia_agents.manifests import AGENTS, REPRESENTATIVE_QUERIES, deploy_body


def test_every_agent_has_queries() -> None:
    ids = {meta["capability_id"] for meta in AGENTS.values()}
    assert ids <= set(REPRESENTATIVE_QUERIES), ids - set(REPRESENTATIVE_QUERIES)


def test_deploy_body_carries_clean_queries() -> None:
    for slug, meta in AGENTS.items():
        queries = deploy_body(slug)["capability"]["representative_queries"]
        assert queries == REPRESENTATIVE_QUERIES[meta["capability_id"]]
        assert 2 <= len(queries) <= 5
        for q in queries:
            assert 3 <= len(q) <= 160 and q == " ".join(q.split())
            assert "<" not in q and ">" not in q and "://" not in q
