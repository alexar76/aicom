#!/usr/bin/env python3
"""Check /pricing and /openapi.json on live hubs, from outside.

    python3 verify_pricing.py [base url ...]

The page must state the terms the hub's own manifest and price list state at that moment, in five languages; pages and
files must be served and absent from the API document. hunt.modelmarket.dev shows only its API to the outside, so it is
checked on its host: verify_pricing.py http://127.0.0.1:9084. Exit 0 when every check passes on every hub.
"""
import html
import json
import re
import sys
import urllib.error
import urllib.request

HUBS = ["https://modelmarket.dev", "https://uni.modelmarket.dev", "https://hub.modelmarket.dev",
        "https://hub.attestedmemory.net", "https://independentai.network/hub"]
TITLES = {"en": "Prices and limits", "ru": "Цены и лимиты", "es": "Precios y límites", "fr": "Prix et limites", "zh": "价格与限制"}


def get(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "aicom-verify"}), timeout=30) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, ""


def usd(v):
    return f"{float(v):.6f}".rstrip("0").rstrip(".") or "0"


def check(base):
    bad, n = [], 0

    def ok(name, good):
        nonlocal n
        n += 1
        if not good:
            bad.append(name)

    m = json.loads(get(base + "/.well-known/ai-market.json")[1])
    prices = sorted(p["price_usd"] for p in json.loads(get(base + "/ai-market/v2/prices")[1])["prices"] if p["price_usd"])
    ok("version 3.26.7", m["hub_version"].endswith("3.26.7"))
    for lang, title in TITLES.items():
        status, page = get(f"{base}/pricing" + ("" if lang == "en" else f"?lang={lang}"))
        ok(f"{lang}: 200, title", status == 200 and f"<h1>{title}</h1>" in page and f'<html lang="{lang}">' in page)
        text = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(style|script).*?</\1>", " ", page)))
        ok(f"{lang}: filled", not re.search(r"\{[a-z_]+\}|<!--(HEAD|NAV|FOOTER)", page.split("</style>")[-1]))
        trial, keys = m["free_trial"], m["payment_rails"]["credits"]
        if trial["enabled"]:
            ok(f"{lang}: trial", str(trial["max_invokes_per_visitor"]) in text
               and all(c in text for c in trial["excluded_capabilities"]))
        if keys["enabled"] and keys["topup"]["enabled"]:
            ok(f"{lang}: top-up", all("$" + usd(keys["topup"][k]) in text for k in ("min_usd", "max_usd", "daily_usd")))
        if prices:
            ok(f"{lang}: price range", "$" + usd(prices[0]) in text and "$" + usd(prices[-1]) in text)
    ok("tools link only on the reference hub",
       ('href="/tools/"' in get(base + "/pricing")[1]) == (base == "https://modelmarket.dev"))
    paths = json.loads(get(base + "/openapi.json")[1])["paths"]
    for path in ("/hub-ui-i18n.json", "/assets/site.css", "/developers", "/start", "/hubs", "/examples"):
        ok(f"{path} served, not an operation", get(base + path)[0] == 200 and path not in paths)
    ok("no file among the operations", not [p for p in paths if re.search(r"\.(css|js|png|svg|ico|html)$", p)])
    ok("the calls are still there", "/ai-market/v2/invoke" in paths and "/ai-market/v2/search" in paths)
    ok("footer link", 'href="/pricing"' in get(base + "/start")[1])
    print(f"{'OK ' if not bad else 'BAD'} {base}: {n - len(bad)}/{n} checks, {len(paths)} paths", *bad, sep="\n    - " if bad else "")
    return not bad


sys.exit(0 if all([check(b.rstrip("/")) for b in (sys.argv[1:] or HUBS)]) else 1)
