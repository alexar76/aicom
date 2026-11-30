#!/usr/bin/env python3
"""Tell IndexNow about HISTOR's per-server pages, a day's portion at a time.

HISTOR's sitemaps list ~62k pages /s/<id>. By 29 Nov 2026 Bing (and DuckDuckGo, which shows Bing's index) knew 5
HISTOR pages after five weeks of reading the sitemap alone, so the pages are pushed here, paced: each run sends the
servers whose tool definitions changed in the last ``--since-hours`` (their pages changed), then the next ``--daily``
pages of the sitemaps in order, remembering where it stopped in ``--state``. One run sends at most 10,000 URLs, the
protocol's limit for one request, so the whole set goes round in about a week.

    python3 scripts/indexnow_histor_servers.py --state /var/lib/aicom-indexnow/histor.json
    python3 scripts/indexnow_histor_servers.py --state /tmp/s.json --dry-run
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from indexnow_submit import BATCH, fetch, key_served, read_key, submit  # noqa: E402

HOST = "histor.modelmarket.dev"
BASE = f"https://{HOST}"


def changed_pages(since: datetime, cap: int) -> list[str]:
    """Pages of the servers with a change recorded since ``since``, newest first, without repeats."""
    out: list[str] = []
    before = None
    while len(out) < cap:
        status, body = fetch(f"{BASE}/api/v1/changes?limit=200" + (f"&before={before}" if before else ""))
        if status != 200:
            break
        changes = json.loads(body).get("changes") or []
        if not changes:
            break
        for c in changes:
            if c["observed_at"] < since.strftime("%Y-%m-%dT%H:%M:%SZ"):
                return out
            url = f"{BASE}/s/{c['target_id']}"
            if url not in out:
                out.append(url)
        before = changes[-1]["id"]
    return out[:cap]


def sitemap_pages() -> list[str]:
    """Every /s/<id> page the sitemaps name, in sitemap order."""
    status, index = fetch(f"{BASE}/sitemap.xml")
    if status != 200:
        raise SystemExit(f"sitemap index answered HTTP {status}")
    pages: list[str] = []
    for part in re.findall(r"<loc>\s*([^<\s]+/sitemap-\d+\.xml)\s*</loc>", index):
        status, xml = fetch(part)
        if status != 200:
            raise SystemExit(f"{part} answered HTTP {status}")
        pages += [u for u in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", xml) if u.startswith(f"{BASE}/s/")]
    return pages


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--state", required=True, type=Path, help="JSON file remembering the rotation offset")
    parser.add_argument("--daily", type=int, default=8000, help="sitemap pages per run (default 8000)")
    parser.add_argument("--since-hours", type=int, default=48, help="changed servers looked back over (default 48)")
    parser.add_argument("--key-file", type=Path, default=None, help="nginx snippet holding the key")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    key = read_key(args.key_file) if args.key_file else read_key()
    if not key_served(HOST, key):
        print(f"{HOST}: key file not served; nothing sent")
        return 1
    now = datetime.now(timezone.utc)
    changed = changed_pages(now - timedelta(hours=args.since_hours), cap=2000)
    pages = sitemap_pages()
    state = json.loads(args.state.read_text()) if args.state.exists() else {"offset": 0}
    offset = state.get("offset", 0) % max(1, len(pages))
    room = max(0, min(args.daily, BATCH - len(changed)))
    turn = (pages[offset:] + pages[:offset])[:room]
    urls = changed + [u for u in turn if u not in set(changed)]
    print(f"{now:%Y-%m-%dT%H:%M:%SZ} {HOST}: {len(changed)} changed, {len(turn)} from the sitemaps at {offset} of {len(pages)}")
    ok = submit(HOST, key, urls[:BATCH], args.dry_run)
    if ok and not args.dry_run:
        args.state.parent.mkdir(parents=True, exist_ok=True)
        args.state.write_text(json.dumps({"offset": (offset + len(turn)) % max(1, len(pages)),
                                          "last_run": f"{now:%Y-%m-%dT%H:%M:%SZ}", "sent": len(urls[:BATCH]),
                                          "pages": len(pages)}) + "\n")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
