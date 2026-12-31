"""Offline, inside the image: a hub that needs product_id and refuses with 402, and one that serves the work as `result`."""
import asyncio, json, httpx
from momus.targets.base import ProbeContext, SafeHttpClient
from momus.targets.hub import HubTarget
def hub(status, body):
    def answer(req):
        if req.url.path.endswith("/manifest"):
            return httpx.Response(200, json={"tools": [{"capability_id": "a@v1", "product_id": "pa", "source_hub": "local", "price_per_call_usd": 0.05}]})
        return httpx.Response(status, json=body) if json.loads(req.content).get("product_id") else httpx.Response(422, json={"detail": "product_id"})
    return httpx.MockTransport(answer)
async def probe(status, body):
    c = SafeHttpClient("http://h", transport=hub(status, body)); t = HubTarget("h", "http://h"); ctx = ProbeContext(client=c)
    r, = await t.strategies()[0].run(t, ctx, await t.discover(ctx)); await c.aclose()
    return r.outcome.value, r.severity.value, r.status_code
got = [asyncio.run(probe(402, {})), asyncio.run(probe(200, {"success": True, "result": 1})), asyncio.run(probe(503, {}))]
assert got == [("no_finding", "info", 402), ("finding", "high", 200), ("inconclusive", "info", 503)], got
print("SMOKE-OK", got)
