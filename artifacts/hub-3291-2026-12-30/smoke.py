"""smoke.py — hub 3.29.1, offline, from stdin in the image (or a venv's python). Prints SMOKE-OK on success.

The record of a filtered search holds only the fields sellers agreed to, for a route without a paid test and for one paid on
another network; a hub application starts and answers; two visitors get two stable trial ids at a neighbour hub. 3.29.0 fails.
"""
import os
import tempfile

T = tempfile.mkdtemp()
for name in [n for n in os.environ if n.startswith("AIMARKET_")]:
    del os.environ[name]
os.environ.update(AIMARKET_ORACLE_FAMILY_URL="off", AIMARKET_AUTO_CRAWL="0", AIMARKET_DB_PATH=T + "/hub.db", HOME=T)
os.chdir(T)

import aimarket_hub
from aimarket_hub import observed_sellers as obs
from aimarket_hub import peer_routing
from aimarket_hub.api import create_app
from aimarket_hub.config import HubConfig
from aimarket_hub.database import HubDatabase
from aimarket_hub.signing import Signer
from fastapi.testclient import TestClient

AGREED = {"by", "state", "network", "check", "read_at", "record_age_s", "rules_version", "evidence_age", "delivery",
          "verified_pay_to_on_network"}
route = {"url": "https://seller.example/x", "method": "GET", "network": "eip155:1", "pay_to": "0x" + "1" * 40}
for extra in ({"not_in_catalog": True}, {"not_in_catalog": False, "network_unmatched": True}):
    out = obs._delivery_record_public(route, record={**extra, "network": "eip155:1", "rules_version": "r"}, state="no_paid_test",
                                      read_at="2026-12-30T08:00:00.000Z", now=1798617600.0)
    assert out["state"] == "no_paid_test" and set(out) <= AGREED, sorted(set(out) - AGREED)
assert not obs.delivery_floor_enabled()
one, two = (peer_routing.federation_visitor_for_caller("https://hub.example", v * 24) for v in "ab")
assert one != two and one == peer_routing.federation_visitor_for_caller("https://hub.example", "a" * 24)
assert aimarket_hub.__version__ == "3.29.1", aimarket_hub.__version__
config = HubConfig()
config.db_path, config.signing_key_path = T + "/hub.db", T + "/key"
client = TestClient(create_app(config=config, db=HubDatabase(config.db_path), signer=Signer(config.signing_key_path)))
assert client.get("/ai-market/v2/health").json()["version"] == "3.29.1"
assert client.get("/ai-market/v2/search", params={"intent": "weather", "limit": 5}).status_code == 200
print("SMOKE-OK 3.29.1 fields")
