#!/usr/bin/env python3
"""Verify the deployed public surfaces and exercise the installed HISTOR lookup."""

import hashlib
import json
import sys
import time
import urllib.request

ENDPOINT = "https://modelmarket.dev/tools/mcp/security"
RECORDS = {
    "histor_check": ("histor-check", "9b20da03-8a1d-4d72-905a-2ae5bd9b54c4"),
    "warden_scan": ("warden-scan", "704f9235-b57e-4ece-9cb9-2cab488533b4"),
}
LABEL = "/api/v1/labels/urn:uuid:4f5dea99-f853-47f9-81ac-77585365fab9"
PROOF = LABEL + "/proof?tree_size=4340550"


def fetch(base, path):
    with urllib.request.urlopen(base + path, timeout=10) as response:
        return response.read()


def links():
    return [
        {"tool": tool, "method": "POST", "provider": "vet402", "url": f"https://modelmarket.dev/x402/{route}",
         "recordUrl": f"https://vet402.com/observatory/e/{record}"}
        for tool, (route, record) in RECORDS.items()
    ]


def gateway(base):
    document = json.loads(fetch(base, "/x402/openapi.json"))
    assert document["servers"][0]["url"] == "https://modelmarket.dev"
    for tool, (route, _) in RECORDS.items():
        operation = document["paths"][f"/x402/{route}"]["post"]
        assert operation["x-modelmarket-mcp-tools"] == [{"endpoint": ENDPOINT, "tool": tool}], tool
        assert "402" in operation["responses"], route
        print(f"OpenAPI {tool} → POST /x402/{route}")


def histor(base):
    before = {
        LABEL: "2f79023593af4ceff4df3762c2f9c67f42431cba727b4e8ea43a819e6e37cc8b",
        PROOF: "3d8b2c25711779d8467af44f9eef034a9a46755b58736768f8b8c89669f4425c",
    }
    for _ in range(12):
        change = json.loads(fetch(base, "/api/v1/changes/266802"))
        if change.get("deliveryLinks") == links()[:1]:
            break
        time.sleep(2)
    else:
        raise AssertionError("histor_check delivery link did not appear")
    assert change["endpoint"] == ENDPOINT and change["id"] == 266802
    server = json.loads(fetch(base, "/api/v1/servers/15a674f0502e8fdc"))
    assert any(row["id"] == 266802 and row["deliveryLinks"] == links()[:1] for row in server["changes"])
    for path, digest in before.items():
        assert hashlib.sha256(fetch(base, path)).hexdigest() == digest, path
    print("HISTOR change 266802 and server page API: exact histor_check link; label and pinned proof match baseline")


def installed():
    import httpx
    from histor.delivery_links import DeliveryLinks, _record_url

    cache = DeliveryLinks()
    with httpx.Client(timeout=8) as client:
        assert cache.refresh(client)
        change = {"endpoint": ENDPOINT, "summary": {"added": list(RECORDS), "modified": []}}
        assert cache.decorate([change])[0]["deliveryLinks"] == links()
        for expected in links():
            url = expected["url"]
            for wrong_url, method in ((url, "GET"), (url + "-no-such-route", "POST")):
                response = client.get("https://vet402.com/api/v1/check", params={"url": wrong_url, "method": method})
                response.raise_for_status()
                assert _record_url(response.json(), url, "POST") is None
            print(f"Installed HISTOR canary: {expected['tool']} → POST {url} → {expected['recordUrl']}; "
                  "wrong method and URL omitted")


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    {"gateway": gateway, "histor": histor, "installed": installed}[mode](*args)
