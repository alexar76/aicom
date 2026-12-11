"""Replay monthly Binance spot 1m ZIP files with SHA-256 sidecars. Python 3.11+."""

import argparse
import calendar
import csv
import hashlib
import io
import json
import zipfile
from array import array
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from signal_rule import ALTS, HORIZONS, features, hit


def read_month(folder, symbol, month):
    year, number = map(int, month.split("-"))
    start = int(datetime(year, number, 1, tzinfo=UTC).timestamp())
    count = calendar.monthrange(year, number)[1] * 1440
    file = folder / f"{symbol}-1m-{month}.zip"
    digest = hashlib.sha256(file.read_bytes()).hexdigest()
    if digest != Path(str(file) + ".CHECKSUM").read_text().split()[0]:
        raise ValueError(f"{file}: checksum mismatch")
    opens, highs, closes, volumes = (array("d") for _ in range(4))
    with zipfile.ZipFile(file) as z, z.open(file.stem + ".csv") as raw:
        for i, row in enumerate(csv.reader(io.TextIOWrapper(raw))):
            scale = 1_000_000 if int(row[0]) >= 10**15 else 1000
            expected = (start + i * 60) * scale
            if int(row[0]) != expected or int(row[6]) != expected + 60 * scale - 1:
                raise ValueError(f"{file}: minute gap at row {i}")
            opens.append(float(row[1]))
            highs.append(float(row[2]))
            closes.append(float(row[4]))
            volumes.append(float(row[7]))
    if len(opens) != count:
        raise ValueError(f"{file}: incomplete month")
    return start, opens, highs, closes, volumes, digest


def replay(folder, months, out):
    out.mkdir(parents=True, exist_ok=True)
    stats = defaultdict(lambda: [0, 0, 0, 0])
    checksums = {}
    with (out / "signals.csv").open("w", newline="") as log:
        writer = csv.writer(log, lineterminator="\n")
        writer.writerow(
            [
                "entry_utc",
                "symbol",
                "btc_return_5m",
                "alt_return_5m",
                "turnover_ratio",
                "entry_open",
                "close_15",
                "close_30",
                "close_60",
                "first_touch_minute",
            ]
        )
        for month in months:
            start, _, _, btc, _, digest = read_month(folder, "BTCUSDT", month)
            checksums[f"BTCUSDT-{month}"] = digest
            for symbol in ALTS:
                _, opens, highs, closes, vols, digest = read_month(folder, symbol, month)
                checksums[f"{symbol}-{month}"] = digest
                last = defaultdict(lambda: -60)
                for i in range(64, len(btc) - 60):
                    f = features(btc, closes, vols, i)
                    modes = ["all"]
                    if f.lagging and f.btc:
                        modes.append("btc_lag")
                    if f.lagging and f.volume:
                        modes.append("vol_lag")
                    if f.signal:
                        modes.append("combined")
                    entry = opens[i + 1]
                    for mode in modes:
                        if mode != "all" and i - last[mode] < 60:
                            continue
                        last[mode] = i
                        counts = stats[month, symbol, mode]
                        counts[0] += 1
                        for j, horizon in enumerate(HORIZONS, 1):
                            counts[j] += hit(entry, closes[i + horizon])
                        if mode == "combined":
                            time = datetime.fromtimestamp(start + (i + 1) * 60, UTC)
                            first_touch = next(
                                (h for h in range(1, 61) if hit(entry, highs[i + h])), None
                            )
                            writer.writerow(
                                [
                                    time.isoformat(),
                                    symbol,
                                    f.btc_return,
                                    f.alt_return,
                                    round(f.relative_volume, 10),
                                    entry,
                                    *(closes[i + h] for h in HORIZONS),
                                    first_touch,
                                ]
                            )
    report = {
        "sha256": checksums,
        "count_fields": ["alerts_or_minutes", "hit15", "hit30", "hit60"],
        "counts": [
            {"month": m, "symbol": s, "rule": r, "values": v}
            for (m, s, r), v in sorted(stats.items())
        ],
    }
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    parser.add_argument("months", nargs="+", help="YYYY-MM")
    args = parser.parse_args()
    replay(args.archive_dir, sorted(set(args.months)), args.output_dir)
