"""snapshot.py BASE_URL... — one line per hub: version, health, and the counts and statuses a roll must not change."""
import json
import sys
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

V2 = "/ai-market/v2"


def call(url, body=None):
    headers = {"User-Agent": "aicom-verify", "Accept": "application/json, text/event-stream"}
    if body is not None:
        headers["Content-Type"] = "application/json"
    try:
        req = urllib.request.Request(url, headers=headers, data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode(errors="replace")
    except Exception as e:  # noqa: BLE001
        return 0, repr(e)


def js(text):
    try:
        if text.startswith(("event:", "data:")):
            text = next(line[5:] for line in text.splitlines() if line.startswith("data:"))
        return json.loads(text)
    except Exception:  # noqa: BLE001
        return {}


def hub(base):
    out = {}
    h = js(call(base + V2 + "/health")[1])
    out["version"], out["status"] = h.get("version"), h.get("status")
    out["ready"] = [h.get("payment_ready"), h.get("pqc_ready"), h.get("database_backend")]
    out["manifest"] = len(js(call(base + V2 + "/manifest")[1]).get("tools", []))
    peers = js(call(base + V2 + "/federation/peers")[1])
    out["peers"] = len(peers.get("peers", peers if isinstance(peers, list) else []))
    s, t = call(base + "/mcp", {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    tools = js(t).get("result", {}).get("tools", [])
    out["mcp"] = [s, len(tools), sum(bool(x.get("annotations")) for x in tools)]
    out["codes"] = {p: call(base + p)[0] for p in ("/", "/pricing", "/.well-known/ard.json", "/.well-known/ai-market.json",
                    V2 + "/reputation/" + "x", V2 + "/account", "/openapi.json", "/mcp/server-card")}
    s, t = call(base + V2 + "/search", {"query": "weather", "limit": 5})
    out["search"] = [s, len(js(t).get("results", js(t).get("capabilities", [])))]
    plugs = js(call(base + V2 + "/plugins")[1])
    out["plugins"] = [plugs.get("count"), [x.get("version") for x in plugs.get("plugins", []) if x.get("name") == "aimarket-tee"]]
    out["observed"] = call(base + V2 + "/observed/invoke", {"url": "https://example.com/", "input": {}})[0]
    return base, out


if __name__ == "__main__":
    with ThreadPoolExecutor(6) as pool:
        for base, out in pool.map(hub, [u.rstrip("/") for u in sys.argv[1:]]):
            print(base, json.dumps(out))
