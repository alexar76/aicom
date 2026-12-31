"""Offline, inside the image: the probe asks the hub's cheapest own capability, never one that acts, and still judges the answers."""
import asyncio, json, httpx
from momus.targets.base import ProbeContext, SafeHttpClient
from momus.targets.hub import HubTarget
def tool(cap, price, hub="local"):
    return {"capability_id": cap, "product_id": "p", "source_hub": hub, "price_per_call_usd": price}
TOOLS = [tool("gaia.actuate@v1", 0.001), tool("dear@v1", 0.1), tool("routed@v1", 0.001, "https://p.example"), tool("cheap@v1", 0.01)]
async def probe(status, body):
    asked = []
    def answer(req):
        if req.url.path.endswith("/manifest"):
            return httpx.Response(200, json={"tools": TOOLS})
        asked.append(json.loads(req.content)["capability_id"])
        return httpx.Response(status, json=body)
    c = SafeHttpClient("http://h", transport=httpx.MockTransport(answer)); t = HubTarget("h", "http://h"); ctx = ProbeContext(client=c)
    r, = await t.strategies()[0].run(t, ctx, await t.discover(ctx)); await c.aclose()
    return r.outcome.value, r.severity.value, asked
got = [asyncio.run(probe(402, {})), asyncio.run(probe(200, {"success": True, "result": 1})), asyncio.run(probe(503, {}))]
assert got == [("no_finding", "info", ["cheap@v1"]), ("finding", "high", ["cheap@v1"]),
               ("inconclusive", "info", ["cheap@v1", "dear@v1", "routed@v1"])], got
print("SMOKE-OK", got)
