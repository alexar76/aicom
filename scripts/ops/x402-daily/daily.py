#!/usr/bin/env python3
"""One day of "who pays x402 sellers", run once a day by x402-daily.timer (00:05 UTC).

    python3 daily.py [--root /var/lib/x402-daily]

The same count as artifacts/x402-paid-volume-2026-12-21 (the three hand-run days of 22 Nov, 4 Dec and 21 Dec 2026),
every day:

1. Download the CDP Bazaar discovery list (public, no key) page by page and keep, per listing, only what the count
   reads: resource, the accepts offers (scheme, network, asset, payTo) and the quality counters. The three pinned
   listings of scripts/delivery-survey are merged in the same way survey.mjs does.
2. measure.py: every USDC Transfer log on Base to every listed payee over the 432,000 blocks (24 hours) that end 12
   blocks below the head at the start of the run. With the 00:05 UTC start that is the previous UTC day, give or take
   minutes. Read-only RPC (eth_blockNumber, eth_getBlockByNumber, eth_getLogs) against a public endpoint.
3. Fold the logs into days/<date>/transfers.jsonl.xz (deduplicated by tx and log index, sorted by block), write
   summary.json (analyze.py), batches.json (payees paid a single amount by at least 300 one-time wallets) and one
   line in daily.jsonl. The reduced catalogue is deleted; payees.json and meta.json stay.

Resumable: a day whose summary.json exists is skipped; a day cut short keeps its pinned window and goes on from the
payees already read. Nothing is bought and nothing is sent anywhere but the two public endpoints.
"""

from __future__ import annotations

import argparse
import collections
import datetime as dt
import hashlib
import json
import lzma
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import analyze
import measure

BAZAAR = "https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources"
UA = "aimarket-x402-paid-volume/1 (+https://modelmarket.dev; daily count of public data)"
BATCH_MIN_ONE_TIME = 300
BIG_UNITS = 100 * 10**6


def reduced(item: dict) -> dict:
    offers = [{k: o.get(k) for k in ("scheme", "network", "asset", "payTo")}
              for o in (item.get("accepts") or []) if isinstance(o, dict)]
    quality = item.get("quality") if isinstance(item.get("quality"), dict) else {}
    return {"resource": item.get("resource"), "accepts": offers,
            "quality": {k: quality.get(k) for k in ("l30DaysTotalCalls", "l30DaysUniquePayers")}}


def catalogue() -> tuple[list[dict], int]:
    """Every listing, reduced; and how many the Bazaar itself returned (before the pinned ones)."""
    items: list[dict] = []
    offset = 0
    while True:
        page = None
        for attempt in range(6):
            try:
                req = urllib.request.Request(f"{BAZAAR}?limit=1000&offset={offset}", headers={"user-agent": UA})
                with urllib.request.urlopen(req, timeout=90) as r:
                    page = json.loads(r.read())
                break
            except (urllib.error.URLError, TimeoutError, OSError, ValueError):
                time.sleep(5 * (attempt + 1))
        if page is None:
            raise SystemExit(f"the Bazaar did not answer at offset {offset}; rerun to try again")
        batch = page.get("items") if isinstance(page.get("items"), list) else []
        items += [reduced(i) for i in batch if isinstance(i, dict)]
        total = (page.get("pagination") or {}).get("total")
        if not batch or (total and len(items) >= total):
            break
        offset += len(batch)
    from_bazaar = len(items)
    pinned = [reduced(i) for i in json.loads((HERE / "pinned-sellers.json").read_text())
              if isinstance(i, dict) and isinstance(i.get("resource"), str)]
    by_resource = {i["resource"]: i for i in pinned}
    out, seen = [], set()
    for item in items:  # survey.mjs mergePinned: a pinned listing wins on its resource URL, missing ones are appended
        res = item.get("resource")
        if res in by_resource:
            if res not in seen:
                out.append(by_resource[res])
            seen.add(res)
        else:
            out.append(item)
    out += [i for res, i in by_resource.items() if res not in seen]
    return out, from_bazaar


def fold(day: Path) -> int:
    """All transfers*.jsonl of the day into transfers.jsonl.xz: one log once, sorted by block."""
    seen, rows = set(), []
    for path in sorted(day.glob("transfers*.jsonl")):
        with path.open() as stream:
            for line in stream:
                if line.strip():
                    row = json.loads(line)
                    key = (row["tx"], row["log"])
                    if key not in seen:
                        seen.add(key)
                        rows.append(row)
    rows.sort(key=lambda r: (r["block"], r["log"]))
    with lzma.open(day / "transfers.jsonl.xz", "wt", preset=6) as stream:
        for row in rows:
            stream.write(json.dumps(row) + "\n")
    for path in list(day.glob("transfers*.jsonl")) + list(day.glob("transfers*.done")):
        path.unlink()
    return len(rows)


def batches(day: Path) -> list[dict]:
    """Payees whose every transfer of the day was one amount, from at least 300 wallets that paid once."""
    per: dict[str, list[dict]] = collections.defaultdict(list)
    with lzma.open(day / "transfers.jsonl.xz", "rt") as stream:
        for line in stream:
            r = json.loads(line)
            if r["units"] <= BIG_UNITS and r["payer"] != r["payee"]:
                per[r["payee"]].append(r)
    out = []
    for payee, ts in per.items():
        if len({t["units"] for t in ts}) != 1:
            continue
        counts = collections.Counter(t["payer"] for t in ts)
        once = sum(1 for n in counts.values() if n == 1)
        if once >= BATCH_MIN_ONE_TIME:
            blocks = [t["block"] for t in ts]
            out.append({"payee_sha256_16": hashlib.sha256(payee.encode()).hexdigest()[:16], "transfers": len(ts),
                        "payers": len(counts), "one_time_payers": once, "units": ts[0]["units"],
                        "block_span": max(blocks) - min(blocks)})
    return sorted(out, key=lambda b: -b["transfers"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=Path("/var/lib/x402-daily"))
    ap.add_argument("--rpc", default="https://base-rpc.publicnode.com")
    args = ap.parse_args(argv)
    days = args.root / "days"
    days.mkdir(parents=True, exist_ok=True)
    unfinished = sorted(d for d in days.iterdir() if d.is_dir() and not (d / "summary.json").exists())
    day = unfinished[-1] if unfinished else days / (dt.datetime.now(dt.UTC) - dt.timedelta(days=1)).strftime("%Y-%m-%d")
    if (day / "summary.json").exists():
        print(f"{day.name}: already counted")
        return 0
    day.mkdir(exist_ok=True)
    cat = day / "catalog-reduced.json"
    if not cat.exists():
        items, from_bazaar = catalogue()
        cat.write_text(json.dumps(items))
        (day / "catalogue.json").write_text(json.dumps({
            "fetched_at": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "bazaar_listings": from_bazaar,
            "with_pinned": len(items)}))
    measure.main(["--catalog", str(cat), "--out", str(day), "--days", "1", "--rpc", args.rpc, "--pause", "0.3"])
    logs = fold(day)
    summary = analyze.main(day)
    (day / "summary.json").write_text(json.dumps(summary, indent=1))
    found = batches(day)
    (day / "batches.json").write_text(json.dumps(found, indent=1))
    cat.unlink()
    view = next(v for v in summary["views"] if v["cutoff_payees_reached"] == 10)
    line = {
        "day": day.name, "from_block": summary["window"]["from_block"], "to_block": summary["window"]["to_block"],
        "listings": summary["catalog_listings"], "payees": summary["payees"],
        "payees_paid": summary["payees_with_any_transfer"], "transfers": summary["transfers_up_to_100usd"],
        "usd": summary["usd_up_to_100usd"], "transfers_over_100": summary["transfers_over_100usd"],
        "payers": summary["payers"], "one_seller_payers": summary["payer_reach_histogram"].get("1", 0),
        "wide_payers": view["wide_payers"], "payees_only_wide": view["payee_buckets"].get("only wide payers", 0),
        "top10_share_pct": view["top10_payees_share_of_that_usd_pct"], "logs": logs,
        "batches": len(found), "batch_wallets": sum(b["one_time_payers"] for b in found),
    }
    with (args.root / "daily.jsonl").open("a") as stream:
        stream.write(json.dumps(line) + "\n")
    print(json.dumps(line))
    return 0


if __name__ == "__main__":
    sys.exit(main())
