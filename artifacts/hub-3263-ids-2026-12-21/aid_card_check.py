"""aid_card_check.py — the AID interop tester's "card-digest" check (agentcommunity/agent-identity-discovery,
packages/web/src/lib/interop/modelmarket.ts, checkLiveCard), replayed against modelmarket.dev from outside.

Exactly one entry in /.well-known/ard.json with identifier urn:air:modelmarket.dev:mcp:gateway, of type
application/mcp-server-card+json, url https://modelmarket.dev/mcp/server-card and a sha256 digest equal to the served
card's bytes, whose remotes list streamable-http https://modelmarket.dev/mcp. Also prints the current entry's id.
"""
import hashlib, json, re, urllib.request
UA = {"User-Agent": "aid-card-check/1.0", "Cache-Control": "no-cache"}
get = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20).read()
entries = json.loads(get("https://modelmarket.dev/.well-known/ard.json"))["entries"]
pinned = [e for e in entries if e["identifier"] == "urn:air:modelmarket.dev:mcp:gateway"]
assert len(pinned) == 1, f"{len(pinned)} entries carry the pinned identifier"
e = pinned[0]
assert e["type"] == "application/mcp-server-card+json" and e["url"] == "https://modelmarket.dev/mcp/server-card", e
assert re.fullmatch(r"sha256:[0-9a-f]{64}", e.get("digest", "")), e.get("digest")
card = get(e["url"])
assert "sha256:" + hashlib.sha256(card).hexdigest() == e["digest"], "card-digest-mismatch"
urls = [r.get("url") for r in json.loads(card).get("remotes", []) if r and r.get("type") == "streamable-http"]
assert "https://modelmarket.dev/mcp" in urls, urls
cards = [x["identifier"] for x in entries if x["type"] == "application/mcp-server-card+json"]
print("AID-CARD-OK", "server-card entries:", cards)
