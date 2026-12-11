"""Fixed-quantity, unlevered-notional spot / short USDT perp historical illustration."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from sources import fetch

ASSETS = ["BTC", "ETH", "SOL", "XRP"]
MONTHS = ["2026-" + str(m).zfill(2) for m in range(6, 12)]
ENTRY = pd.Timestamp("2026-06-01T01:00Z")
EXIT = pd.Timestamp("2026-11-30T23:00Z")


def files(folder, asset, kind):
    symbol = asset + "USDT"
    interval = "" if kind == "fundingRate" else "1h/"
    prefix = "fundingRate" if not interval else "1h"
    for m in MONTHS:
        name = f"{symbol}-{prefix}-{m}.zip"
        yield (
            folder / (kind + "-" + name),
            f"https://data.binance.vision/data/futures/um/monthly/{kind}/{symbol}/{interval}{name}",
        )


def opens(paths):
    data = pd.concat([pd.read_csv(p, header=None, usecols=[0, 1], dtype=str) for p in paths])
    data = data.loc[data[0].str.isdigit()]
    stamp = pd.to_numeric(data[0])
    unit = "us" if stamp.iloc[0] > 10**15 else "ms"
    series = pd.Series(data[1].astype(float).to_numpy(), index=pd.to_datetime(stamp, unit=unit, utc=True))
    assert series.index.is_unique and series.index.is_monotonic_increasing and series.gt(0).all()
    return series


def run(folder, spot):
    jobs = [j for a in ASSETS for kind in ("fundingRate", "markPriceKlines", "klines") for j in files(folder, a, kind)]
    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(fetch, jobs))
    rows = []
    for a in ASSETS:
        paths = {kind: [p for p, _ in files(folder, a, kind)] for kind in ("markPriceKlines", "klines", "fundingRate")}

        marks = opens(paths["markPriceKlines"])
        perp = opens(paths["klines"])
        cash = opens([spot / f"{a}USDT-1m-{m}.zip" for m in MONTHS])
        rates = pd.concat([pd.read_csv(p) for p in paths["fundingRate"]])
        times = pd.to_datetime(rates.calc_time, unit="ms", utc=True)
        rates = rates.set_index(times)
        assert times.is_unique and times.is_monotonic_increasing
        rates = rates.loc[(rates.index > ENTRY) & (rates.index < EXIT)]
        hours = rates.index.round("h")
        assert (abs(rates.index - hours) < pd.Timedelta(seconds=30)).all()
        assert (
            hours[1:] - hours[:-1] == pd.to_timedelta(rates.funding_interval_hours.iloc[1:].to_numpy(), unit="h")
        ).all()
        assert hours[0] - ENTRY <= pd.Timedelta(hours=rates.funding_interval_hours.iloc[0])
        assert EXIT - hours[-1] <= pd.Timedelta(hours=rates.funding_interval_hours.iloc[-1])
        q = 1000 / cash[ENTRY]
        for missing_day in sorted(set(hours.difference(marks.index).date)):
            name = f"{a}USDT-1m-{missing_day}.zip"
            patch = folder / ("markPriceKlines-" + name)
            url = f"https://data.binance.vision/data/futures/um/daily/markPriceKlines/{a}USDT/1m/{name}"
            fetch((patch, url))
            marks = marks.combine_first(opens([patch]))
        funding = q * rates.last_funding_rate.to_numpy() * marks.loc[hours].to_numpy()
        basis = q * ((cash[EXIT] - cash[ENTRY]) - (perp[EXIT] - perp[ENTRY]))
        fees = q * (0.001 * (cash[ENTRY] + cash[EXIT]) + 0.0005 * (perp[ENTRY] + perp[EXIT]))
        monthly = pd.Series(funding, index=hours).groupby(hours.month).sum()
        rows.append(
            {
                "asset": a,
                "settlements": len(rates),
                "funding_usdt": funding.sum(),
                "basis_usdt": basis,
                "assumed_fees_usdt": fees,
                "pnl_usdt": funding.sum() + basis - fees,
                "positive_funding_months": int((monthly > 0).sum()),
            }
        )
    return pd.DataFrame(rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("cache", "spot", "output"):
        p.add_argument(arg, type=Path)
    args = p.parse_args()
    result = run(args.cache, args.spot)
    result.to_csv(args.output, index=False)
    print(result.round(3).to_string(index=False))
