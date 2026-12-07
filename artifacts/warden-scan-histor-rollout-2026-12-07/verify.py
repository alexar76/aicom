#!/usr/bin/env python3
"""Verify the public WARDEN description and wait for its signed HISTOR observation."""

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

HISTOR = "https://histor.modelmarket.dev"
ENDPOINT = "https://modelmarket.dev/tools/mcp/security"
TARGET = "15a674f0502e8fdc"
TOOL = "warden_scan"
PAID_URL = "https://modelmarket.dev/x402/warden-scan"
CURSOR = 271906


def fetch(url, data=None):
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(request, timeout=12) as response:
        return json.load(response)


def rpc(base, method, params=None):
    document = {"jsonrpc": "2.0", "id": 1, "method": method}
    if params is not None:
        document["params"] = params
    return fetch(base + "/tools/mcp/security", json.dumps(document).encode())["result"]


def snapshot(base, filename):
    Path(filename).write_text(json.dumps(rpc(base, "tools/list")["tools"]), encoding="utf-8")


def gateway(base, snapshot_file, description_file):
    before = json.loads(Path(snapshot_file).read_text(encoding="utf-8"))
    expected = Path(description_file).read_text(encoding="utf-8").strip()
    tool = next(tool for tool in before if tool["name"] == TOOL)
    assert tool["description"] != expected
    tool["description"] = expected
    assert rpc(base, "tools/list")["tools"] == before, "the tool list has additional changes"
    openapi = fetch(base + "/x402/openapi.json")
    for route, name in (("histor-check", "histor_check"), ("warden-scan", TOOL)):
        operation = openapi["paths"][f"/x402/{route}"]["post"]
        assert operation["x-modelmarket-mcp-tools"] == [{"endpoint": ENDPOINT, "tool": name}]
    scan = rpc(base, "tools/call", {
        "name": TOOL,
        "arguments": {
            "tools": [{"name": "get_weather", "description": "Return the forecast.",
                       "inputSchema": {"type": "object"}}],
        },
    })
    assert not scan.get("isError") and scan["structuredContent"]["verdict"]["allow"] is True
    print(f"Gateway {base}: only warden_scan.description changed; free scan and x402 bindings OK", flush=True)


def check_observation(change, expected):
    archived = fetch(HISTOR + "/api/v1/toolsets/" + urllib.parse.quote(change["to_toolset"], safe=""))
    if not any(t["name"] == TOOL and t["description"] == expected for t in archived):
        return None
    assert change["target_id"] == TARGET and change["endpoint"] == ENDPOINT
    changed = next(item for item in change["summary"]["modified"] if item["tool"] == TOOL)
    assert set(changed["fields"]) == {"description"}
    detail = fetch(HISTOR + f"/api/v1/changes/{change['id']}")
    server = fetch(HISTOR + f"/api/v1/servers/{TARGET}")
    public_row = next(row for row in server["changes"] if row["id"] == change["id"])
    links = [link for link in detail.get("deliveryLinks", []) if link["tool"] == TOOL]
    if not links:
        raise ValueError(f"change {change['id']} published, waiting for its vet402 link")
    evidence, = links
    assert evidence["provider"] == "vet402" and evidence["method"] == "POST" and evidence["url"] == PAID_URL
    assert evidence in public_row["deliveryLinks"]
    record = evidence["recordUrl"]
    assert re.fullmatch(r"https://vet402\.com/observatory/e/[0-9a-f-]{36}", record)
    query = urllib.parse.urlencode({"url": PAID_URL, "method": "POST"})
    vet = fetch(f"https://vet402.com/api/v1/check?{query}")
    assert vet["canonical_url"] == PAID_URL and vet["method"] == "POST"
    assert vet["record_url"] == record and vet["l1_purchases"]
    with urllib.request.urlopen(record, timeout=12) as page:
        assert page.status == 200 and page.geturl() == record
    label_id = detail["label_id"]
    proof = fetch(HISTOR + f"/api/v1/labels/{urllib.parse.quote(label_id, safe='')}/proof")
    return {
        "change": change["id"], "observed_at": change["observed_at"], "label": label_id,
        "leaf": proof["leafIndex"], "toolset": change["to_toolset"],
        "history": f"{HISTOR}/s/{TARGET}#change-{change['id']}",
        "api": f"{HISTOR}/api/v1/changes/{change['id']}", "delivery": evidence,
    }


def wait_for_change(description_file):
    expected = Path(description_file).read_text(encoding="utf-8").strip()
    cursor = CURSOR
    previous_error = None
    print(f"Watching public HISTOR changes after {cursor}", flush=True)
    while True:
        try:
            query = urllib.parse.urlencode({"watch": TARGET, "after": cursor, "limit": 50})
            data = fetch(HISTOR + f"/api/v1/changes?{query}")
            for change in data["changes"]:
                if any(item["tool"] == TOOL for item in change["summary"]["modified"]):
                    result = check_observation(change, expected)
                    if result:
                        print(json.dumps(result, indent=2), flush=True)
                        return
                cursor = change["id"]
            previous_error = None
        except (OSError, ValueError, KeyError, StopIteration, AssertionError) as error:
            message = f"{type(error).__name__}: {error}"
            if message != previous_error:
                print(message, flush=True)
                previous_error = message
        time.sleep(60)


if __name__ == "__main__":
    mode, *args = sys.argv[1:]
    {"snapshot": snapshot, "gateway": gateway, "wait": wait_for_change}[mode](*args)
