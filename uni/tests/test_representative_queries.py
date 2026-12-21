"""Every UNI capability publishes 2-5 sample requests in its satellite's tools."""

from __future__ import annotations

from uni.capabilities import CATALOGUES, REPRESENTATIVE_QUERIES, load_catalogue


def test_every_capability_has_queries() -> None:
    ids = {cap.capability_id for name in CATALOGUES for cap in load_catalogue(name).capabilities}
    assert ids == set(REPRESENTATIVE_QUERIES)
    for queries in REPRESENTATIVE_QUERIES.values():
        assert 2 <= len(queries) <= 5
        for q in queries:
            assert 3 <= len(q) <= 160 and q == " ".join(q.split())
            assert "<" not in q and ">" not in q and "://" not in q


def test_the_manifest_carries_them(tmp_path) -> None:
    from uni.satellite import Satellite, Signer

    sat = Satellite(load_catalogue("khronos"), "https://uni.example.dev/sat/khronos", Signer(tmp_path / "k.pem"))
    tools = sat.manifest()["tools"]
    assert tools and all(t["representative_queries"] == REPRESENTATIVE_QUERIES[t["capability_id"]] for t in tools)
