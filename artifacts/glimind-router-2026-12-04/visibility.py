"""Every tool on our MCP doors, asked of Glimind's router in four phrasings an agent might type (84 calls).

    python3 visibility.py                      # writes readings/<UTC time>-visibility.json, prints a summary per tool
    python3 visibility.py <file name>          # completes an interrupted reading (only rows without a 200 are asked)

Started 2026-12-12 (owner: «давай улучшать видимость»). A phrasing counts as a hit when the expected tool of a
dev.modelmarket server is the pick or among the five fallbacks; any other tool of ours that shows up is recorded too.
Phrasings are written as tasks, in the words an agent would use, not copied from our descriptions.
Uses the free key in ~/.config/glimind/api-key (never printed).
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

TOOLS = {
    "vat_check": ["validate EU VAT number", "is this VAT ID valid", "VIES VAT check", "check a supplier's VAT number"],
    "sanctions_screen": ["sanctions screening of a name", "is this wallet sanctioned", "OFAC SDN check",
                         "check a customer against sanctions lists"],
    "company_lookup": ["look up a company in the business register", "find a company by registration number",
                       "French company SIREN lookup", "is this Norwegian company active"],
    "lei_lookup": ["look up a company LEI", "who owns this company LEI", "find the LEI for a company name",
                   "GLEIF LEI record lookup"],
    "fx_rate": ["convert USD to EUR", "ECB exchange rate for a date", "currency conversion", "historical exchange rate"],
    "business_days": ["is this date a public holiday", "add 10 business days to a date",
                      "next working day in Germany", "public holidays in France this year"],
    "eori_check": ["validate an EORI number", "EU customs EORI check", "is this EORI number valid",
                   "check an importer's EORI"],
    "domain_rdap": ["who registered this domain", "whois lookup", "when does this domain expire",
                    "domain registration date"],
    "company_verify": ["verify a supplier before paying", "KYB check of a company", "verify a company counterparty",
                       "check a business is legitimate"],
    "package_check": ["check if an npm package is malicious", "is this PyPI package a typosquat",
                      "check a package before installing", "detect malicious dependencies"],
    "find_server": ["find an MCP server for postgres", "which MCP server can convert pdf to text",
                    "search MCP servers for a task", "find tools for github issues"],
    "check_server": ["is this MCP server safe to connect", "check an MCP server before installing",
                     "audit an MCP server", "MCP server security check"],
    "warden_scan": ["scan MCP tool definitions for prompt injection", "check tool descriptions for poisoning",
                    "security scan of an MCP tools list", "detect tool poisoning"],
    "histor_check": ["has this MCP server's tool list changed", "history of an MCP server's tools",
                     "detect a rug pull in an MCP server", "when did this MCP server change its tools"],
    "tool_list_cost": ["how many tokens does this MCP server's tool list cost", "MCP tool list token count",
                       "estimate context cost of MCP tools", "which MCP tools use the most tokens"],
    "x402_check": ["verify an x402 payment", "check a USDC payment signature", "validate an EIP-712 payment",
                   "is this x402 payment valid before settling"],
    "weather_now": ["current weather for a city", "temperature and wind at a place", "weather now",
                    "is it raining in London"],
    "air_quality_now": ["current air quality", "PM2.5 in Berlin right now", "air quality index for a city",
                        "is the air safe to breathe today"],
    "nearby_sensors": ["nearest live sensors to a location", "radiation level near me", "earthquakes near a place",
                       "live environmental readings at coordinates"],
    "domain_quote": ["is this domain available", "check domain availability", "price to register a .com domain",
                     "buy a domain name"],
    "transcribe_audio": ["transcribe an audio file", "speech to text", "transcribe a podcast", "convert a video to text"],
}
UA = "aimarket-router-probe/1 (+https://modelmarket.dev)"


def slots(answer: dict) -> list[dict]:
    return [s for s in [answer.get("chosen"), *answer.get("fallbacks", [])] if s]


def ask(task: str, key: str, **extra: str) -> tuple[int, dict | None]:
    """One router call; 5xx and network errors are retried after a pause (Glimind answered 502 for a while on 12-12).
    extra adds query parameters, e.g. category=compliance."""
    url = "https://glimind.com/v1/route?" + urllib.parse.urlencode({"task": task, "fallbacks": 5, **extra})
    req = urllib.request.Request(url, headers={"user-agent": UA, "authorization": f"Bearer {key}"})
    status, body = 0, {"error": "no answer"}
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            raw = e.read()
            try:
                status, body = e.code, json.loads(raw or b"null")
            except ValueError:
                status, body = e.code, {"error": raw[:200].decode("utf-8", "replace")}
            if e.code < 500:
                return status, body
        except (TimeoutError, urllib.error.URLError, ValueError) as e:
            status, body = 0, {"error": str(e)[:200]}
        time.sleep(20 * (attempt + 1))
    return status, body


def main() -> int:
    key = (Path.home() / ".config/glimind/api-key").read_text().strip()
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    path = Path(__file__).parent / "readings" / (sys.argv[1] if len(sys.argv) > 1 else now.strftime("%Y%m%dT%H%M%SZ") + "-visibility.json")
    out = json.loads(path.read_text()) if path.exists() else {
        "type": "aicom.glimind-route-visibility/v1", "at": now.isoformat().replace("+00:00", "Z"), "rows": []}
    done = {(r["tool"], r["task"]) for r in out["rows"] if r["status"] == 200}
    out["rows"] = [r for r in out["rows"] if r["status"] == 200]
    for tool, tasks in TOOLS.items():
        for task in tasks:
            if (tool, task) in done:
                continue
            status, body = ask(task, key)
            sl = slots(body or {}) if status == 200 else []
            ours = [(i, s["toolName"]) for i, s in enumerate(sl) if s.get("serverName", "").startswith("dev.modelmarket/")]
            hit = next((i for i, name in ours if name == tool), None)
            out["rows"].append({"tool": tool, "task": task, "status": status, "hit": hit, "ours": ours,
                                "pick": sl[0]["toolName"] if sl else None, "answer": body})
            print(f"{tool:17} {status} {task[:55]:55} {'-' if hit is None else hit} {ours if ours and hit is None else ''}",
                  file=sys.stderr)
            path.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")  # resumable: rerun with the file name
            time.sleep(0.7)
    for tool in TOOLS:
        rows = [r for r in out["rows"] if r["tool"] == tool]
        print(f"{tool:17} listed {sum(r['hit'] is not None for r in rows)}/{len(rows)}, "
              f"pick {sum(r['hit'] == 0 for r in rows)}, errors {sum(r['status'] != 200 for r in rows)}")
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
