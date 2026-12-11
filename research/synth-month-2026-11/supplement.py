"""Small additional official inputs: onboarding history, save order and UID tenure changes."""

import argparse
import json
from pathlib import Path

import pandas as pd
from reference import ASSETS
from synth_lib.backtester.loading import (
    get_daily_miner_pool_usd,
    get_miner_scores,
    get_registrations,
    get_scores_save_order,
)


def fetch(cache):
    begin = pd.Timestamp("2026-10-22T00:00Z")
    end = pd.Timestamp("2026-12-01T00:00Z")
    for asset in ASSETS:
        for day in pd.date_range(begin, periods=3):
            d = cache / "extra-field" / asset
            d.mkdir(parents=True, exist_ok=True)
            file = d / f"date={day.date()}.parquet"
            if not file.exists():
                get_miner_scores(day, day + pd.Timedelta(days=1), asset, 3600, 60).to_parquet(file, index=False)
    registrations = get_registrations(begin, end)
    registrations[["miner_uid", "created_at"]].to_csv(cache / "registrations.csv", index=False)
    # Fetch in pages. The API includes the 'to' day; retain one entry per exact scoring minute.
    ordered = get_scores_save_order(begin, end, 3600)
    (cache / "save-order.json").write_text(json.dumps({str(k): v for k, v in ordered.items()}))
    pool = get_daily_miner_pool_usd(begin, end)
    pool.rename("usd").rename_axis("date").to_csv(cache / "pool.csv")
    print("order", len(ordered), "registrations", len(registrations), "pool days", len(pool))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    fetch(p.parse_args().cache)
