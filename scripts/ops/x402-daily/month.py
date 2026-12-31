"""The daily counts read as one period: what a day's totals hide.

    python3 month.py ROOT [--out month.json]

ROOT is the daily job's folder (/var/lib/x402-daily or a copy of it): days/<date>/transfers.jsonl.xz for every
counted day. The rules are analyze.py's: a transfer counts when it is at most $100 and payer and payee differ; a
payer is "wide" on a day when it paid at least 10 listed sellers that day.

Why a second script: one seller can make most of a day's transfers (on 2026-12-21 one seller had 242,006 of 340,212
and on 2026-12-24 37,761 of 125,544), so the day-to-day totals mostly follow that seller. For each day this gives the
totals with and without the period's largest seller, the sellers paid by someone who is not wide, and across days
which sellers, payers and payer-seller pairs come back. Sellers are named by the first 16 hex characters of the
sha256 of the address, as in batches.json.
"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import lzma
from pathlib import Path

BIG_UNITS = 100 * 10**6  # $100
WIDE = 10


def name(address: str) -> str:
    return hashlib.sha256(address.encode()).hexdigest()[:16]


def read_day(folder: Path) -> list[dict]:
    """A day's counted transfers: each log once, at most $100, payer and payee different."""
    seen, rows = set(), []
    with lzma.open(folder / "transfers.jsonl.xz", "rt") as stream:
        for line in stream:
            if line.strip():
                r = json.loads(line)
                key = (r["tx"], r["log"])
                if key not in seen and r["units"] <= BIG_UNITS and r["payer"] != r["payee"]:
                    seen.add(key)
                    rows.append(r)
    return rows


def usd(rows: list[dict]) -> float:
    return round(sum(r["units"] for r in rows) / 1e6, 2)


def day_numbers(rows: list[dict], leave_out: str | None) -> dict:
    reach = collections.Counter(payer for payer, _ in {(r["payer"], r["payee"]) for r in rows})
    wide = {p for p, n in reach.items() if n >= WIDE}
    per_seller = collections.Counter(r["payee"] for r in rows)
    top, top_n = per_seller.most_common(1)[0]
    top_rows = [r for r in rows if r["payee"] == top]
    rest = [r for r in rows if r["payee"] != leave_out] if leave_out else rows
    by_units = collections.Counter()
    for r in rows:
        by_units[r["payee"]] += r["units"]
    total = sum(by_units.values())
    return {
        "transfers": len(rows), "usd": usd(rows), "payers": len(reach), "sellers_paid": len(per_seller),
        "largest_seller_of_the_day": {"seller": name(top), "transfers": top_n, "usd": usd(top_rows),
                                      "share_of_transfers_pct": round(100 * top_n / len(rows), 1)},
        "without_the_periods_largest_seller": {"transfers": len(rest), "usd": usd(rest),
                                               "payers": len({r["payer"] for r in rest}),
                                               "sellers_paid": len({r["payee"] for r in rest})},
        "wide_payers": len(wide),
        "sellers_paid_by_someone_not_wide": len({r["payee"] for r in rows if r["payer"] not in wide}),
        "usd_from_payers_not_wide": usd([r for r in rows if r["payer"] not in wide]),
        "top10_sellers_share_of_usd_pct": round(100 * sum(n for _, n in by_units.most_common(10)) / total, 1) if total else None,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("root", type=Path)
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    folders = sorted(d for d in (a.root / "days").iterdir() if (d / "transfers.jsonl.xz").exists())
    if not folders:
        raise SystemExit(f"no counted day under {a.root}/days")
    days = {d.name: read_day(d) for d in folders}

    whole = collections.Counter(r["payee"] for rows in days.values() for r in rows)
    largest = whole.most_common(1)[0][0]
    per_day = {day: day_numbers(rows, largest) for day, rows in days.items()}

    n = len(days)
    sellers_days, payers_days, pair_days, wide_any = collections.Counter(), collections.Counter(), collections.Counter(), set()
    for rows in days.values():
        reach = collections.Counter(payer for payer, _ in {(r["payer"], r["payee"]) for r in rows})
        wide = {p for p, k in reach.items() if k >= WIDE}
        wide_any |= wide
        sellers_days.update({r["payee"] for r in rows})
        payers_days.update({r["payer"] for r in rows})
        pair_days.update({(r["payer"], r["payee"]) for r in rows if r["payer"] not in wide})

    def spread(counter: collections.Counter) -> dict:
        hist = collections.Counter(counter.values())
        return {str(k): hist[k] for k in sorted(hist)}

    out = {
        "type": "aicom.x402-daily-period/v1", "days": list(days), "rules": {"max_usd": 100, "wide_reach": WIDE},
        "largest_seller_of_the_period": {"seller": name(largest), "transfers": whole[largest],
                                         "share_of_all_transfers_pct": round(100 * whole[largest] / sum(whole.values()), 1),
                                         "largest_on_days": sum(1 for d in per_day.values()
                                                                if d["largest_seller_of_the_day"]["seller"] == name(largest))},
        "per_day": per_day,
        "across_days": {
            "sellers_paid_on_any_day": len(sellers_days), "sellers_paid_on_every_day": sum(1 for k in sellers_days.values() if k == n),
            "sellers_by_days_paid": spread(sellers_days),
            "payers_on_any_day": len(payers_days), "payers_on_every_day": sum(1 for k in payers_days.values() if k == n),
            "payers_by_days_seen": spread(payers_days),
            "wide_payers_on_any_day": len(wide_any),
            "pairs_not_wide": len(pair_days), "pairs_not_wide_by_days_seen": spread(pair_days),
            "sellers_with_a_pair_seen_on_two_days_or_more": len({seller for (_, seller), k in pair_days.items() if k >= 2}),
        },
    }
    text = json.dumps(out, indent=1)
    if a.out:
        a.out.write_text(text + "\n")
    print(f"{'day':10} {'transfers':>9} {'usd':>10} {'w/o largest':>11} {'usd':>10} {'sellers':>7} {'not wide':>8} {'largest %':>9}")
    for day, d in per_day.items():
        w = d["without_the_periods_largest_seller"]
        print(f"{day:10} {d['transfers']:>9} {d['usd']:>10.2f} {w['transfers']:>11} {w['usd']:>10.2f} {d['sellers_paid']:>7} "
              f"{d['sellers_paid_by_someone_not_wide']:>8} {d['largest_seller_of_the_day']['share_of_transfers_pct']:>9}")
    print(json.dumps(out["across_days"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
