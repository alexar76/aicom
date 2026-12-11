"""Summarize paired scores and the separate validator sample."""

import json
from pathlib import Path

import numpy as np
import pandas as pd
from field import ASSETS

ROOT = Path(__file__).resolve().parent
grid = pd.concat([pd.read_csv(ROOT / f"{a}.csv", parse_dates=["start_time"]) for a in ASSETS])
field = pd.read_csv(ROOT / "field.csv", parse_dates=["start"])
assert not grid.duplicated(["asset", "start_time"]).any()
assert not field.duplicated(["asset", "start", "model"]).any()


def paired(frame, benchmark="baseline"):
    assert (frame.groupby("asset").size() == 364).all()
    by_day = frame.groupby(frame.start_time.dt.date)[[benchmark, "analog"]].sum().to_numpy()
    assert len(by_day) == 91
    # Resample week-long blocks of paired UTC days, keeping the assets together.
    rng = np.random.default_rng(4130)
    starts = rng.integers(0, len(by_day), (5000, 13, 1))
    indexes = ((starts + np.arange(7)) % len(by_day)).reshape(-1, 91)
    base, model = by_day[indexes].sum(axis=1).T
    return {
        "n": len(frame),
        "benchmark": benchmark,
        "benchmark_mean": frame[benchmark].mean(),
        "analog": frame.analog.mean(),
        "improvement_pct": 100 * (1 - frame.analog.sum() / frame[benchmark].sum()),
        "improvement_ci95": np.quantile(100 * (1 - model / base), [0.025, 0.975]).tolist(),
        "wins": int((frame.analog < frame[benchmark]).sum()),
    }


def against_field(frame):
    return {
        "n": len(frame),
        "above_median": int((frame.score < frame.field_median).sum()),
        "top_decile": int((frame.score <= frame.field_q10).sum()),
        "best": int((frame["rank"] == 1).sum()),
        "median_rank": frame["rank"].median(),
        "miner_range": [int(frame.miners.min()), int(frame.miners.max())],
    }


report = {
    "grid": {a: paired(group) for a, group in grid.groupby("asset")},
    "pooled": paired(grid),
    "volatility_control": {a: paired(group, "vol_only") for a, group in list(grid.groupby("asset")) + [("all", grid)]},
    "field": {
        name: {a: against_field(rows) for a, rows in list(group.groupby("asset")) + [("all", group)]}
        for name, group in field.groupby("model")
    },
}
text = json.dumps(report, indent=2, allow_nan=False)
(ROOT / "summary.json").write_text(text + "\n")
print(text)
