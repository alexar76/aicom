"""Score HESTIA on BX's published outcome bins and compare identical miner rows."""

import argparse
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from scipy.special import ndtr
from score import ASSETS, hype_data, original

CUT = pd.Timestamp("2026-11-26T23:35:00Z")
END = pd.Timestamp("2026-12-01T00:00:00Z")
HERE = Path(__file__).parent


def evaluate(archives, cache):
    path = cache / "bx-src/sn50-validator/sn50/bx_density.py"
    spec = importlib.util.spec_from_file_location("bx_density", path)
    density = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = density
    spec.loader.exec_module(density)

    peers = pd.read_parquet(cache / "bx-peer.parquet")
    peers = peers[peers.start_time.between(CUT.timestamp(), END.timestamp(), inclusive="left")].copy()
    peers["p"] = np.exp(peers.ln_p)
    key = ["asset", "start_time", "horizon_min"]
    grouped = peers.groupby(key)
    assert grouped[["kstar", "sigma"]].nunique().eq(1).all().all()
    assert not peers.duplicated(key + ["hotkey"]).any()
    realized = grouped.agg(
        kstar=("kstar", "first"), sigma=("sigma", "first"), crowd=("p", "mean"), peer_count=("p", "size")
    ).reset_index()
    bitcoin = original.bars(archives, "BTC")
    rows = []
    for pos, asset in enumerate(ASSETS):
        bars = hype_data(cache) if asset == "HYPE" else original.bars(archives, asset)
        history = original.History(bitcoin.loc[bars.index], bars)
        data = realized[realized.asset.eq(asset)]
        for t, part in data.groupby("start_time"):
            part = part.sort_values("horizon_min")
            assert part.horizon_min.tolist() == list(density.HORIZONS["1h"])
            assert part.sigma.nunique() == 1
            minute = bars.index.get_loc(pd.to_datetime(t, unit="s", utc=True)) - original.BAR_LAG
            paths = history.paths(minute, np.random.default_rng(t + pos))
            probs = density.kt(density.counts_from_paths(paths, part.sigma.iloc[0], "1h"))
            which = part.kstar.to_numpy()
            scores = probs[np.arange(len(part)), which]
            rows.append(part.assign(model=scores, gaussian=np.diff(ndtr(density.EDGES))[which]))
    mine = pd.concat(rows, ignore_index=True)
    mine.to_csv(HERE / "bx_rounds.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})
    aligned = peers.merge(mine[key + ["model"]], on=key, validate="many_to_one")
    summary = []
    for asset, group in mine.groupby("asset"):
        comp = aligned[aligned.asset.eq(asset)].copy()
        comp["delta"] = comp.ln_p - np.log(comp.model)
        keys = comp.groupby("hotkey").delta.agg(["size", "mean"])
        keys = keys[keys["size"] >= len(group) / 2]
        summary.append(
            {
                "asset": asset,
                "prompts": group.start_time.nunique(),
                "horizons": len(group),
                "model": np.log(group.model).mean(),
                "gaussian": np.log(group.gaussian).mean(),
                "crowd": np.log(group.crowd).mean(),
                "rank": 1 + int((keys["mean"] > 0).sum()),
                "eligible_plus_bot": len(keys) + 1,
            }
        )
    # Fit a two-forecast mixture only on already settled earlier horizons, validate by half-day.
    t = pd.to_datetime(mine.start_time, unit="s", utc=True)
    settled = t + pd.to_timedelta(mine.horizon_min + 2, unit="min")
    blocks = []
    for block in sorted(t.dt.floor("12h").unique()):
        test = t.dt.floor("12h").eq(block)
        past = mine[settled < block]
        if len(past) < 600:
            continue

        def loss(w, past=past):
            return -np.log(past.crowd + w * (past.model - past.crowd)).mean()

        interior = minimize_scalar(loss, bounds=(0, 1), method="bounded").x
        w = min([0, interior, 1], key=loss)
        g = mine[test]
        gain = np.log1p(w * (g.model / g.crowd - 1))
        blocks.append(
            {
                "block": block,
                "known_fit": len(past),
                "rows": len(g),
                "own_fraction": w,
                "average_gain": gain.mean(),
                "total_gain": gain.sum(),
            }
        )
    pd.DataFrame(blocks).to_csv(HERE / "bx_ensemble.csv", index=False)
    print(pd.DataFrame(summary).to_string(index=False))
    pd.DataFrame(summary).to_csv(HERE / "bx_by_asset.csv", index=False)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("archives", type=Path)
    p.add_argument("cache", type=Path)
    args = p.parse_args()
    evaluate(args.archives, args.cache)
