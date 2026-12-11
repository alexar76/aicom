"""Log paper signals and mature outcomes in SQLite using Binance public spot candles."""

import argparse
import json
import logging
import sqlite3
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import paper
from signal_rule import ALTS, HORIZONS, features

MINUTE = 60_000
API = "https://data-api.binance.vision/api/v3/klines"


def bars(symbol, first, last):
    query = urlencode(
        dict(
            symbol=symbol,
            interval="1m",
            startTime=first,
            endTime=last + MINUTE - 1,
            limit=(last - first) // MINUTE + 1,
        )
    )
    with urlopen(f"{API}?{query}", timeout=8) as response:  # noqa: S310
        rows = json.load(response)
    if [r[0] for r in rows] != list(range(first, last + 1, MINUTE)):
        raise ValueError(f"{symbol}: incomplete minute range")
    return rows


def initialize(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS alerts (
            symbol TEXT, entry_ms INTEGER, observed_ms INTEGER, btc_return REAL,
            alt_return REAL, turnover_ratio REAL, entry_open REAL,
            close15 REAL, close30 REAL, close60 REAL, PRIMARY KEY(symbol,entry_ms));
        CREATE TABLE IF NOT EXISTS heartbeat (
            symbol TEXT PRIMARY KEY, entry_ms INTEGER, observed_ms INTEGER);
    """)


def settle(db, now):
    pending = db.execute(
        "SELECT symbol,entry_ms,observed_ms,close15,close30 FROM alerts WHERE close60 IS NULL"
    ).fetchall()
    for symbol, entry, observed, close15, close30 in pending:
        # Use the first open after the observer received this alert.
        reference = (observed // MINUTE + 1) * MINUTE
        age = (now - reference) // MINUTE
        missing = [
            h
            for h, price in zip(HORIZONS, (close15, close30, None), strict=True)
            if h <= age and price is None
        ]
        if not missing:
            continue
        rows = bars(symbol, reference, reference + (missing[-1] - 1) * MINUTE)
        prices = [float(rows[h - 1][4]) if h <= len(rows) else None for h in HORIZONS]
        with db:
            db.execute(
                "UPDATE alerts SET entry_open=?, close15=COALESCE(close15,?), "
                "close30=COALESCE(close30,?),close60=COALESCE(close60,?) "
                "WHERE symbol=? AND entry_ms=?",
                (float(rows[0][1]), *prices, symbol, entry),
            )


def observe(db, entry):
    first, last = entry - 65 * MINUTE, entry - MINUTE
    btc = [float(r[4]) for r in bars("BTCUSDT", first, last)]
    for symbol in ALTS:
        rows = bars(symbol, first, last)
        observed = time.time_ns() // 1_000_000
        # Do not backdate an alert after network delay or laptop sleep.
        if observed >= entry + MINUTE:
            return
        f = features(btc, [float(r[4]) for r in rows], [float(r[7]) for r in rows], 64)
        with db:
            db.execute("INSERT OR REPLACE INTO heartbeat VALUES(?,?,?)", (symbol, entry, observed))
            recent = db.execute(
                "SELECT 1 FROM alerts WHERE symbol=? AND entry_ms>?", (symbol, entry - 60 * MINUTE)
            ).fetchone()
            if f.signal and not recent:
                db.execute(
                    "INSERT OR IGNORE INTO alerts "
                    "(symbol,entry_ms,observed_ms,btc_return,alt_return,turnover_ratio) "
                    "VALUES(?,?,?,?,?,?)",
                    (symbol, entry, observed, *f),
                )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    args.database.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(args.database)
    initialize(db)
    while True:
        now = time.time_ns() // 1_000_000
        entry = now // MINUTE * MINUTE
        try:
            observe(db, entry)
            settle(db, now)
            paper.update(db)
        except Exception:
            if args.once:
                raise
            logging.exception("Observation interrupted")
        if args.once:
            return
        time.sleep(max(1, (entry + MINUTE + 1500) / 1000 - time.time()))


if __name__ == "__main__":
    main()
