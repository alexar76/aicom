#!/usr/bin/env python3
"""One day of outside referrers from a web host's nginx access log, as a small JSON summary.

A page on someone else's site that links to ours shows up in the access log as the Referer of the visit.
That is how a publisher's badge, an outside page built on our API and an automatic copy of our articles
were found on 2026-12-03 — none of them visible to a GitHub or web search. This script makes that reading
daily: it runs on the web host (the log never leaves it), and the collector of the outside-signals watcher
(collect.py, on the Multica host) fetches only the summary.

What goes into the summary: the referring page without its query string, the path of ours it led to, and
how many times. What does not: client addresses, user agents, query strings, and anything from

- our own sites and our own servers (``--own-domain``, ``--own-client``);
- clients that are scanners — ten or more requests in the day, half of them answered 4xx. Scanners forge
  the Referer: one of them sent 413 "visits from DuckDuckGo" for ``.env`` files in one hour;
- crawlers and monitors by user agent, and requests that did not end in a page: only GET answered 200, 304,
  302 (a short link that sends the reader on) or 402 (an outside page calling one of our paid routes was
  answered with the price, which is the route working).

Search and answer engines are counted apart (``search``): a visit from one is not a link to report.
A visit from a search engine is counted only when the same client also loaded something a page needs that day
(a script, a style, a font or an image). A Referer costs nothing to forge: from 8 to 17 December 2026 one block of
addresses sent HISTOR 15,296 "visits from Google" and drew a page in 38 of 4,070 cases. Those are counted in
``counted.searchNotDrawn`` and nowhere else. Outside pages are not held to this: a page that calls our API or shows
our badge loads nothing more.

    referrers.py --logs /var/log/nginx --site histor.modelmarket.dev --out /var/www/aicom-referrers/referrers.json

Python 3.10+, standard library only.
"""

from __future__ import annotations

import argparse
import gzip
import json
import os
import re
import sys
import tempfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable, Iterator
from urllib.parse import urlsplit

LINE = re.compile(r'^(\S+) \S+ \S+ \[([^\]]+)\] "(\S+) (\S+)[^"]*" (\d{3}) \S+ "([^"]*)" "([^"]*)"')
BOT = re.compile(r"bot|crawl|spider|slurp|censys|headless|python|curl|wget|httpx|go-http|okhttp|axios|node-fetch|scrapy|"
                 r"inspect|lighthouse|phantom|puppeteer|playwright|preview|monitor|uptime|indexer|scan|facebookexternalhit|"
                 r"dataforseo|semrush|ahrefs|mj12|petal|bytedance", re.I)
SEARCH = (("google", r"(^|\.)google\.[a-z.]+$"), ("bing", r"(^|\.)bing\.com$"), ("duckduckgo", r"(^|\.)duckduckgo\.com$"),
          ("yandex", r"(^|\.)yandex\.[a-z]+$|(^|\.)ya\.ru$"), ("baidu", r"(^|\.)baidu\.com$"), ("brave", r"(^|\.)brave\.com$"),
          ("ecosia", r"(^|\.)ecosia\.org$"), ("kagi", r"(^|\.)kagi\.com$"), ("startpage", r"(^|\.)startpage\.com$"),
          ("qwant", r"(^|\.)qwant\.com$"), ("yahoo", r"(^|\.)yahoo\.[a-z.]+$"), ("naver", r"(^|\.)naver\.com$"),
          ("sogou", r"(^|\.)sogou\.com$"), ("perplexity", r"(^|\.)perplexity\.ai$"), ("chatgpt", r"(^|\.)chatgpt\.com$|(^|\.)openai\.com$"),
          ("gemini", r"^gemini\.google\.com$"), ("claude", r"(^|\.)claude\.ai$"), ("copilot", r"^copilot\.microsoft\.com$"))
VISIT = ("200", "304", "302", "402")
SCANNER_REQUESTS = 10
SCANNER_SHARE = 0.5
MAX_ROWS = 200
# A name that is an address or the reverse name of a consumer line is a proxy or a scanner's filler, not a site.
NOT_A_SITE = re.compile(r"^[\d.]+$|^\[|^localhost$|\.(?:local|lan|internal|invalid|test)$|"
                        r"(?:^|[.-])(?:cust|cpc|dsl|dyn|dhcp|pool|ppp|static|client|host)\d*[.-].*\.(?:net|com|ru)$")


def open_log(path: Path) -> Iterator[str]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", errors="replace") as stream:
        yield from stream


_DAYS: dict[str, str | None] = {}


def utc_day(stamp: str) -> str | None:
    """``03/Dec/2026:00:03:23 -0500`` → ``2026-12-03`` in UTC. A log has a few dozen distinct hours and hundreds of
    thousands of lines, so the answer is kept per hour (whole-hour zones; any other zone is worked out line by line)."""
    whole_hour = stamp.endswith("00")
    key = stamp[:14] + stamp[-5:] if whole_hour else stamp
    if key in _DAYS:
        return _DAYS[key]
    try:
        day = datetime.strptime(stamp, "%d/%b/%Y:%H:%M:%S %z").astimezone(timezone.utc).strftime("%Y-%m-%d")
    except ValueError:
        return None
    if whole_hour:
        _DAYS[key] = day
    return day


# What a browser fetches when it draws one of our pages.
PAGE_ASSET = re.compile(r"\.(?:js|mjs|css|woff2?|png|jpe?g|webp|svg|ico)$", re.I)


def engine_of(host: str) -> str | None:
    if host == "gemini.google.com":
        return "gemini"
    for name, pattern in SEARCH:
        if re.search(pattern, host):
            return name
    return None


def summarize(lines: Iterable[str], *, day: str, site: str, own_domains: tuple[str, ...] = (),
              own_clients: tuple[str, ...] = ()) -> dict[str, Any]:
    own = re.compile(r"(^|\.)(" + "|".join(re.escape(d) for d in own_domains) + r")$") if own_domains else None
    requests: Counter[str] = Counter()
    refused: Counter[str] = Counter()
    candidates: list[tuple[str, str, str, str]] = []   # client, referring page, referring host, our path
    drew: set[str] = set()
    for line in lines:
        m = LINE.match(line)
        if not m:
            continue
        client, stamp, method, target, status, referer, agent = m.groups()
        if utc_day(stamp) != day:
            continue
        requests[client] += 1
        if status.startswith("4"):
            refused[client] += 1
        if method == "GET" and status in ("200", "304") and PAGE_ASSET.search(target.split("?", 1)[0]):
            drew.add(client)
        if method != "GET" or status not in VISIT or not referer or referer == "-":
            continue
        if client.startswith(own_clients) if own_clients else False:
            continue
        if BOT.search(agent):
            continue
        parts = urlsplit(referer)
        host = (parts.hostname or "").lower()
        if parts.scheme not in ("http", "https") or not host or "." not in host or NOT_A_SITE.search(host):
            continue
        if own is not None and own.search(host):
            continue
        page = f"{parts.scheme}://{host}{parts.path or '/'}"[:200]
        candidates.append((client, page, host, target.split("?", 1)[0][:120]))
    scanners = {c for c, n in requests.items() if n >= SCANNER_REQUESTS and refused[c] / n >= SCANNER_SHARE}
    pages: dict[str, Counter[str]] = defaultdict(Counter)
    hosts: dict[str, str] = {}
    search_hits: Counter[str] = Counter()
    search_visitors: dict[str, set[str]] = defaultdict(set)
    not_drawn = 0
    for client, page, host, path in candidates:
        if client in scanners:
            continue
        engine = engine_of(host)
        if engine:
            if client not in drew:
                not_drawn += 1
                continue
            search_hits[engine] += 1
            search_visitors[engine].add(client)
            continue
        pages[page][path] += 1
        hosts[page] = host
    rows = [{"from": page, "host": hosts[page], "to": paths.most_common(1)[0][0], "hits": sum(paths.values())}
            for page, paths in pages.items()]
    rows.sort(key=lambda r: (-r["hits"], r["from"]))
    return {
        "type": "aicom.referrers/v1", "host": site, "day": day,
        "referrers": rows[:MAX_ROWS],
        "search": {name: {"hits": hits, "visitors": len(search_visitors[name])} for name, hits in search_hits.most_common()},
        "counted": {"requests": sum(requests.values()), "clients": len(requests), "scannersDropped": len(scanners), "searchNotDrawn": not_drawn,
                    "referringPages": len(rows), "referringSites": len(set(hosts.values()))},
    }


def log_files(folder: Path, name: str = "access.log") -> list[Path]:
    """The live log and the three rotations before it: enough for any one UTC day under daily rotation,
    whatever the host's clock zone."""
    found = [folder / name, folder / f"{name}.1"] + [folder / f"{name}.{n}.gz" for n in (2, 3)]
    return [p for p in found if p.exists()]


def write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".")
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(text)
    os.chmod(temporary, 0o644)
    os.replace(temporary, path)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--logs", type=Path, default=Path("/var/log/nginx"))
    parser.add_argument("--site", required=True, help="how this host is named in the summary")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--day", help="UTC day, YYYY-MM-DD (default: yesterday)")
    parser.add_argument("--own-domain", action="append", default=[], help="a domain of ours; repeat")
    parser.add_argument("--own-client", action="append", default=[], help="an address prefix of one of our servers; repeat")
    args = parser.parse_args(argv)
    # Addresses of our servers stay on the host: REFERRERS_OWN_CLIENTS and REFERRERS_OWN_DOMAINS, space separated.
    own_clients = tuple(args.own_client + os.environ.get("REFERRERS_OWN_CLIENTS", "").split())
    own_domains = tuple(args.own_domain + os.environ.get("REFERRERS_OWN_DOMAINS", "").split())
    day = args.day or (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d")
    files = log_files(args.logs)
    if not files:
        print(f"no access log under {args.logs}", file=sys.stderr)
        return 1

    def lines() -> Iterator[str]:
        for path in files:
            yield from open_log(path)

    summary = summarize(lines(), day=day, site=args.site, own_domains=own_domains, own_clients=own_clients)
    write_atomic(args.out, json.dumps(summary, ensure_ascii=False, indent=1) + "\n")
    counted = summary["counted"]
    print(f"{args.site} {day}: {counted['referringSites']} referring sites on {counted['referringPages']} pages, "
          f"search {dict((k, v['hits']) for k, v in summary['search'].items())}, "
          f"{counted['scannersDropped']} scanners dropped of {counted['clients']} clients")
    return 0


if __name__ == "__main__":
    sys.exit(main())
