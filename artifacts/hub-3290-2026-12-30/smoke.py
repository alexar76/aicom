"""smoke.py — hub 3.29.0, offline, from stdin in the image (or a venv's python). Prints SMOKE-OK on success.

A real hub application on a temporary database sells one listing with an output schema. Its 402 must carry the schema in
the body, a statement that verifies under the hub's published key for that schema and that nonce, the x402 offer payload
with its eight fields only, and a PAYMENT-REQUIRED header without the statement. On 3.28.1 the module does not exist.
"""
import base64
import json
import os
import tempfile

T = tempfile.mkdtemp()
PAY = "0x" + "12" * 20
for name in [n for n in os.environ if n.startswith("AIMARKET_")]:
    del os.environ[name]
os.environ.update(AIMARKET_X402_ACCEPT="1", AIMARKET_X402_PAY_TO=PAY, AIMARKET_X402_CHAIN="base", AIMARKET_ORACLE_FAMILY_URL="off",
                  AIMARKET_AUTO_CRAWL="0", AIMARKET_DB_PATH=T + "/hub.db", HOME=T)
os.chdir(T)

import aimarket_hub
from aimarket_hub import x402_offer_receipt as offer
from aimarket_hub import x402_output_terms as terms
from aimarket_hub.api import create_app
from aimarket_hub.config import HubConfig
from aimarket_hub.database import HubDatabase
from aimarket_hub.models import Capability
from aimarket_hub.signing import Signer
from fastapi.testclient import TestClient

assert aimarket_hub.__version__ == "3.29.0", aimarket_hub.__version__
SCHEMA = {"type": "object", "required": ["answer"], "properties": {"answer": {"type": "number", "minimum": 0.5}}}
config = HubConfig()
config.db_path, config.signing_key_path = T + "/hub.db", T + "/key"
db = HubDatabase(config.db_path)
db.upsert_capability(Capability(capability_id="x.pay@v1", product_id="x-pay", name="x", price_per_call_usd=0.02, source_hub="local",
                                prompt_template='{"answer": 1}', output_schema=SCHEMA))
client = TestClient(create_app(config=config, db=db, signer=Signer(config.signing_key_path)))
r = client.post("/ai-market/v2/invoke", json={"product_id": "x-pay", "capability_id": "x.pay@v1", "input": {}, "source_hub": "local"})
body = r.json()
assert r.status_code == 402 and body["accepts"][0]["outputSchema"] == SCHEMA, body
key = base64.b64decode(client.get("/.well-known/ai-market.json").json()["signer_public_key"])
token = body["extensions"][terms.EXTENSION]["info"]["terms"]["signature"]
assert terms.verify(token, key, output_schema=SCHEMA, payment_nonce=body["nonce"])["valid"]
assert not terms.verify(token, key, output_schema={}, payment_nonce=body["nonce"])["valid"]
header = json.loads(base64.b64decode(r.headers["PAYMENT-REQUIRED"]))
assert terms.EXTENSION not in header["extensions"]
signed = offer.jws_verify(header["extensions"][offer.EXTENSION]["info"]["offers"][0]["signature"], key)
assert len(signed) == 8, signed
print("SMOKE-OK 3.29.0 terms")
