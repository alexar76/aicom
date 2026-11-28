#!/usr/bin/env bash
# smoke.sh NEW_TAG — no network, throw-away key: the card for https://modelmarket.dev with the three featured skills is
# signed, verifies under the JWKS, fails when changed, holds no default a verifier would strip; api.py compiles.
set -euo pipefail
docker run --rm --network none -e AIMARKET_A2A_FEATURED_SKILLS=esim-quote,mcp-tool-history,sensor-reading \
  --entrypoint python "$1" -c '
import json
for p in ("/app/aimarket_hub/api.py", "/app/aimarket_hub/hub_routes/agents.py"):
    compile(open(p).read(), p, "exec")
from aimarket_hub import a2a
from aimarket_hub.signing import Signer
s = Signer("/tmp/smoke-key")
card = a2a.build_agent_card(hub_name="modelmarket.dev", hub_url="https://modelmarket.dev", hub_version="x",
                            invoke=True, push=True, featured=a2a.featured_skill_ids())
card = a2a.sign_agent_card(card, signer=s, hub_url="https://modelmarket.dev")
jwks = a2a.hub_jwks(signer=s, hub_url="https://modelmarket.dev")
assert a2a.verify_agent_card(card, jwks)
bad = json.loads(json.dumps(card)); bad["version"] += "1"
assert not a2a.verify_agent_card(bad, jwks)
ids = [k["id"] for k in card["skills"]]
assert ids == ["marketplace-search", "marketplace-invoke", "esim-quote", "mcp-tool-history", "sensor-reading"], ids
assert "required" not in card["capabilities"]["extensions"][0]
print("smoke ok", ids, json.loads(__import__("base64").urlsafe_b64decode(card["signatures"][0]["protected"] + "==")))
' 2>&1 | tail -1
