"""Export the November decision and keep the two validator regimes disjoint."""

import argparse
import json
from pathlib import Path

import pandas as pd
from bx_rounds import CUT, HERE
from rewards import MONTH, ROLL
from scipy.stats import spearmanr


def report(cache):
    def load(name):
        return json.loads((cache / name).read_text())

    p = pd.concat(
        [
            pd.read_csv(f, parse_dates=["start"]).assign(asset=f.parent.name)
            for f in sorted((cache / "our-scores").glob("*/*.csv"))
        ],
        ignore_index=True,
    )
    assert not p.duplicated(["asset", "start"]).any()
    p.to_csv(HERE / "legacy_prompts.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    m = p[p.start.between(MONTH, CUT, inclusive="left")]
    r = pd.read_csv(HERE / "reward_rounds.csv.gz", parse_dates=["start", "updated_at"])
    legacy = r[(r.start == MONTH) & (r.updated_at < CUT)]
    cash = pd.read_csv(HERE / "bx_cash_comparables.csv")
    test = cash.dropna(subset=["observed_usd"])
    error = abs(test.median_usd - test.observed_usd)
    e = pd.read_csv(HERE / "bx_ensemble.csv")
    fee = load("fee.json")
    slot = load("slot.json")
    gross = slot["model_adjusted_usd"]["calendar"]
    result = {
        "currency": "USD, using USDT at parity for entry",
        "utc_period": ["2026-11-01", "2026-12-01 (exclusive)"],
        "bx_switch": str(CUT),
        "entry": fee,
        "single_registration": {
            "slot_audit": slot,
            "gross_usd": gross,
            "net_existing_host_usd": gross - fee["usdt"],
            "net_separate_12usd_host": gross - fee["usdt"] - 12,
        },
        "calendar_multipliers": load("calendar.json"),
        "legacy_starts_by_asset": m.asset.value_counts().to_dict(),
        "legacy_affected": m.event.value_counts().to_dict(),
        "legacy_hold_slot": legacy.groupby("model")
        .agg(
            adjusted_usd=("adjusted_usd", "sum"),
            raw_usd=("raw_usd", "sum"),
            updates=("weight", "size"),
            median_rank=("rank", "median"),
        )
        .to_dict("index"),
        "legacy_30_days_oct28_nov26": r[r.start == ROLL].groupby("model").adjusted_usd.sum().to_dict(),
        "bx": pd.read_csv(HERE / "bx_by_asset.csv").to_dict("records"),
        "bx_ensemble": {
            "held_out_rows": int(e.rows.sum()),
            "tested_blocks": len(e),
            "zero_weight_blocks": int((e.own_fraction == 0).sum()),
            "gain_nats": e.total_gain.sum(),
        },
        "bx_cash_proxy_rejected": {
            "sample": len(test),
            "spearman": spearmanr(test.observed_usd, test.median_usd).statistic,
            "median_abs_error_usd": error.median(),
            "p90_abs_error_usd": error.quantile(0.9),
        },
    }
    (HERE / "summary.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print("Conditional monthly net", result["single_registration"]["net_existing_host_usd"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    report(p.parse_args().cache)
