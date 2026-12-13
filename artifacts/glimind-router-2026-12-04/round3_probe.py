"""Round 3 of the wording test (2026-12-13): the five tools still at zero, six phrasings each (30 calls).

    python3 round3_probe.py <label>      # writes readings/<UTC time>-round3-<label>.json, prints a summary

Agentic Affairs (DEV) noticed that the two hits of round 2 came where our text said something the competitors'
texts don't (history, price), and asked whether the next edit should lead with that facet. Round 3 does: each of
business_days, company_lookup, company_verify, check_server and warden_scan opens with the facet that is both asked for
and answered differently from the competitors in the 2026-12-13 06:47 reading. The first four phrasings per tool are
those of visibility.py; the last two ask for the facet itself (written before the edit, kept fixed after it).
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

from visibility import TOOLS, ask, slots

FACET = {
    "business_days": ["is the NYSE open on this date", "TARGET2 holidays this year"],
    "company_lookup": ["Czech company ICO lookup in ARES", "is this Finnish company active"],
    "company_verify": ["do this company's LEI and VAT records match", "cross-check a supplier across registries"],
    "check_server": ["check an MCP server without connecting to it", "MCP server reputation before connecting"],
    "warden_scan": ["should my agent allow or block this MCP server's tools",
                    "check an MCP server against a threat list"],
}
PHRASINGS = {tool: TOOLS[tool] + extra for tool, extra in FACET.items()}


def main() -> int:
    label = sys.argv[1] if len(sys.argv) > 1 else "reading"
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-round3/v1", "at": now.isoformat().replace("+00:00", "Z"), "label": label,
           "rows": []}
    for tool, tasks in PHRASINGS.items():
        for task in tasks:
            status, body = ask(task, key)
            sl = slots(body or {}) if status == 200 else []
            ours = [(i, s["toolName"]) for i, s in enumerate(sl) if s.get("serverName", "").startswith("dev.modelmarket/")]
            hit = next((i for i, name in ours if name == tool), None)
            out["rows"].append({"tool": tool, "task": task, "facet": task in FACET[tool], "status": status, "hit": hit,
                                "ours": ours, "answer": body})
            time.sleep(0.7)
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + f"-round3-{label}.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for tool in PHRASINGS:
        rows = [r for r in out["rows"] if r["tool"] == tool]
        print(f"{tool:15} " + "  ".join(f"{r['task'][:34]}={'-' if r['hit'] is None else r['hit']}" for r in rows)
              + f"  errors {sum(r['status'] != 200 for r in rows)}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
