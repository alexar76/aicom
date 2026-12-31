"""Smoke test for hub 3.26.9, run inside the new image or venv, offline: what 3.26.4's smoke checked, and that a bare API key
cannot spend a mandate-only balance, migration 083 is applied and the MCP tools carry their hints.

Builds a hub on a temporary SQLite database with one capability and checks what an ARD 1.0 client reads.
It must pass on the new code and fail on the old.
"""
import json
import os
import sys
import tempfile

# The hub's default data folder is relative and opened on import: an image's user may not write to its own folder.
os.chdir(tempfile.mkdtemp())

# The image's own settings (production hub URL, seeds, policies) are dropped: the hub runs on defaults, as in the tests.
for name in [k for k in os.environ if k.startswith(("AIMARKET_", "AIFACTORY_", "DATABASE_URL"))]:
    del os.environ[name]
os.environ.update({"AIMARKET_AUTO_CRAWL": "0", "AIMARKET_FEDERATION_ASSAY": "0",
                   "AIMARKET_CREDITS_ENABLED": "1", "AIFACTORY_CRYPTO_ENABLED": "0"})

import aimarket_hub
from aimarket_hub import ard, db_backend
from aimarket_hub.api import create_app
from aimarket_hub.config import HubConfig
from aimarket_hub.database import HubDatabase
from aimarket_hub.models import Capability
from aimarket_hub.signing import Signer
from fastapi.testclient import TestClient

assert aimarket_hub.__version__ == "3.26.9", aimarket_hub.__version__
assert db_backend.is_read_only_sql("SELECT amount_mc FROM credit_ledger WHERE kind = 'grant' AND note = %s"), "3.26.4 literal fix"
assert not db_backend.is_read_only_sql("SELECT 'a'; DELETE FROM t"), "a keyword outside literals still counts"
assert hasattr(db_backend, "_FinishedSQLiteCursor"), "3.26.2 SQLite read fix missing"
assert hasattr(db_backend, "_queue_leaked_connection"), "3.23.3 pool reclaim missing"
assert ard.urn("h.example", "p", "c") == "urn:air:h.example:p/c"
from aimarket_hub.pipeline_provider import capability as _pipeline_capability
assert _pipeline_capability().representative_queries, "3.26.1 pipeline.run sample requests missing"
from aimarket_hub import node as _node
assert "representative_queries" in {f.name for f in __import__("dataclasses").fields(_node.Capability)}, "3.26.1 node"

with tempfile.TemporaryDirectory() as tmp:
    config = HubConfig()
    config.hub_url = "https://hub.example.com"
    config.hub_name = "Smoke"
    config.db_path = os.path.join(tmp, "hub.db")
    config.signing_key_path = os.path.join(tmp, "hub.key")
    db = HubDatabase(config.db_path)
    db.upsert_capability(Capability(capability_id="weather.now@v1", product_id="weather", name="Weather now",
                                    description="Current weather for a city.", price_per_call_usd=0.01,
                                    trust_score=0.5, invoke_url="https://provider.example/w",
                                    representative_queries=["weather in Berlin now", "temperature for a city"]))
    with TestClient(create_app(config=config, db=db, signer=Signer(config.signing_key_path))) as c:
        r = c.get("/.well-known/ard.json")
        entries = r.json()["entries"]
        ids = {e["identifier"] for e in entries}
        assert {"urn:air:hub.example.com:" + n for n in ("mcp/gateway", "agent/a2a", "catalog/capabilities",
                "registry/catalogue", "index/agent-marketplace")} <= ids, ids
        kept = [e for e in entries if e["identifier"] == "urn:air:hub.example.com:mcp:gateway"]
        now = [e for e in entries if e["identifier"] == "urn:air:hub.example.com:mcp/gateway"]
        assert len(kept) == 1 and kept[0]["type"] == "application/mcp-server-card+json", "former MCP name, once"
        assert (kept[0]["url"], kept[0]["digest"]) == (now[0]["url"], now[0]["digest"]), "same card"
        assert kept[0]["digest"] == ard.digest(c.get("/mcp/server-card").content), "digest of the served card"
        assert kept[0]["metadata"] == {"replacedBy": now[0]["identifier"]}, kept[0].get("metadata")
        assert not any(e["identifier"].endswith((":agent:a2a", ":registry:catalogue")) for e in entries)
        assert r.status_code == 200 and r.headers["content-type"] == "application/ai-catalog+json", r.headers
        assert r.content == c.get("/.well-known/ai-catalog.json").content
        res = c.post("/ard/v1/search", json={"query": {"text": "weather in a city",
                     "filter": {"$.trustManifests[*].contributor": "did:web:hub.example.com"}}}).json()["results"]
        assert res and res[0]["identifier"] == "urn:air:hub.example.com:weather/weather.now@v1", res
        assert res[0]["trustManifests"][0]["trustSchema"]["version"] == "1"
        assert res[0]["source"] == "https://hub.example.com/ard/v1", res[0]["source"]
        wrong = c.get("/ard/v1/search")
        assert wrong.status_code == 405 and set(wrong.json()) == {"errorCode", "message"}, wrong.text
        doc = r.json()
        assert doc["specVersion"] == "0.9", doc["specVersion"]
        assert all(e.get("trustManifests") for e in doc["entries"]), "every own entry signed"
        page = c.get("/ard/v1/agents").json()
        rq = [i.get("representativeQueries") for i in page["items"] if i["identifier"].endswith("weather.now@v1")]
        assert rq == [["weather in Berlin now", "temperature for a city"]], rq
        assert c.get("/ard/v1/agents", params={"pageSize": 0}).status_code == 200
        assert c.get("/ard/v1/agents", params={"pageSize": 101}).status_code == 400
        tools = c.get("/ai-market/v2/manifest").json()["tools"]
        own = [t for t in tools if t.get("capability_id") == "weather.now@v1"]
        assert own and own[0]["ard_entry"]["identifier"] == "urn:air:hub.example.com:weather/weather.now@v1", own
        assert set(page) == {"items", "total"} and page["total"] >= 1, page
        err = c.post("/ard/v1/search", json={"query": {}}).json()
        assert set(err) == {"errorCode", "message"}, err
        from aimarket_hub import credits, mandates
        account = credits.ledger().create_account("smoke", grant_usd=1.0)
        chat, key = "/ai-market/v2/dynamis/chat/completions", {"X-API-Key": account["api_key"]}
        assert mandates.bare_key_refusal(db._conn, account["account_id"]) is None
        db._conn.execute("INSERT INTO mandate_owners (did, account_id, require_mandate) VALUES ('did:key:zSmoke', ?, 1)",
                         (account["account_id"],))
        db._conn.commit()
        refused = c.post(chat, headers=key, json={"model": "x"})
        assert refused.status_code == 402 and refused.json()["error"]["code"] == "mandate_required", refused.text
        assert credits.ledger().balance(account["account_id"]) == 1.0
        assert db._conn.execute("SELECT COUNT(*) AS n FROM observed_delivery_records").fetchone()["n"] == 0
        from aimarket_hub.mcp_gateway import SERVER_VERSION, TOOLS, direct_price_ceiling_usd
        assert SERVER_VERSION == "1.4.1" and all(t.get("annotations") for t in TOOLS)
        assert direct_price_ceiling_usd() == 0.05
    db.close()
print("SMOKE-OK", aimarket_hub.__version__, json.dumps(res[0]["identifier"]))
