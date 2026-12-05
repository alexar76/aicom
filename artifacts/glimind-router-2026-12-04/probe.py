"""One reading of Glimind's agent router for the six tasks our door tools cover.

    python3 probe.py            # writes readings/<UTC time>.json

Each task goes to GET https://glimind.com/v1/route?task=<task>&fallbacks=5 once, keyless (the preview allows a few
premium calls a day per address; never run this from a second host to get round that). The reading stores the raw
answers and, per task, whether any dev.modelmarket server is the pick or among the fallbacks. Run once a day.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

TASKS = ["validate EU VAT number", "look up a company LEI", "check if an npm package is malicious",
         "domain RDAP whois lookup", "current weather for a city", "sanctions screening of a name"]
UA = "aimarket-router-probe/1 (+https://modelmarket.dev)"


def ours(obj) -> list[str]:
    found = []
    def walk(x):
        if isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
        elif isinstance(x, str) and ("dev.modelmarket" in x or "modelmarket.dev" in x):
            found.append(x)
    walk(obj)
    return sorted(set(found))


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-reading/v1", "at": now.isoformat().replace("+00:00", "Z"), "tasks": []}
    for task in TASKS:
        url = "https://glimind.com/v1/route?" + urllib.parse.urlencode({"task": task, "fallbacks": 5})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"user-agent": UA}), timeout=60) as r:
                status, body = r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            status, body = e.code, json.loads(e.read() or b"null")
        out["tasks"].append({"task": task, "status": status, "ours": ours(body), "answer": body})
        print(f"{status} {task}: {ours(body) or '-'}", file=sys.stderr)
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + ".json")
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(out, indent=1) + "\n")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
