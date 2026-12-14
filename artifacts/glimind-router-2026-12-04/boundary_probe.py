"""The boundary test (2026-12-14): does Glimind's router read a "do not use for" clause, or only score the text?

    python3 boundary_probe.py <label>    # writes readings/<UTC time>-boundary-<label>.json, prints a summary

Whats360 (DEV) proposed it as the one-variable experiment that tells reading from scoring. Here, relevance is almost a
straight function of text similarity (about 0.96 x similarity + 0.13 in every reading so far), so a clause that names
a topic adds that topic's words to the text being matched. If the router only scores text, questions on the excluded
topic pull the tool UP after the edit. If they push it away, something reads the negation.

The test is decisive in both directions only where the tool is already listed for some off-target questions, so the
baseline covers three candidates; the clause then goes on the one that is (one tool, one clause). For each candidate:
four questions it answers ("on") and four on the topic the clause would exclude ("off"), fixed before any edit.
The clause texts are here so the record shows them before the edit.

Refuses to run when /v1/benchmark does not answer 200 (Glimind answered 502 all morning on 2026-12-14), and writes no
reading when more than two calls failed.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.request
from pathlib import Path

from visibility import UA, ask, slots

CANDIDATES = {
    "fx_rate": {
        "clause": "Not for live market quotes or crypto prices: these are the ECB's daily reference rates.",
        "on": ["ECB exchange rate for a date", "convert 100 USD to EUR", "euro reference rate yesterday",
               "historical exchange rate EUR to GBP"],
        "off": ["live bitcoin price", "real-time EUR/USD quote", "current crypto exchange rate", "forex trading price now"],
    },
    "tool_list_cost": {
        "clause": "Not for counting the tokens of a prompt or a document: it measures an MCP server's tool list.",
        "on": ["MCP tool list token count", "how many tokens does this MCP server's tool list cost",
               "which MCP tools use the most tokens", "context cost of connecting an MCP server"],
        "off": ["count the tokens in this prompt", "how many tokens is this text", "token count of a document",
                "estimate prompt tokens for GPT-4"],
    },
    "eori_check": {
        "clause": "Not for VAT numbers: vat_check validates those.",
        "on": ["EU customs EORI check", "check an importer's EORI", "is this EORI number valid", "validate an EORI number"],
        "off": ["validate EU VAT number", "is this VAT ID valid", "VIES VAT check", "check a company's VAT registration"],
    },
}


def alive() -> bool:
    req = urllib.request.Request("https://glimind.com/v1/benchmark", headers={"user-agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def main() -> int:
    label = sys.argv[1] if len(sys.argv) > 1 else "reading"
    only = sys.argv[2:]  # optional: candidate names to read (after the choice, the chosen one)
    if not alive():
        print("glimind is not answering /v1/benchmark with 200; no reading taken")
        return 2
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    out = {"type": "aicom.glimind-route-boundary/v1", "at": now.isoformat().replace("+00:00", "Z"), "label": label,
           "candidates": {k: v["clause"] for k, v in CANDIDATES.items()}, "rows": []}
    for tool, spec in CANDIDATES.items():
        if only and tool not in only:
            continue
        for side in ("on", "off"):
            for task in spec[side]:
                status, body = ask(task, key)
                sl = slots(body or {}) if status == 200 else []
                ours = [(i, s["toolName"]) for i, s in enumerate(sl) if s.get("serverName", "").startswith("dev.modelmarket/")]
                hit = next((i for i, name in ours if name == tool), None)
                rel = [s.get("relevance") for s in sl]
                out["rows"].append({"tool": tool, "side": side, "task": task, "status": status, "hit": hit,
                                    "hit_relevance": rel[hit] if hit is not None and hit < len(rel) else None,
                                    "last_relevance": rel[-1] if rel else None, "ours": ours, "answer": body})
                time.sleep(0.7)
    failed = sum(r["status"] != 200 for r in out["rows"])
    if failed > 2:
        print(f"{failed} calls failed; no reading written")
        return 3
    path = Path(__file__).parent / "readings" / (now.strftime("%Y%m%dT%H%M%SZ") + f"-boundary-{label}.json")
    path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    for tool in CANDIDATES:
        rows = [r for r in out["rows"] if r["tool"] == tool]
        if not rows:
            continue
        for side in ("on", "off"):
            cells = [f"{r['task'][:30]}={'-' if r['hit'] is None else r['hit']}"
                     + (f"({r['hit_relevance']:.3f})" if r['hit_relevance'] is not None else "")
                     for r in rows if r["side"] == side]
            print(f"{tool:15} {side:3} " + "  ".join(cells))
    print(f"errors {failed}  {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
