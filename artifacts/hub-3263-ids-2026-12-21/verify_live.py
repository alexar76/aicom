"""verify_live.py HUB_URL... — check live hubs as an ARD 1.0 client would, from outside.

For each hub: the well-known document (both names, same bytes, application/ai-catalog+json, valid ArdManifest),
pinned digests against the served bytes, every trust manifest verified under the hub's served did:web document
(aimarket_hub.ai_catalog.endorsement_problem), a search (results valid ArdEntry minus score/source, publisher
manifests verified, descriptor digests), GET /agents ({items, total}) and an error ({errorCode, message}).
Run with the hub's virtualenv from the aimarket-hub folder. Exit 1 when any check fails.
"""
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

from aimarket_hub import ai_catalog, ard
from jsonschema import Draft202012Validator

SCHEMA = json.loads((Path("docs/ard-conformance/ard-1.0/ard-entry.schema.json")).read_text())
ENTRY = Draft202012Validator({**SCHEMA, "$ref": "#/$defs/ArdEntry"})
MANIFEST = Draft202012Validator({**SCHEMA, "$ref": "#/$defs/ArdManifest"})
UA = {"User-Agent": "aimarket-ard-verify/1.0"}


def fetch(url, body=None):
    request = urllib.request.Request(url, data=json.dumps(body).encode() if body is not None else None,
                                     headers={**UA, **({"Content-Type": "application/json"} if body is not None else {})})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return response.status, response.headers.get("content-type", ""), response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers.get("content-type", ""), error.read()


_DIDS: dict = {}


def publisher_did(domain):
    """did:web:<domain> resolved at its origin (cached)."""
    if domain not in _DIDS:
        s, _t, body = fetch(f"https://{domain}/.well-known/did.json")
        _DIDS[domain] = json.loads(body) if s == 200 else None
    return _DIDS[domain]


def check(hub):
    hub = hub.rstrip("/")
    origin = "/".join(hub.split("/")[:3])
    fails, oks = [], 0

    def ok(cond, what):
        nonlocal oks
        if cond:
            oks += 1
        else:
            fails.append(what)
        return cond

    s1, t1, ardb = fetch(hub + "/.well-known/ard.json")
    s2, _t2, catb = fetch(hub + "/.well-known/ai-catalog.json")
    ok(s1 == 200 and t1.startswith("application/ai-catalog+json"), f"ard.json {s1} {t1}")
    ok(ardb == catb, "ard.json and ai-catalog.json differ")
    try:
        doc = json.loads(ardb)
    except ValueError:
        return [f"{hub}: ard.json is not JSON"], oks
    ok(not list(MANIFEST.iter_errors(doc)), "well-known document is not a valid ArdManifest")
    _s, _t, didb = fetch(origin + "/.well-known/did.json")
    did_doc = json.loads(didb) if _s == 200 else None
    host = hub.split("//", 1)[1].split("/", 1)[0]
    for e in doc.get("entries", []):
        if "digest" in e:
            _s, _t, body = fetch(e["url"])
            ok(e["digest"] == "sha256:" + hashlib.sha256(body).hexdigest(), f"digest of {e['url']}")
        for m in e.get("trustManifests", []):
            if m.get("contributor") == "did:web:" + ard.urn_publisher(e["identifier"]):
                ok(ai_catalog.endorsement_problem(e, m, did_doc) == "", f"manifest of {e['identifier']}: "
                   + ai_catalog.endorsement_problem(e, m, did_doc))
    s, _t, body = fetch(hub + ard.REGISTRY_PATH + "/search", {"query": {"text": "weather"}, "pageSize": 5})
    results = json.loads(body).get("results", []) if s == 200 else []
    ok(s == 200 and results, f"search {s}")
    for r in results:
        entry = {k: v for k, v in r.items() if k not in ("score", "source")}
        ok(not list(ENTRY.iter_errors(entry)), f"result {r.get('identifier')} is not a valid ArdEntry")
        ok(ard.urn_publisher(r["identifier"]) != "" or r["identifier"].startswith("http"), f"urn {r['identifier']}")
        publisher = ard.urn_publisher(r["identifier"])
        mine = [m for m in r.get("trustManifests", []) if m.get("contributor") == "did:web:" + publisher]
        if r["source"].rstrip("/") == hub + ard.REGISTRY_PATH and r["identifier"].startswith("urn:air:"):
            # A copied row keeps its publisher's urn:air entry (hub 3.26.0, ard_entry): the publisher signed it,
            # so an ARD client checks it with the publisher's DID, not the registry's.
            pub_doc = did_doc if publisher == host else publisher_did(publisher)
            ok(pub_doc is not None and mine and ai_catalog.endorsement_problem(entry, mine[0], pub_doc) == "",
               f"result {r['identifier']} publisher manifest (did:web:{publisher})")
    for r in results:
        ok(r["source"] == hub + ard.REGISTRY_PATH, f"source of {r['identifier']} is {r['source']}")
        # Another publisher's namespace is allowed only with that publisher's own signature (checked above).
        ok(not r["identifier"].startswith("urn:air:") or ard.urn_publisher(r["identifier"]) == host
           or any(m.get("contributor") == "did:web:" + ard.urn_publisher(r["identifier"])
                  for m in r.get("trustManifests", [])),
           f"{r['identifier']} names another publisher's namespace without its signature")
    s405, _t, b405 = fetch(hub + ard.REGISTRY_PATH + "/search")
    ok(s405 == 405 and set(json.loads(b405)) == {"errorCode", "message"}, f"wrong method {s405}")
    for r in results[:2]:
        _s, _t, body = fetch(r["url"])
        ok(r["digest"] == "sha256:" + hashlib.sha256(body).hexdigest(), f"descriptor digest {r['url']}")
    s, _t, body = fetch(hub + ard.REGISTRY_PATH + "/agents?pageSize=3")
    page = json.loads(body) if s == 200 else {}
    ok(s == 200 and {"items", "total"} <= set(page) and len(page["items"]) <= 3, f"agents {s} {sorted(page)[:4]}")
    for item in page.get("items", []):
        ok(not list(ENTRY.iter_errors(item)), f"list item {item.get('identifier')} is not a valid ArdEntry")
    s, t, body = fetch(hub + ard.REGISTRY_PATH + "/search", {"query": {}})
    ok(s == 400 and set(json.loads(body)) == {"errorCode", "message"}, f"error {s} {t}")
    return [f"{hub}: {f}" for f in fails], oks


if __name__ == "__main__":
    bad = False
    for hub in sys.argv[1:]:
        fails, oks = check(hub)
        print(("OK  " if not fails else "FAIL"), hub, f"{oks} checks passed", "" if not fails else f"{len(fails)} failed")
        for f in fails[:8]:
            print("     ", f)
        bad |= bool(fails)
    sys.exit(1 if bad else 0)
