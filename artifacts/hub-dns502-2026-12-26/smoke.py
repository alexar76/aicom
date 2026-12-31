"""Smoke test for the slow-DNS fix (f34202a83), run inside the new image or venv, offline.

A local listing whose provider name resolves too slowly must answer 502 "Provider unreachable" with the buyer's
hold released, not a 500; the federated branch must catch the same DNSCheckTimeout (read from its source, since a
peer needs more setup than a smoke). Passes on the new code, fails on 3.26.9 as it ran on 26 December.
"""
import inspect
import os
import sys
import tempfile
import threading

os.chdir(tempfile.mkdtemp())
for name in [k for k in os.environ if k.startswith(("AIMARKET_", "AIFACTORY_", "DATABASE_URL"))]:
    del os.environ[name]
os.environ.update({"AIMARKET_AUTO_CRAWL": "0", "AIMARKET_FEDERATION_ASSAY": "0",
                   "AIMARKET_CREDITS_ENABLED": "1", "AIFACTORY_CRYPTO_ENABLED": "0"})

import aimarket_hub
from aimarket_hub import crawler, credits, dns_limits
from aimarket_hub.api import create_app
from aimarket_hub.config import HubConfig
from aimarket_hub.database import HubDatabase
from aimarket_hub.hub_routes.invoke_parts import federated_delivery
from aimarket_hub.models import Capability
from aimarket_hub.signing import Signer
from fastapi.testclient import TestClient

assert aimarket_hub.__version__ == "3.26.9", aimarket_hub.__version__
src = inspect.getsource(federated_delivery._fed_call_peer)
assert "except DNSCheckTimeout" in src and "except DNSCheckBusy" in src, "federated branch lets DNSCheckTimeout through"

release = threading.Event()
crawler._url_is_safe = lambda _url: (release.wait(5), True)[1]
dns_limits._slots = threading.BoundedSemaphore(4)
dns_limits.DEFAULT_DNS_TIMEOUT_S = 0.05

with tempfile.TemporaryDirectory() as tmp:
    config = HubConfig()
    config.hub_url = "https://hub.example.com"
    config.db_path = os.path.join(tmp, "hub.db")
    config.signing_key_path = os.path.join(tmp, "hub.key")
    db = HubDatabase(config.db_path)
    db.upsert_capability(Capability(capability_id="loc.x@v1", product_id="loc-x", name="x", price_per_call_usd=0.01,
                                    source_hub="local", invoke_url="https://provider.example.com/invoke",
                                    trust_score=0.9))
    try:
        with TestClient(create_app(config=config, db=db, signer=Signer(config.signing_key_path)),
                        raise_server_exceptions=False) as c:
            ledger = credits.CreditsLedger(db._conn)
            made = ledger.create_account("buyer", grant_usd=1.0, grant_note=credits.OPERATOR_GRANT_NOTE)
            r = c.post("/ai-market/v2/invoke", headers={"X-API-Key": made["api_key"]},
                       json={"product_id": "loc-x", "capability_id": "loc.x@v1", "source_hub": "local", "input": {}})
            assert r.status_code == 502 and "Provider unreachable" in r.text, (r.status_code, r.text[:200])
            assert abs(ledger.balance(made["account_id"]) - 1.0) < 1e-9, ledger.balance(made["account_id"])
            holds = [row["status"] for row in db._conn.execute("SELECT status FROM credit_holds").fetchall()]
            assert holds == ["released"], holds
    finally:
        release.set()
    db.close()
print("SMOKE-OK", aimarket_hub.__version__, "dns502")
sys.stdout.flush()
