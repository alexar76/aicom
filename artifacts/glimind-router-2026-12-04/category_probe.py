"""Does the caller's category move Glimind's ranking when nothing on the tool side changes? (24 calls)

    python3 category_probe.py        # writes readings/<UTC time>-category.json, prints a comparison

2026-12-12, from Abdullah Naseer's DEV question (category tags as a second hidden input). We cannot set a tool's
category: the registry entry has no field for it and Glimind assigns topics from its own taxonomy (the 40 names of
GET /v1/benchmark). The router takes a category from the caller instead (GET /v1/route?task=…&category=…, and every
answer carries categoryIgnored). So tool, wording and phrasings are held fixed and only the caller's category varies:
none, a matching one (compliance) and an unrelated one (media). The three conditions are interleaved per phrasing,
so the router's own drift cannot separate them.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

from visibility import ask, slots

PHRASINGS = ["sanctions screening of a name", "is this person on a sanctions list", "OFAC SDN check",
             "is this wallet sanctioned", "look up a company LEI", "who owns this LEI",
             "get the LEI for a company name", "GLEIF LEI record lookup"]
CONDITIONS = [None, "compliance", "media"]


def main() -> int:
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-category/v1", "at": now.isoformat().replace("+00:00", "Z"), "rows": []}
    for task in PHRASINGS:
        for cat in CONDITIONS:
            status, body = ask(task, key) if cat is None else ask(task, key, category=cat)
            sl = slots(body or {}) if status == 200 else []
            out["rows"].append({"task": task, "category": cat, "status": status,
                                "categoryIgnored": (body or {}).get("categoryIgnored"),
                                "ranking": [(s["serverName"], s["toolName"], s["similarity"], s["relevance"]) for s in sl],
                                "answer": body})
            time.sleep(0.7)
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + "-category.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for task in PHRASINGS:
        rows = {r["category"]: r for r in out["rows"] if r["task"] == task}
        base = [x[:2] for x in rows[None]["ranking"]]
        for cat in CONDITIONS[1:]:
            r = rows[cat]
            same = [x[:2] for x in r["ranking"]] == base
            ours = [i for i, x in enumerate(r["ranking"]) if x[0].startswith("dev.modelmarket/")]
            print(f"{task[:36]:36} {cat:10} status {r['status']} ignored={json.dumps(r['categoryIgnored'])[:40]:40} "
                  f"{'same six' if same else 'CHANGED'} ours={ours} (none: "
                  f"{[i for i, x in enumerate(rows[None]['ranking']) if x[0].startswith('dev.modelmarket/')]})")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
