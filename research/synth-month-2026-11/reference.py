"""Reconstruct the native HYPE scoring minute tape from overlapping validator paths."""

import argparse
import datetime as dt
import json
import time
from pathlib import Path

import pandas as pd
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ASSETS = ("BTC", "ETH", "SOL", "XRP", "HYPE")
URL = "https://api.synthdata.co/validation/"
START = pd.Timestamp("2026-10-25T00:00Z")
END = pd.Timestamp("2026-12-01T00:00Z")


def session():
    s = requests.Session()
    s.mount(
        "https://",
        HTTPAdapter(max_retries=Retry(total=5, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))),
    )
    return s


def get(s, endpoint, **params):
    r = s.get(URL + endpoint, params={"time_length": 3600, "time_increment": 60, **params}, timeout=45)
    r.raise_for_status()
    return r.json()


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def tape(folder):
    folder.mkdir(exist_ok=True, parents=True)
    s = session()
    cache = folder / "hype-paths"
    cache.mkdir(exist_ok=True)
    picked = []
    directory = folder / "field/miner_scores/crypto-1h/HYPE"
    for day in pd.date_range(START, END, inclusive="left"):
        file = directory / f"date={day.date()}.parquet"
        if not file.exists() and pd.read_parquet(file.with_suffix(".partial.parquet")).empty:
            continue
        starts = pd.DatetimeIndex(pd.read_parquet(file, columns=["start_time"]).start_time.unique()).sort_values()
        last = starts[0]
        picked.append(last)
        while last < starts[-1]:
            j = starts.searchsorted(last + dt.timedelta(hours=1), side="right") - 1
            last = starts[max(j, starts.get_loc(last) + 1)]
            picked.append(last)
        for t in picked:
            fetch_path(s, t, cache)
        picked = []
        print(day.date(), len(starts), flush=True)
    seen = {}
    for f in sorted(cache.glob("*.json")):
        t = pd.to_datetime(f.stem, format="%Y%m%d%H%M", utc=True)
        for k, x in enumerate(json.loads(f.read_text())):
            if x is None:
                continue
            assert x > 0
            minute = t + dt.timedelta(minutes=k)
            if minute in seen and abs(seen[minute] - x) > 1e-8:
                raise ValueError(f"Different validator reference prices at {minute}")
            seen[minute] = x
    pd.Series(seen, name="close").sort_index().rename_axis("time").to_frame().to_parquet(
        folder / "hype-reference.parquet"
    )
    print("covered", len(seen), min(seen), max(seen), flush=True)


def fetch_path(s, t, cache):
    f = cache / (t.strftime("%Y%m%d%H%M") + ".json")
    if not f.exists():
        res = get(s, "realized-path", asset="HYPE", start_time=stamp(t))
        assert pd.Timestamp(res["start_time"]) == t and res["asset"] == "HYPE" and len(res["real_prices"]) == 61
        f.write_text(json.dumps(res["real_prices"]))
        time.sleep(0.65)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    tape(p.parse_args().folder)
