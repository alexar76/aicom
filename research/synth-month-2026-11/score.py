"""Score archived field prompts; reuse the fixed analog model and validator kernels."""

import argparse
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from reference import ASSETS, END, START
from synth.validator.competition_config import CRYPTO_1H
from synth.validator.crps_calculation import calculate_total_score_for_miner

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "synth-1h-2026-12-10/replay.py"
NEWS = HERE.parent / "crypto-news-vol-2026-12-10"
sys.path.insert(0, str(OLD.parent))
import replay as original


def load_news():
    sys.path.insert(0, str(NEWS))
    spec = importlib.util.spec_from_file_location("volstudy", NEWS / "study.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def calendar_parameters(archives, cache):
    news = load_news()
    weights = {}
    for asset in ASSETS[:-1]:
        observations = news.crypto(archives, asset)
        # Exact regression from the earlier calendar study; fit June–August only.
        weights[asset] = {}
        for event, dates, clock in [
            ("CPI", news.CPI, "08:30"),
            ("FOMC", news.FOMC, "14:00"),
            ("minutes", ["07-08", "08-19"], "14:00"),
        ]:
            h, m = map(int, clock.split(":"))
            days = pd.date_range("2026-06-01", "2026-08-31", freq="B", tz=news.NY)
            ticks = (days + pd.DateOffset(hours=h, minutes=m)).tz_convert("UTC")
            subset = observations.loc[ticks]
            flag = days.strftime("%m-%d").isin(dates)
            mat = np.column_stack([np.ones(len(ticks)), np.log(subset.last_rv), flag])
            weights[asset][event] = float(np.exp(np.linalg.lstsq(mat, np.log(subset.next_rv), rcond=None)[0][-1]))
    weights["HYPE"] = {e: float(np.median([v[e] for v in weights.values()])) for e in ("CPI", "FOMC", "minutes")}
    (cache / "calendar.json").write_text(json.dumps(weights, indent=2))


def hype_data(cache):
    parts = []
    for month in ("09", "10", "11"):
        path = cache / f"HYPEUSDT-1m-2026-{month}.zip"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == Path(str(path) + ".CHECKSUM").read_text().split()[0]
        parts.append(pd.read_csv(path, header=None, usecols=[0, 4, 7]))
    frame = pd.concat(parts)
    frame.index = pd.to_datetime(frame[0], unit="us", utc=True)
    assert frame.index.equals(pd.date_range(frame.index.min(), END, inclusive="left", freq="min"))
    assert frame.index.min() <= START - pd.Timedelta(days=28)
    return frame[[4, 7]].rename(columns={4: "close", 7: "turnover"})


EVENTS = [
    (pd.Timestamp("2026-10-28T18:00Z"), "FOMC"),
    (pd.Timestamp("2026-11-10T13:30Z"), "CPI"),
    (pd.Timestamp("2026-11-18T19:00Z"), "minutes"),
]


def stretch(paths, t, event, factor):
    # A minute step represents the change into the minute labelled by the step.
    minute = (event - t) // pd.Timedelta(minutes=1)
    if not -60 < minute <= 60:
        return None
    scale = np.ones(60)
    steps = np.arange(1, 61)
    scale[(steps >= minute) & (steps < minute + 60)] = factor
    if np.all(scale == 1):
        return None
    changes = np.diff(np.log(paths), axis=1) * scale
    return np.column_stack([paths[:, 0], paths[:, 0, None] * np.exp(np.cumsum(changes, axis=1))])


def crps(paths, ref):
    # The previous replay writes float32 predictions before the validator upcasts.
    number, _ = calculate_total_score_for_miner(
        paths.astype(np.float32).astype(float), ref, 60, CRYPTO_1H.scoring_intervals, CRYPTO_1H.vol_scoring_blocks
    )
    assert np.isfinite(number) and number >= 0
    return float(number)


def field_folder(cache, asset):
    return cache / "field" / "miner_scores/crypto-1h" / asset


def score_asset(archives, cache, asset):
    btc = original.bars(archives, "BTC")
    data = hype_data(cache) if asset == "HYPE" else original.bars(archives, asset)
    history = original.History(btc.loc[data.index], data)
    weights = json.loads((cache / "calendar.json").read_text())[asset]
    save = cache / "our-scores" / asset
    save.mkdir(parents=True, exist_ok=True)
    ref = pd.read_parquet(cache / "hype-reference.parquet").close if asset == "HYPE" else data.close
    for day in pd.date_range(START, END, inclusive="left"):
        output = save / f"{day.date()}.csv"
        file = field_folder(cache, asset) / f"date={day.date()}.parquet"
        if not file.exists():
            partial = file.with_suffix(".partial.parquet")
            assert partial.exists() and pd.read_parquet(partial).empty
            continue
        field = pd.read_parquet(file, columns=["start_time"])
        starts = pd.DatetimeIndex(field.start_time.unique()).sort_values()
        rows = []
        for t in starts:
            i = data.index.get_loc(t) - original.BAR_LAG
            labels = ref.reindex(pd.date_range(t, periods=61, freq="min")).to_numpy()
            if np.isnan(labels).any():
                raise RuntimeError(f"Incomplete reference: {asset} {t}")
            paths = history.paths(i, np.random.default_rng(int(t.timestamp()) + ASSETS.index(asset)))
            if asset == "HYPE":
                # Venue of the turnover signal is Binance. Anchor to native spot whenever the preceding close exists.
                native = ref.get(t - pd.Timedelta(minutes=original.BAR_LAG), np.nan)
                if np.isfinite(native):
                    paths *= native / history.close[i]
            raw = crps(paths, labels)
            adjusted = raw
            event = ""
            for release, kind in EVENTS:
                changed = stretch(paths, t, release, weights[kind])
                if changed is not None:
                    adjusted = crps(changed, labels)
                    event = kind
            rows.append((t, raw, adjusted, event))
        temp = output.with_suffix(".tmp")
        pd.DataFrame(rows, columns=["start", "plain", "calendar", "event"]).to_csv(temp, index=False)
        temp.replace(output)
        print(asset, day.date(), len(rows), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archives", type=Path)
    p.add_argument("cache", type=Path)
    p.add_argument("asset", choices=(*ASSETS, "fit"))
    args = p.parse_args()
    if args.asset == "fit":
        calendar_parameters(args.archives, args.cache)
    else:
        score_asset(args.archives, args.cache, args.asset)
