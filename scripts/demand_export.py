#!/usr/bin/env python3
"""Publish the demand funnel of what modelmarket.dev sells, from sources only its host can read.

For the demand test (scripts/demand_watch.py reads the result on the alerter's host). Every
number is since the test began, our own traffic left out, callers counted, never named:

  - ``x402``: per paid route of the x402 gateway (/x402/<route>), from the apex nginx log —
    price asked (an unpaid POST answered 402), paid and answered (200), refused input (400),
    failed (5xx), and the distinct callers behind each; plus who read the gateway's discovery
    documents (/x402/openapi.json, /.well-known/x402), by client software.
  - ``mcp``: the hub's MCP requests by method and client family (initialize, tools/list,
    tools/call per tool), from its /metrics. Those counters restart with the hub; this file
    keeps the running total across restarts. Scanners' empty probes are in here.
  - ``invocations``: every call of a direct-tool capability that reached the agent through the
    hub (hub.db invocation_stats, read in the hub container): when, which, the outcome, MCP trial
    visitor or credit account, and a 10-hex caller hash — never the caller id.
  - ``tools``: the free pages for people at /tools/ (okx-a2mcp/src/web) — page views by page,
    people (browser User-Agents) apart from crawlers, distinct visitors; and the checks their form
    sent per tool (/tools/api/<tool>): answered, refused, rate-limited, failed, distinct callers.
    Counted from the first run that knew about them (``tools.since``), not back-filled.
  - ``tools.mcp``: the free MCP servers by topic at /tools/mcp/<profile> (okx-a2mcp/src/mcp) —
    requests by profile and method, tools/call per tool and outcome (ok, error, capacity), by
    client family (from the User-Agent), from the gateway's own counters (/tools/mcp/_counters,
    read on this host, our addresses already left out); a running total across gateway restarts.
    Since 2026-12-03 a failed call is also under ``tools/refused:<tool>:<reason code>``, a call
    an alias filled a field for under ``tools/alias:<tool>:<outcome>``, and a tool name no server
    has under ``tools/call:unknown_tool``; no key holds anything a caller typed.
  - ``hubs``: the operator funnel — hubs run by someone else that crawled the apex with a public
    address, that wait in its queue, what the admission assay said about them, and how many are
    admitted. Counts only, from the hub's peers / federation_inbound / peer_assays tables.
  - ``blog_histor``: per-article arrivals, custom form submissions and answers from HISTOR.
    Approximate visitors are deduplicated by a salted IP and user-agent hash, kept in state only.
  - ``github_outbound``: tagged browser redirects to WARDEN and HISTOR on GitHub, by source.

Our own traffic is the fleet's and the owner's addresses (AICOM_OWN_IPS). The log is read
incrementally (offset and inode kept in AICOM_DEMAND_EXPORT_STATE); a rotation is followed into
access.log.1. Run every 10 minutes (deploy/aicom-demand-export.timer):

    python3 demand_export.py --out /var/www/verify.modelmarket.dev/demand.json
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime
from typing import Any
from urllib.parse import parse_qs

START = "2026-10-05T14:00:00Z"
CAPABILITIES = (
    "x402.authorization.check@v1", "mcp.tools.diff@v1", "gaia.weather.read@v1",
    "gaia.air.read@v1", "atlas.nearest.read@v1", "sortes.draw@v1",
)
# Loopback only. The fleet's and the owner's addresses come from AICOM_OWN_IPS (the unit
# reads it from /etc/aicom-demand/own-ips.env on the host): this file is public, and an
# owner's address is personal data.
DEFAULT_OWN_IPS = ("127.0.0.1", "::1")
DISCOVERY = ("/x402/openapi.json", "/.well-known/x402", "/x402/well-known.json")
BLOG_HISTOR_PAGE = "/tools/histor-check"
BLOG_HISTOR_API = "/tools/api/histor-check"
BLOG_HISTOR_SOURCES = ("blog-description-edits", "blog-observer-comparison")
GITHUB_REDIRECTS = {
    "/go/warden-github": ("warden", (
        "blog-description-edits", "blog-description-review", "devto-description-review",
        "site-hero", "site-footer", "x", "bluesky",
    )),
    "/go/histor-github": ("histor", (
        "blog-observer-comparison", "blog-package-releases", "devto-package-releases",
        "site-nav", "site-hero", "site-footer", "x", "bluesky",
    )),
}
_COMBINED = re.compile(
    r'^(?P<ip>\S+) \S+ \S+ \[(?P<time>[^\]]+)\] "(?P<method>[A-Z]+) (?P<path>\S+)[^"]*" '
    r'(?P<status>\d{3}) \S+ "[^"]*" "(?P<ua>[^"]*)"')
_LINE = re.compile(r'^aimarket_hub_mcp_requests_total\{(?P<labels>[^}]*)\}\s+(?P<value>[0-9.eE+]+)\s*$')
_LABEL = re.compile(r'(\w+)="((?:[^"\\]|\\.)*)"')
# Runs inside the hub container (its own python and data directory), read-only.
_QUERY = """
import json, sqlite3, sys
start, caps = sys.argv[1], sys.argv[2].split(",")
db = sqlite3.connect("file:/app/data/hub.db?mode=ro", uri=True)
rows = db.execute(
    "select timestamp, capability_id, outcome, consumer_hub from invocation_stats "
    "where timestamp >= ? and capability_id in (%s) order by timestamp" % ",".join("?" * len(caps)),
    [start, *caps]).fetchall()
print(json.dumps(rows[-2000:]))
"""


def _start_ts() -> float:
    return datetime.strptime(START, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC).timestamp()


def client_family(ua: str) -> str:
    """A short, stable name for the client software behind a User-Agent."""
    low = ua.lower()
    for needle, name in (("x402scan", "x402scan"), ("agentcash", "agentcash"), ("x402jp", "x402jp"),
                         ("cdp", "coinbase"), ("coinbase", "coinbase"), ("python-httpx", "python-httpx"),
                         ("python-requests", "python-requests"), ("aiohttp", "aiohttp"),
                         ("node", "node"), ("undici", "node"), ("axios", "node"), ("curl", "curl"),
                         ("go-http", "go"), ("bot", "other-bot"), ("mozilla", "browser")):
        if needle in low:
            return name
    return "other" if ua.strip() and ua != "-" else "none"


def parse_log_line(line: str) -> dict[str, Any] | None:
    m = _COMBINED.match(line)
    if not m:
        return None
    try:
        at = datetime.strptime(m.group("time"), "%d/%b/%Y:%H:%M:%S %z").timestamp()
    except ValueError:
        return None
    path, _, query = m.group("path").partition("?")
    hit = {"ip": m.group("ip"), "at": at, "method": m.group("method"),
           "path": path, "status": int(m.group("status")), "ua": m.group("ua")}
    if query and (path in (BLOG_HISTOR_PAGE, BLOG_HISTOR_API) or path in GITHUB_REDIRECTS):
        sources = parse_qs(query, keep_blank_values=True).get("from", [])
        if len(sources) == 1:
            source = sources[0]
            if path in GITHUB_REDIRECTS:
                repo, allowed = GITHUB_REDIRECTS[path]
                if source in allowed:
                    hit.update(github_repo=repo, github_source=source)
            elif source in BLOG_HISTOR_SOURCES:
                hit["blog_source"] = source
    return hit


def fold_x402(state: dict[str, Any], hit: dict[str, Any], own_ips: set[str], start: float) -> None:
    """Count one access-log hit into state["x402"] if it is an outsider's x402 request."""
    if hit["at"] < start or hit["ip"] in own_ips:
        return
    salt = state["salt"]
    caller = hashlib.sha256((salt + hit["ip"]).encode()).hexdigest()[:12]
    path = hit["path"]
    if hit["method"] == "GET" and path in DISCOVERY:
        disc = state.setdefault("discovery", {})
        fam = client_family(hit["ua"])
        disc[fam] = disc.get(fam, 0) + 1
        return
    if hit["method"] != "POST" or not path.startswith("/x402/"):
        return
    route = path[len("/x402/"):].strip("/")
    if not route or "/" in route or len(route) > 40:
        return
    row = state.setdefault("routes", {}).setdefault(route, {"quoted": 0, "paid": 0, "refused": 0,
                                                           "failed": 0, "callers": []})
    kind = {402: "quoted", 200: "paid", 400: "refused"}.get(hit["status"])
    if kind is None and hit["status"] >= 500:
        kind = "failed"
    if kind is None:
        return
    row[kind] += 1
    if caller not in row["callers"]:
        row["callers"].append(caller)


_TOOL_PAGE = re.compile(r"^/tools/(?:(?P<lang>ru|es|fr|zh)/)?(?P<page>[a-z0-9-]*)$")
_CRAWLER = re.compile(r"bot|crawl|spider|slurp|preview|cardyb|headless|lighthouse|facebookexternalhit|curl|wget|python|go-http|node",
                      re.IGNORECASE)


def fold_tools(state: dict[str, Any], hit: dict[str, Any], own_ips: set[str], salt: str) -> None:
    """Count one access-log hit into state["tools"] if it is an outsider on the /tools/ pages."""
    if hit["at"] < state.get("since_ts", 0) or hit["ip"] in own_ips:
        return
    path = hit["path"]
    caller = hashlib.sha256((salt + hit["ip"]).encode()).hexdigest()[:12]
    if hit["method"] == "POST" and path.startswith("/tools/api/"):
        tool = path[len("/tools/api/"):].strip("/")
        if not tool or "/" in tool or len(tool) > 40:
            return
        row = state.setdefault("checks", {}).setdefault(tool, {"answered": 0, "refused": 0, "limited": 0,
                                                                "failed": 0, "callers": []})
        kind = {200: "answered", 400: "refused", 429: "limited"}.get(hit["status"])
        if kind is None and hit["status"] >= 500:
            kind = "failed"
        if kind is None:
            return
        row[kind] += 1
        if caller not in row["callers"]:
            row["callers"].append(caller)
        return
    m = _TOOL_PAGE.match(path)
    if hit["method"] != "GET" or hit["status"] != 200 or not m:
        return
    page = m.group("page") or "index"
    row = state.setdefault("pages", {}).setdefault(page, {"people": 0, "crawlers": 0, "visitors": [],
                                                           "langs": {}})
    ua = hit["ua"]
    if "mozilla" in ua.lower() and not _CRAWLER.search(ua):
        row["people"] += 1
        lang = m.group("lang") or "en"
        row["langs"][lang] = row["langs"].get(lang, 0) + 1
        if caller not in row["visitors"]:
            row["visitors"].append(caller)
    else:
        row["crawlers"] += 1


def fold_blog_histor(state: dict[str, Any], hit: dict[str, Any], own_ips: set[str], salt: str) -> None:
    source = hit.get("blog_source")
    ua = hit["ua"]
    if not source or hit["at"] < state["since_ts"] or hit["ip"] in own_ips:
        return
    if "mozilla" not in ua.lower() or _CRAWLER.search(ua):
        return
    visitor = hashlib.sha256(f"{salt}\0blog-histor\0{hit['ip']}\0{ua}".encode()).hexdigest()[:24]
    rows = state.setdefault("sources", {})
    if hit["path"] == BLOG_HISTOR_PAGE and hit["method"] == "GET" and hit["status"] in (200, 304):
        row = rows.setdefault(source, {"arrivals": 0, "submissions": 0, "answers": 0, "visitors": {}})
        row["arrivals"] += 1
        row["visitors"].setdefault(visitor, 0)
    elif hit["path"] == BLOG_HISTOR_API and hit["method"] == "POST":
        row = rows.get(source)
        if row is None or visitor not in row["visitors"]:
            return
        row["submissions"] += 1
        if hit["status"] == 200:
            row["answers"] += 1
        row["visitors"][visitor] = max(row["visitors"][visitor], 2 if hit["status"] == 200 else 1)


def fold_github_outbound(state: dict[str, Any], hit: dict[str, Any], own_ips: set[str], salt: str) -> None:
    if hit["method"] != "GET" or hit["status"] != 302 or hit["at"] < state["since_ts"] or hit["ip"] in own_ips:
        return
    ua = hit["ua"]
    if "mozilla" not in ua.lower() or _CRAWLER.search(ua):
        return
    visitor = hashlib.sha256(f"{salt}\0github-outbound\0{hit['ip']}\0{ua}".encode()).hexdigest()[:24]
    by_repo = state.setdefault("repos", {}).setdefault(hit["github_repo"], {})
    row = by_repo.setdefault(hit["github_source"], {"redirects": 0, "visitors": {}})
    row["redirects"] += 1
    row["visitors"][visitor] = True


def read_log(state: dict[str, Any], path: str, own_ips: set[str], start: float) -> int:
    """Fold every new line of the access log (and of its rotated copy) into state."""
    cursor = state.setdefault("cursor", {})
    try:
        st = os.stat(path)
    except OSError:
        return 0
    files = []
    if cursor.get("inode") == st.st_ino and st.st_size >= cursor.get("offset", 0):
        files.append((path, cursor.get("offset", 0)))
    else:
        rotated = path + ".1"
        try:
            if cursor.get("inode") and os.stat(rotated).st_ino == cursor["inode"]:
                files.append((rotated, cursor.get("offset", 0)))
        except OSError:
            pass
        files.append((path, 0))
    lines = 0
    for name, offset in files:
        with open(name, "rb") as fh:
            fh.seek(offset)
            for raw in fh:
                lines += 1
                # Most of this host's log is other sites; only these lines need parsing.
                if (b"/x402/" not in raw and b"/.well-known/x402" not in raw
                        and b"/tools/" not in raw and b"/go/" not in raw):
                    continue
                hit = parse_log_line(raw.decode("utf-8", "replace"))
                if not hit:
                    continue
                if hit["path"] in GITHUB_REDIRECTS:
                    if "github_outbound" in state and "github_source" in hit:
                        fold_github_outbound(state["github_outbound"], hit, own_ips, state["x402"]["salt"])
                elif hit["path"].startswith("/tools/"):
                    if "tools" in state:
                        fold_tools(state["tools"], hit, own_ips, state["x402"]["salt"])
                    if "blog_histor" in state and "blog_source" in hit:
                        fold_blog_histor(state["blog_histor"], hit, own_ips, state["x402"]["salt"])
                else:
                    fold_x402(state["x402"], hit, own_ips, start)
            end = fh.tell()
        if name == path:
            cursor.update({"inode": st.st_ino, "offset": end})
    return lines


def mcp_requests(text: str) -> dict[str, dict[str, int]]:
    """{method or 'tools/call:<tool>': {client family: count}} from a Prometheus text page."""
    out: dict[str, dict[str, int]] = {}
    for line in text.splitlines():
        m = _LINE.match(line.strip())
        if not m:
            continue
        labels = dict(_LABEL.findall(m.group("labels")))
        method = labels.get("method") or "other"
        key = f"tools/call:{labels.get('tool') or 'other'}" if method == "tools/call" else method
        fam = (labels.get("client") or "unknown")[:48]
        out.setdefault(key[:80], {})
        out[key[:80]][fam] = out[key[:80]].get(fam, 0) + int(float(m.group("value")))
    return out


def gateway_mcp_counters(doc: Any) -> dict[str, dict[str, int]]:
    """The gateway's {counters: {"<profile>:<method>": {family: n}}}, bounded and typed."""
    out: dict[str, dict[str, int]] = {}
    counters = doc.get("counters") if isinstance(doc, dict) else None
    for key, per_family in (counters or {}).items() if isinstance(counters, dict) else []:
        if not isinstance(per_family, dict):
            continue
        for fam, value in per_family.items():
            if isinstance(value, int) and value >= 0:
                out.setdefault(str(key)[:120], {})[str(fam)[:32]] = value
    return out


def fold_mcp(state: dict[str, Any], raw: dict[str, dict[str, int]]) -> None:
    """Running totals since the first look, across hub restarts (a counter that fell restarted)."""
    last = state.setdefault("last", {})
    total = state.setdefault("total", {})
    first_look = "seen" not in state
    state["seen"] = True
    for key, per_family in raw.items():
        for fam, value in per_family.items():
            before = last.get(key, {}).get(fam)
            last.setdefault(key, {})[fam] = value
            if first_look:
                continue      # the baseline: what the counters held before the test watched
            # A new family or a counter that fell (the hub restarted) counts from zero.
            delta = value if before is None or value < before else value - before
            if delta > 0:
                total.setdefault(key, {})[fam] = total.get(key, {}).get(fam, 0) + delta


# Hosts of this project and its sibling ecosystems; everything else is somebody else's hub.
OWN_HUB_SUFFIXES = ("modelmarket.dev", "magic-ai-factory.com", "independentai.network",
                    "attestedmemory.net")
_HUBS_QUERY = """
import json, sqlite3
db = sqlite3.connect("file:/app/data/hub.db?mode=ro", uri=True)
peers = db.execute("select url, status from peers").fetchall()
inbound = [r[0] for r in db.execute("select hub_url from federation_inbound").fetchall()]
assays = {u: v or "" for u, v in db.execute("select peer_url, verdict from peer_assays").fetchall()}
print(json.dumps({"peers": peers, "inbound": inbound, "assays": assays}))
"""


def _someone_elses(url: str) -> bool:
    """A public address that is not one of ours: the hubs the operator funnel is about."""
    from urllib.parse import urlparse

    host = (urlparse(str(url or "")).hostname or "").lower()
    if not host or "." not in host:
        return False
    if host == "localhost" or host.endswith((".localhost", ".local", ".internal", ".test",
                                             ".invalid", ".example")):
        return False
    if re.fullmatch(r"[0-9.]+", host) or ":" in host:
        return False  # a bare address is a test or an alias, never how an operator names a hub
    return not any(host == s or host.endswith("." + s) for s in OWN_HUB_SUFFIXES)


def hubs(container: str) -> dict[str, Any]:
    """The operator funnel at the apex, counts only."""
    out = subprocess.run(["docker", "exec", "-i", container, "python3", "-"],
                         input=_HUBS_QUERY, capture_output=True, text=True, timeout=60, check=True)
    raw = json.loads(out.stdout or "{}")
    peers = [(u, st) for u, st in raw.get("peers", []) if _someone_elses(u)]
    verdicts: dict[str, int] = {}
    for url, verdict in (raw.get("assays") or {}).items():
        if _someone_elses(url) and verdict:
            verdicts[verdict] = verdicts.get(verdict, 0) + 1
    return {
        "crawled_us": len({u for u in raw.get("inbound", []) if _someone_elses(u)}),
        "pending": sum(1 for _u, st in peers if st == "pending"),
        "admitted": sum(1 for _u, st in peers if st == "active"),
        "assay_verdicts": verdicts,
    }


def invocations(container: str) -> list[dict[str, str]]:
    """Direct-tool capability calls through the hub since START, callers hashed."""
    out = subprocess.run(["docker", "exec", "-i", container, "python3", "-", START, ",".join(CAPABILITIES)],
                         input=_QUERY, capture_output=True, text=True, timeout=60, check=True)
    rows = []
    for at, capability, outcome, consumer in json.loads(out.stdout or "[]"):
        consumer = str(consumer or "")
        kind = consumer.split(":", 1)[0] if ":" in consumer else "other"
        rows.append({"at": str(at), "capability": str(capability), "outcome": str(outcome or ""),
                     "caller": kind if kind in {"sandbox", "account"} else "other",
                     "who": hashlib.sha256(consumer.encode()).hexdigest()[:10]})
    return rows


def public(state: dict[str, Any], calls: list[dict[str, str]], now: float,
           hub_funnel: dict[str, Any] | None = None) -> dict[str, Any]:
    routes = {r: {k: v for k, v in row.items() if k != "callers"} | {"callers": len(row["callers"])}
              for r, row in sorted(state["x402"].get("routes", {}).items())}
    tools = state.get("tools") or {}
    tools_mcp = (state.get("tools_mcp") or {}).get("total", {})
    pages = {p: {"people": r["people"], "crawlers": r["crawlers"], "visitors": len(r["visitors"]),
                 "langs": r["langs"]} for p, r in sorted(tools.get("pages", {}).items())}
    checks = {t: {k: v for k, v in r.items() if k != "callers"} | {"callers": len(r["callers"])}
              for t, r in sorted(tools.get("checks", {}).items())}
    blog = state.get("blog_histor", {})
    blog_sources = {}
    for source in BLOG_HISTOR_SOURCES:
        row = blog.get("sources", {}).get(source, {})
        visitors = row.get("visitors", {})
        blog_sources[source] = {
            "arrivals": row.get("arrivals", 0), "submissions": row.get("submissions", 0),
            "answers": row.get("answers", 0), "visitors": len(visitors),
            "visitors_who_submitted": sum(stage >= 1 for stage in visitors.values()),
            "visitors_who_got_an_answer": sum(stage == 2 for stage in visitors.values()),
        }
    outbound = state.get("github_outbound", {})
    outbound_repos = {}
    for repo, sources in GITHUB_REDIRECTS.values():
        rows = outbound.get("repos", {}).get(repo, {})
        outbound_repos[repo] = {}
        for source in sources:
            row = rows.get(source, {})
            outbound_repos[repo][source] = {
                "redirects": row.get("redirects", 0), "visitors": len(row.get("visitors", {})),
            }
    return {
        "generated_at": datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "since": START,
        "x402": {"routes": routes, "discovery": state["x402"].get("discovery", {})},
        "tools": {"since": tools.get("since", ""), "pages": pages, "checks": checks,
                  "mcp": {k: v for k, v in sorted(tools_mcp.items())}},
        "blog_histor": {
            "since": blog.get("since"), "sources": blog_sources,
            "notes": "Visitors are estimates from IP and user agent, per article link. Known crawlers, "
                     "operator addresses and built-in examples are excluded. Submissions require a prior "
                     "tagged arrival and answers count HTTP 200, including unobserved servers.",
        },
        "github_outbound": {
            "since": outbound.get("since"), "repos": outbound_repos,
            "notes": "Counts tagged browser redirects issued by modelmarket.dev. Visitors are estimated "
                     "per repository and source from IP and user agent. Known crawlers and operator addresses "
                     "are excluded. GitHub measures the destination page independently.",
        },
        "mcp": state["mcp"].get("total", {}),
        "invocations": calls,
        "hubs": hub_funnel or {},
        # Kept for readers of the first version of this file (scripts/demand_watch.py).
        "tools_call": {k.split(":", 1)[1]: v for k, v in state["mcp"].get("total", {}).items()
                       if k.startswith("tools/call:")},
        "notes": "ours left out (fleet and owner addresses; credit accounts are hashed, the reader "
                 "drops ours); mcp counts include scanners' empty probes; invocations reached the agent",
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "")
    parser.add_argument("--out", required=True)
    parser.add_argument("--log", default=os.environ.get("AICOM_NGINX_LOG", "/var/log/nginx/access.log"))
    parser.add_argument("--metrics", default=os.environ.get("AICOM_HUB_METRICS", "http://127.0.0.1:9083/metrics"))
    parser.add_argument("--gateway-mcp", default=os.environ.get("AICOM_GATEWAY_MCP_COUNTERS",
                                                                "http://127.0.0.1:9485/tools/mcp/_counters"))
    parser.add_argument("--hub-container", default=os.environ.get("AICOM_HUB_CONTAINER", "modelmarket-hub"))
    parser.add_argument("--state", default=os.environ.get("AICOM_DEMAND_EXPORT_STATE",
                                                          "/var/lib/aicom-demand/state.json"))
    args = parser.parse_args(argv)
    own_ips = set(DEFAULT_OWN_IPS) | {i.strip() for i in os.environ.get("AICOM_OWN_IPS", "").split(",") if i.strip()}
    try:
        with open(args.state, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    state.setdefault("x402", {}).setdefault("salt", secrets.token_hex(16))
    state.setdefault("mcp", {})
    now = time.time()
    since = datetime.fromtimestamp(now, UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    state.setdefault("tools", {"since": since, "since_ts": now})
    state.setdefault("blog_histor", {"since": since, "since_ts": now})
    state.setdefault("github_outbound", {"since": since, "since_ts": now})
    read_log(state, args.log, own_ips, _start_ts())
    try:
        req = urllib.request.Request(args.metrics, headers={"User-Agent": "aicom-demand-export/2"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            fold_mcp(state["mcp"], mcp_requests(resp.read(5_000_000).decode("utf-8", "replace")))
    except Exception as exc:
        print(f"metrics unreadable: {type(exc).__name__}", file=sys.stderr)
    try:
        req = urllib.request.Request(args.gateway_mcp, headers={"User-Agent": "aicom-demand-export/2"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            fold_mcp(state.setdefault("tools_mcp", {}), gateway_mcp_counters(json.loads(resp.read(2_000_000))))
    except Exception as exc:
        print(f"gateway MCP counters unreadable: {type(exc).__name__}", file=sys.stderr)
    try:
        calls = invocations(args.hub_container)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        print(f"invocations unreadable: {type(exc).__name__}", file=sys.stderr)
        calls = []
    try:
        hub_funnel = hubs(args.hub_container)
    except (subprocess.SubprocessError, OSError, ValueError) as exc:
        print(f"hubs unreadable: {type(exc).__name__}", file=sys.stderr)
        hub_funnel = {}
    os.makedirs(os.path.dirname(args.state), exist_ok=True)
    tmp_state = args.state + ".tmp"
    fd = os.open(tmp_state, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        json.dump(state, fh)
    os.replace(tmp_state, args.state)
    doc = public(state, calls, time.time(), hub_funnel)
    tmp = args.out + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(doc, fh, indent=1, sort_keys=True)
    os.chmod(tmp, 0o644)
    os.replace(tmp, args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
