"""Illustrative DEX carry with spot candles as the proxy for historical funding oracle prices."""

import argparse
import json
import subprocess
from pathlib import Path

import pandas as pd
from carry import ASSETS, ENTRY, EXIT

API = "https://api.hyperliquid.xyz/info"


def query(cache, name, body):
    f = cache / (name + ".json")
    if not f.exists():
        data = subprocess.check_output(
            [
                "curl",
                "-fsSL",
                "--max-time",
                "60",
                "--retry",
                "3",
                "-H",
                "Content-Type: application/json",
                "--data",
                json.dumps(body),
                API,
            ]
        )
        json.loads(data)
        f.write_bytes(data)
    return json.loads(f.read_text())


def calculate(cache):
    meta = query(cache, "spot-meta", {"type": "spotMeta"})
    tokens = {r["index"]: r["name"] for r in meta["tokens"]}
    pairs = {tokens[r["tokens"][0]]: r["name"] for r in meta["universe"] if tokens[r["tokens"][1]] == "USDC"}

    def ms(t):
        return int(t.timestamp() * 1000)

    def prices(coin):
        candles = query(
            cache,
            "hl-price-" + coin,
            {
                "type": "candleSnapshot",
                "req": {"coin": coin, "interval": "1h", "startTime": ms(ENTRY), "endTime": ms(EXIT) + 1},
            },
        )
        return pd.Series(
            {pd.Timestamp(c["t"], unit="ms", tz="UTC"): float(c["o"]) for c in candles if c["s"] == coin}, dtype=float
        )

    snapshots = []
    for asset in ASSETS:
        rows = {}
        for i, start in enumerate(pd.date_range(ENTRY, EXIT, freq="14D")):
            end = min(start + pd.Timedelta(days=14), EXIT)
            data = query(
                cache,
                f"hl-funding-{asset}-{i}",
                {"type": "fundingHistory", "coin": asset, "startTime": ms(start), "endTime": ms(end)},
            )
            for r in data:
                assert r["coin"] == asset
                t = pd.Timestamp(r["time"], unit="ms", tz="UTC")
                h = t.round("h")
                assert abs(t - h) < pd.Timedelta(minutes=1)
                if ENTRY < h < EXIT:
                    rows[h] = float(r["fundingRate"])
        rates = pd.Series(rows).sort_index()
        expected = pd.date_range(ENTRY, EXIT, inclusive="neither", freq="h")
        assert rates.index.equals(expected), asset
        grid = pd.date_range(ENTRY, EXIT, freq="h")
        frozen = pd.DataFrame({"asset": asset, "funding_rate": rates.reindex(grid)}, index=grid)
        pair = pairs.get("U" + asset)
        frozen["spot_pair"] = pair
        if pair:
            frozen["spot_open"] = prices(pair).reindex(grid)
            frozen["perp_open"] = prices(asset).reindex(grid)
        snapshots.append(frozen.rename_axis("time").reset_index())
    return pd.concat(snapshots, ignore_index=True)


def summarize(snapshot):
    results = []
    for asset, group in snapshot.groupby("asset", sort=False):
        f = group.set_index("time").sort_index()
        assert f.index.equals(pd.date_range(ENTRY, EXIT, freq="h"))
        rates = f.funding_rate.iloc[1:-1]
        assert rates.notna().all()
        row = {
            "asset": asset,
            "settlements": len(rates),
            "flat_notional_gross_pct": 100 * rates.sum(),
            "negative_funding_hours": int((rates < 0).sum()),
        }
        spot, perp = f["spot_open"], f["perp_open"]
        if spot.notna().all() and perp.notna().all():
            assert spot.gt(0).all() and perp.gt(0).all()
            q = 1000 / spot[ENTRY]
            accrued = q * rates * spot.loc[rates.index]
            basis = q * ((spot[EXIT] - spot[ENTRY]) - (perp[EXIT] - perp[ENTRY]))
            turnover = q * (spot[EXIT] + spot[ENTRY] + perp[ENTRY] + perp[EXIT])
            fees = q * (0.0007 * (spot[ENTRY] + spot[EXIT]) + 0.00045 * (perp[ENTRY] + perp[EXIT]))
            net = accrued.sum() + basis - fees
            row.update(
                spot_pair=f.spot_pair.iloc[0],
                funding_proxy_usdc=accrued.sum(),
                basis_usdc=basis,
                fees_usdc=fees,
                pnl_usdc=net,
                pnl_after_extra_10bps_each_fill=net - 0.001 * turnover,
                positive_funding_months=int((accrued.resample("MS").sum() > 0).sum()),
            )
        else:
            row["coverage_note"] = "incomplete or absent U-prefixed USDC spot / perp price history"
        results.append(row)
    return pd.DataFrame(results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--refresh", action="store_true")
    args = p.parse_args()
    file = args.output.with_name("dex_hourly.csv.gz")
    if args.refresh or not file.exists():
        calculate(args.cache).to_csv(file, index=False, compression={"method": "gzip", "mtime": 0})
    data = summarize(pd.read_csv(file, parse_dates=["time"]))
    data.to_csv(args.output, index=False)
    print(data.round(3).to_string(index=False))
