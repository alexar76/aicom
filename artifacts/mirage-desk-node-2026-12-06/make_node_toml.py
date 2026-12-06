"""Write node.toml for desk.mirage.fyi from what its routes publish, without paying anything.

For every route in https://desk.mirage.fyi/ (the root listing) it reads:
- the free 400 that a call without parameters answers (`missing` = the required parameters);
- the unpaid 402 for the route's own example request: price (Base USDC, atomic units), description, and the input
  schema from the x402 Bazaar extension.

  python3 make_node_toml.py > node.toml     # needs network; prints a short check to stderr

The output is a starting point for the desk's operator: `upstream` must be set to where their API listens.
"""
import base64, json, sys, time, urllib.error, urllib.request

BASE = "https://desk.mirage.fyi"
UA = {"User-Agent": "aimarket-node-config-check (+https://modelmarket.dev)", "Content-Type": "application/json"}


def call(method, url, body=None):
    data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
    req = urllib.request.Request(url, method=method, headers=UA, data=data)
    try:
        r = urllib.request.urlopen(req, timeout=25)
        return r.status, dict(r.headers), r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read().decode("utf-8", "replace")


def toml_str(s):
    return json.dumps(s, ensure_ascii=False)


def toml_inline(v):
    if isinstance(v, dict):
        return "{ " + ", ".join(f"{k if k.replace('_', '').isalnum() else toml_str(k)} = {toml_inline(x)}" for k, x in v.items()) + " }"
    if isinstance(v, list):
        return "[" + ", ".join(toml_inline(x) for x in v) + "]"
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return repr(v)
    return toml_str(v)


root = json.loads(call("GET", BASE + "/")[2])
caps = []
for key, listed in root["endpoints"].items():
    method, rest = key.split(" ", 1)
    path = rest.split("?")[0].split("[")[0]
    st, h, b = call(method, BASE + path)
    required, example = [], None
    if st == 400:
        j = json.loads(b)
        required, example = list(j.get("missing") or []), j.get("example_request")
        st, h, b = call(example.get("method", method), example["url"], example.get("body")) if example else (st, h, b)
    if st != 402 or not (h.get("payment-required") or h.get("Payment-Required")):
        sys.exit(f"{key}: expected an unpaid 402, got {st}")
    terms = json.loads(base64.b64decode(h.get("payment-required") or h.get("Payment-Required")))
    base = next(a for a in terms["accepts"] if a["network"] == "eip155:8453")
    price = int(base["amount"]) / 1e6
    if abs(price - float(listed.strip("$"))) > 1e-9:
        sys.exit(f"{key}: 402 asks {price}, listing says {listed}")
    schema = (((terms.get("extensions") or {}).get("bazaar") or {}).get("schema") or {})
    inp = ((schema.get("properties") or {}).get("input") or {}).get("properties") or {}
    params = (inp.get("queryParams") or inp.get("body") or {})
    props = dict(params.get("properties") or {})
    for r in required:
        props.setdefault(r, {"type": "string"})
    input_schema = {"type": "object", "properties": props}
    if required:
        input_schema["required"] = required
    name = path.strip("/").replace("/", "-")
    desc = (terms.get("resource") or {}).get("description", "")
    if len(desc) > 400:  # cut at the last sentence end inside 400 characters, never mid-word
        cut = desc[:400].rfind(". ")
        desc = desc[: cut + 1] if cut > 80 else desc[:400].rsplit(" ", 1)[0] + "…"
    caps.append({"id": f"mirage.{name}@v1", "description": desc,
                 "price_usd": price, "method": method, "path": path, "input_schema": input_schema})
    print(f"ok {method} {path} ${price} required={required}", file=sys.stderr)
    time.sleep(0.3)

print('''# node.toml for desk.mirage.fyi — generated from the routes' own unpaid 400/402 answers by make_node_toml.py
# (aimarket-hub, run 2026-12-06). Prices are the Base USDC asks; the node passes your 402 through unchanged,
# so Arbitrum buyers still see your Arbitrum offer. Set `upstream` to where your Express app listens.
name = "Mirage Desk"
description = "x402 desk by Mirage: EVM address dossiers, pre-pay checks, x402 flow, GPU spot prices, agent briefs."
url = "https://desk.mirage.fyi"
upstream = "http://127.0.0.1:3000"   # CHANGE: your API as Caddy reaches it today
''')
for c in caps:
    print("[[capability]]")
    print(f"id = {toml_str(c['id'])}")
    print('product = "mirage-desk"')
    print(f"description = {toml_str(c['description'])}")
    print(f"price_usd = {c['price_usd']!r}")
    print(f"method = {toml_str(c['method'])}")
    print(f"path = {toml_str(c['path'])}")
    print(f"input_schema = {toml_inline(c['input_schema'])}")
    print()
