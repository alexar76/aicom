"""Fetch public research snapshots. Input files are cached outside Git."""

import argparse
import csv
import io
import json
import subprocess
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, time, timedelta
from pathlib import Path
from urllib.parse import quote

FIRST = date(2026, 6, 1)
DAYS = 183
TICKERS = ["SPY", "QQQ", "GLD", "USO", "^VIX"]


def fetch(item):
    file, url = item
    if not file.exists():
        part = file.with_suffix(file.suffix + ".part")
        subprocess.run(
            ["curl", "-A", "Mozilla/5.0", "-fsSL", "--max-time", "45", "--retry", "2", "-o", str(part), url], check=True
        )
        part.replace(file)


def download(root):
    root.mkdir(exist_ok=True, parents=True)
    jobs = [
        (
            root / f"{s}.json",
            "https://query1.finance.yahoo.com/v8/finance/chart/"
            + quote(s)
            + "?period1=1780185600&period2=1796169600&interval=1d",
        )
        for s in TICKERS
    ]
    jobs.extend(
        [
            (root / "coinbase.json", "https://status.exchange.coinbase.com/api/v2/incidents.json"),
            (
                root / "network.json",
                "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc,eth&metrics=TxCnt&frequency=1d&start_time=2026-05-30&end_time=2026-11-30&page_size=1000",
            ),
            (root / "gas.csv", "https://etherscan.io/chart/gasprice?output=csv"),
            (root / "utilization.csv", "https://etherscan.io/chart/networkutilization?output=csv"),
        ]
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(fetch, jobs))
    for day in range(DAYS):
        stamp = (FIRST + timedelta(days=day)).strftime("%Y%m%d140000")
        jobs.append((root / (stamp + ".zip"), f"https://data.gdeltproject.org/gdeltv2/{stamp}.export.CSV.zip"))

    # A missing fixed snapshot is recorded by the analyzer, never treated as zero conflict.
    def archive(item):
        try:
            fetch(item)
        except subprocess.CalledProcessError:
            print("Unavailable", item[0].name, flush=True)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(archive, jobs[len(TICKERS) + 4 :]))


def ethereum_blocks(root):
    # Mainnet beacon genesis timestamp and 12-second slots.
    import time as clock

    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.mount(
        "https://",
        HTTPAdapter(max_retries=Retry(total=4, backoff_factor=2, status_forcelist=(429, 500, 502, 503, 504))),
    )
    for offset in range(DAYS):
        day = FIRST + timedelta(days=offset)
        moment = datetime.combine(day, time(13, 55), tzinfo=UTC)
        file = root / f"{day}.header.json"
        if file.exists():
            continue
        slot = (int(moment.timestamp()) - 1606824023) // 12
        for candidate in range(slot, slot - 20, -1):
            clock.sleep(0.6)
            res = session.get(
                f"https://ethereum-beacon-api.publicnode.com/eth/v1/beacon/blinded_blocks/{candidate}", timeout=30
            )
            if res.status_code == 404:
                continue
            res.raise_for_status()
            payload = res.json()
            assert payload["finalized"] and int(payload["data"]["message"]["slot"]) == candidate
            header = payload["data"]["message"]["body"]["execution_payload_header"]
            assert 0 <= moment.timestamp() - int(header["timestamp"]) < 300
            file.write_text(json.dumps(header))
            break
        else:
            raise ValueError(f"No finalized block near {moment}")


def gdelt_counts(path):
    ids, conflict = set(), set()
    with zipfile.ZipFile(path) as z, z.open(z.namelist()[0]) as raw:
        for row in csv.reader(io.TextIOWrapper(raw, encoding="utf-8"), delimiter="\t", quoting=csv.QUOTE_NONE):
            if len(row) != 61:
                raise ValueError(f"{path}: invalid GDELT schema")
            if row[-2] != path.stem:
                raise ValueError(f"{path}: unexpected DATEADDED")
            ids.add(row[0])
            if row[28] in {"18", "19", "20"}:
                conflict.add(row[0])
    return len(conflict), len(ids)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    root = parser.parse_args().cache
    download(root)
    ethereum_blocks(root)
