"""Replay a point-in-time adaptation of the BTC/turnover signal through Synth."""

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from field import ASSETS
from synth.miner.price_simulation import simulate_crypto_price_paths
from synth.miner.simulations import SIGMA_MAP
from synth.validator.competition_config import CRYPTO_1H
from synth_lib.backtester.loading import PredictionRef
from synth_lib.backtester.orchestration import score_crps
from synth_lib.backtester.scoring import _score_single_prompt

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "hestia-agents/tools/crypto_lead"))
from signal_rule import features

MINUTES = 24 * 60
# At t-60s the bar labelled t-2min has just closed. Reserve a minute for submission.
BAR_LAG = 2
MODELS = ("baseline", "analog", "vol_only")


def bars(directory, asset):
    manifest = json.loads((HERE.parent / "crypto-lead-2026-12-10/summary.json").read_text())["sha256"]
    months = []
    for month in ("08", "09", "10", "11"):
        key = f"{asset}USDT-2026-{month}"
        path = directory / f"{asset}USDT-1m-2026-{month}.zip"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[key]
        frame = pd.read_csv(path, header=None, usecols=[0, 4, 7])
        frame.columns = ["timestamp", "close", "turnover"]
        frame["timestamp"] = pd.to_datetime(frame.timestamp, unit="us", utc=True)
        months.append(frame.set_index("timestamp"))
    frame = pd.concat(months)
    expected = pd.date_range("2026-08-01", "2026-12-01", inclusive="left", freq="min", tz="UTC")
    assert frame.index.equals(expected) and np.isfinite(frame).all().all() and (frame.close > 0).all()
    return frame


def market_state(btc, asset, i):
    # Features end at the last closed bar known at the submission cutoff.
    f = features(btc, asset.close, asset.turnover, i)
    last = np.diff(np.log(asset.close[i - 60 : i + 1]))
    return np.array(
        [np.log(max(np.sqrt(np.mean(last**2)), 1e-8)), f.btc_return, f.alt_return, np.log(max(f.relative_volume, 1e-6))]
    )


class History:
    def __init__(self, btc, bars_frame):
        self.btc = btc.close.to_numpy()
        self.close = bars_frame.close.to_numpy()
        self.turnover = bars_frame.turnover.to_numpy()
        self.grid = np.arange(64, len(self.close), 15)
        self.states = np.stack([market_state(self.btc, self, i) for i in self.grid])

    def paths(self, i, rng, vol_only=False):
        # The last minute of each analog's outcome must already have closed.
        left, right = np.searchsorted(self.grid, [i - 28 * MINUTES, i - 60 + 1])
        states = self.states[left:right]
        current = market_state(self.btc, self, i)
        if vol_only:
            states, current = states[:, :1], current[:1]
        scale = np.maximum(np.std(states, axis=0), 1e-10)
        distance = np.sum(((states - current) / scale) ** 2, axis=1)
        nearest = np.argpartition(distance, 127)[:128]
        origins = self.grid[left:right][nearest]
        starts = rng.choice(origins, size=1000, replace=True)
        assert np.all(starts + 60 <= i)
        rel = self.close[starts[:, None] + np.arange(61)] / self.close[starts, None]
        return self.close[i] * rel


def record_asset(asset, data, btc, cache, out, field_only):
    history = History(btc, data)
    price_dir = Path("market_data/prices") / asset / "1m"
    price_dir.mkdir(parents=True, exist_ok=True)
    for day, frame in data.groupby(data.index.date):
        frame[["close"]].reset_index().to_parquet(price_dir / f"date={day}.parquet", index=False)

    # One timestamp in each six-hour block, rotating minute and hour across days.
    grid = []
    for d, day in enumerate(pd.date_range("2026-09-01", "2026-11-30", tz="UTC")):
        for h in range(0, 24, 6):
            offset = (17 * d + 7 * h) % 300
            grid.append(day + pd.Timedelta(hours=h, minutes=offset))
    field = {}
    for path in sorted(cache.glob(f"*-{asset}.json")) if field_only else ():
        for row in json.loads(path.read_text()):
            field[pd.Timestamp(row["start"])] = row
    if field_only and len(field) != 18:
        raise ValueError(f"{asset} has only {len(field)} of 18 field observations")

    prompts = pd.DatetimeIndex(sorted(field if field_only else grid))
    field_rows = []
    for day in sorted(set(prompts.date)):
        times = prompts[prompts.date == day]
        batches = {name: [] for name in MODELS}
        for t in times:
            i = data.index.get_loc(t) - BAR_LAG
            seed = int(t.timestamp()) + ASSETS.index(asset)
            np.random.seed(seed)
            baseline = simulate_crypto_price_paths(history.close[i], 60, 3600, 1000, SIGMA_MAP[asset])
            analog = history.paths(i, np.random.default_rng(seed))
            control = history.paths(i, np.random.default_rng(seed), vol_only=True)
            for name, paths in zip(MODELS, [baseline, analog, control], strict=True):
                assert paths.shape == (1000, 61) and np.isfinite(paths).all() and (paths > 0).all()
                batches[name].append(paths.astype(np.float32))
        for name in MODELS:
            dest = Path(name) / asset / "3600_60"
            dest.mkdir(parents=True, exist_ok=True)
            file = dest / f"date={day}.npy"
            np.save(file, np.stack(batches[name]))
            file.with_suffix(".json").write_text(
                json.dumps(
                    {
                        "asset": asset,
                        "time_increment": 60,
                        "time_length": 3600,
                        "num_simulations": 1000,
                        "num_steps": 60,
                        "start_times": [t.isoformat() for t in times],
                    }
                )
            )
            for index, t in enumerate(times):
                if t not in field:
                    continue
                row = field[t]
                reference = np.array(row["prices"])
                score = _score_single_prompt(
                    PredictionRef(file, index),
                    t,
                    asset,
                    t + pd.Timedelta(hours=1),
                    3600,
                    60,
                    reference.tolist(),
                    CRYPTO_1H.scoring_intervals,
                    CRYPTO_1H.vol_scoring_blocks,
                    999,
                    True,
                )["crps"]
                assert np.isfinite(score) and score >= 0
                peers = np.array(row["scores"])
                assert np.isfinite(peers).all() and len(peers) >= 2
                field_rows.append(
                    {
                        "asset": asset,
                        "start": t,
                        "model": name,
                        "score": score,
                        "rank": 1 + int(np.sum(peers < score)),
                        "miners": len(peers),
                        "field_best": peers.min(),
                        "field_median": np.median(peers),
                        "field_q10": np.quantile(peers, 0.1),
                        "reference_start": reference[0],
                        "context_price": history.close[data.index.get_loc(t) - BAR_LAG],
                    }
                )
    if field_only:
        return field_rows
    rows = []
    for name in MODELS:
        result = score_crps(name, asset, time_length=3600, predictions_dir=Path(name))
        assert result.summary["realized_coverage"] == 1 and result.summary["num_prompts"] == len(grid)
        scores = result.prompt_df.set_index("start_time").loc[grid, "crps"]
        assert len(scores) == len(grid) and np.isfinite(scores).all() and (scores >= 0).all()
        rows.append(scores.rename(name))
    paired = pd.concat(rows, axis=1).reset_index().assign(asset=asset)
    paired.to_csv(out / f"{asset}.csv", index=False)
    return field_rows


def main():
    parser = argparse.ArgumentParser()
    for arg in ("archives", "field", "scratch", "output"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--field-only", action="store_true")
    args = parser.parse_args()
    archives, cache, scratch, out = (p.resolve() for p in (args.archives, args.field, args.scratch, args.output))
    scratch.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    run = scratch / ("field" if args.field_only else "grid")
    run.mkdir(exist_ok=True)
    os.chdir(run)
    btc = bars(archives, "BTC")
    rows = []
    for asset in ASSETS:
        rows.extend(
            record_asset(asset, btc if asset == "BTC" else bars(archives, asset), btc, cache, out, args.field_only)
        )
        print(asset, "scored", flush=True)
    if args.field_only:
        pd.DataFrame(rows).to_csv(out / "field.csv", index=False)


if __name__ == "__main__":
    main()
