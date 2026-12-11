"""Empirical cash sensitivity on BX, with a leave-one-miner-out falsification check."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd
from bx_rounds import CUT, END, HERE
from scipy.stats import spearmanr


def cash(cache):
    # A per-pot contribution is already multiplied by the effective share of the pot.
    # Integrate the most recent published vector over elapsed time, splitting at UTC midnight.
    p = pd.read_parquet(cache / "bx-epochs.parquet")
    epochs = p[p.pot.eq("1h") & p.hotkey.notna()].groupby(["at_utc", "hotkey"]).contribution.sum().unstack(fill_value=0)
    epochs.index = pd.to_datetime(epochs.index, utc=True)
    pool = pd.read_csv(cache / "pool.csv", parse_dates=["date"]).set_index("date").usd
    ticks = epochs.index[(epochs.index > CUT) & (epochs.index < END)]
    ticks = ticks.union(pd.date_range(CUT.ceil("D"), END)).union([CUT, END]).sort_values()
    rows = epochs.reindex(ticks, method="ffill").fillna(0)
    dollars = pool.reindex(ticks[:-1].normalize()).to_numpy() * np.diff(ticks.as_unit("s").asi8) / 86400
    return rows.iloc[:-1].mul(dollars, axis=0).sum()


def compare(cache):
    mine = pd.read_csv(HERE / "bx_rounds.csv.gz")
    peers = pd.read_parquet(cache / "bx-peer.parquet")
    keys = ["asset", "start_time", "horizon_min"]
    matrix = peers.pivot(index=keys, columns="hotkey", values="ln_p")
    mine = mine.set_index(keys)
    matrix = matrix.reindex(mine.index)
    # Require >= 75% of our observed outcomes per miner before comparing complete forecast profiles.
    matrix = matrix.loc[:, matrix.notna().mean() >= 0.75]
    matrix["HESTIA"] = np.log(mine.model)
    paid = cash(cache)
    assert set(matrix.columns[:-1]).issubset(paid.index)
    results = []
    for name in matrix:
        # Match forecast distributions by outcome log probability at the same time, asset and horizon.
        dist = (matrix.sub(matrix[name], axis=0) ** 2).mean().pow(0.5).drop(name)
        nearby = dist.drop("HESTIA", errors="ignore").nsmallest(5)
        comparable = paid.loc[nearby.index]
        results.append(
            {
                "miner": name,
                "matched": ",".join(nearby.index),
                "distance": nearby.mean(),
                "min_usd": comparable.min(),
                "median_usd": comparable.median(),
                "max_usd": comparable.max(),
                "observed_usd": paid.get(name, np.nan),
            }
        )
    df = pd.DataFrame(results)
    df.to_csv(HERE / "bx_cash_comparables.csv", index=False)
    test = df[df.miner.ne("HESTIA")]
    print(
        "predictability on real miners:",
        len(test),
        "Spearman",
        spearmanr(test.observed_usd, test.median_usd).statistic,
        "median and p90 absolute errors",
        abs(test.observed_usd - test.median_usd).quantile([0.5, 0.9]).to_dict(),
    )
    print(df.tail(1).drop(columns="matched").to_string(index=False))
    print("peer percentiles", test.observed_usd.quantile([0, 0.25, 0.5, 0.75, 0.9, 1]).to_dict())


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("cache", type=Path)
    compare(args.parse_args().cache)
