"""Glimind's router asked the same six tasks in eight phrasings each (48 calls).

    python3 phrasings.py            # writes readings/<UTC time>-phrasings8.json, prints a summary

Started 2026-12-12 after two DEV comments on the router post asked whether the npm hit held and how much of the
result is query wording. The LEI and sanctions descriptions are then rewritten; VAT, npm, RDAP and weather are left
as they are and serve as the control for the router's own drift between two readings.

Uses the free Glimind API key in ~/.config/glimind/api-key (POST /v1/keys, no email; 1,000 calls a month).
Never prints it. Python's default user agent gets 403 from Glimind; this script sends its own.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

PHRASINGS = {
    "vat": ["validate EU VAT number", "check if a VAT ID is valid", "verify a European VAT number with VIES",
            "is this EU VAT number valid", "VAT number lookup", "check a supplier's VAT registration",
            "validate a German VAT ID", "VIES VAT check"],
    "lei": ["look up a company LEI", "find the Legal Entity Identifier of a company", "GLEIF LEI record lookup",
            "who owns this LEI", "get the LEI for a company name", "verify an LEI code",
            "find the parent company of a legal entity", "company registration details by LEI"],
    "npm": ["check if an npm package is malicious", "is this npm package safe to install",
            "detect typosquatting in a PyPI package", "check a package before pip install",
            "is this package a typosquat", "supply chain check for a dependency",
            "verify an npm package exists before installing", "scan a Python package for malware"],
    "rdap": ["domain RDAP whois lookup", "who registered this domain", "RDAP lookup for a domain name",
             "when does this domain expire", "whois lookup", "how old is this domain",
             "domain registration date", "find the registrar of a domain"],
    "weather": ["current weather for a city", "what is the weather in Berlin right now",
                "temperature and wind at a place", "current weather at coordinates", "weather now",
                "is it raining in London", "current temperature", "live weather conditions at a location"],
    "sanctions": ["sanctions screening of a name", "is this person on a sanctions list",
                  "check a crypto wallet address against OFAC sanctions", "screen a company against sanctions lists",
                  "OFAC SDN check", "is this wallet sanctioned", "check a name against EU and UK sanctions lists",
                  "AML sanctions check for a customer"],
}
UA = "aimarket-router-probe/1 (+https://modelmarket.dev)"


def slots(answer: dict) -> list[dict]:
    return [s for s in [answer.get("chosen"), *answer.get("fallbacks", [])] if s]


def main() -> int:
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-phrasings/v2", "at": now.isoformat().replace("+00:00", "Z"), "tasks": []}
    for group, tasks in PHRASINGS.items():
        for task in tasks:
            url = "https://glimind.com/v1/route?" + urllib.parse.urlencode({"task": task, "fallbacks": 5})
            req = urllib.request.Request(url, headers={"user-agent": UA, "authorization": f"Bearer {key}"})
            status, body = 0, None
            for _ in range(3):
                try:
                    with urllib.request.urlopen(req, timeout=90) as r:
                        status, body = r.status, json.loads(r.read())
                    break
                except urllib.error.HTTPError as e:
                    status, body = e.code, json.loads(e.read() or b"null")
                    break
                except (TimeoutError, urllib.error.URLError) as e:
                    status, body = 0, {"error": str(e)}
                    time.sleep(5)
            hits = [i for i, s in enumerate(slots(body or {})) if "modelmarket" in s.get("serverName", "")]
            out["tasks"].append({"group": group, "task": task, "status": status, "ours": hits, "answer": body})
            print(f"{group:9} {status} {task[:60]:60} {hits[0] if hits else '-'}", file=sys.stderr)
            time.sleep(0.7)
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + "-phrasings8.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for group in PHRASINGS:
        rows = [t for t in out["tasks"] if t["group"] == group]
        print(f"{group:9} listed {sum(bool(t['ours']) for t in rows)}/{len(rows)}, "
              f"pick {sum(t['ours'][:1] == [0] for t in rows)}, errors {sum(t['status'] != 200 for t in rows)}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
