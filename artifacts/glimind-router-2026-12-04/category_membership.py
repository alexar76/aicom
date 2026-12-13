"""Which caller categories let Glimind's router list our tool for a phrasing where it is found with no category? (48 calls)

    python3 category_membership.py <label>     # writes readings/<UTC time>-membership-<label>.json

2026-12-12, category test: the router's category works as a filter, and our sanctions_screen is filed under
"data". The question is whether that comes from the registry entry's own text. Only emporion's title and description
change (1.0.9, compliance wording); its tool list stays the one of 1.0.8. The five emporion phrasings are the test,
the three phrasings of other servers (mcp-security, weather) are the control. Taken once before and once after.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

from visibility import ask, slots

PHRASINGS = [  # (our tool, phrasing that lists it with no category, its server)
    ("sanctions_screen", "is this person on a sanctions list", "emporion"),
    ("vat_check", "is this VAT ID valid", "emporion"),
    ("eori_check", "EU customs EORI check", "emporion"),
    ("fx_rate", "ECB exchange rate for a date", "emporion"),
    ("domain_rdap", "who registered this domain", "emporion"),
    ("tool_list_cost", "how many tokens does this MCP server's tool list cost", "mcp-security"),
    ("x402_check", "check a USDC payment signature", "mcp-security"),
    ("weather_now", "temperature and wind at a place", "weather"),
]
CATEGORIES = [None, "data", "compliance", "finance", "security", "payments"]


def main() -> int:
    label = sys.argv[1] if len(sys.argv) > 1 else "reading"
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-membership/v1", "at": now.isoformat().replace("+00:00", "Z"),
           "label": label, "rows": []}
    for tool, task, server in PHRASINGS:
        listed = []
        for cat in CATEGORIES:
            status, body = ask(task, key) if cat is None else ask(task, key, category=cat)
            sl = slots(body or {}) if status == 200 else []
            hit = next((i for i, s in enumerate(sl)
                        if s.get("serverName") == f"dev.modelmarket/{server}" and s.get("toolName") == tool), None)
            ignored = (body or {}).get("categoryIgnored")
            out["rows"].append({"tool": tool, "task": task, "server": server, "category": cat, "status": status,
                                "hit": hit, "categoryIgnored": ignored, "answer": body})
            if hit is not None:
                listed.append(f"{cat or 'none'}:{hit}")
            time.sleep(0.7)
        print(f"{server:12} {tool:16} listed with {', '.join(listed) or 'nothing'}")
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + f"-membership-{label}.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
