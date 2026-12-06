#!/usr/bin/env python3
"""Read-only evidence checks for the ATLAS NEXRAD archive cutover."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any


OFFHOST_PREFIX_BYTES = 453734602
OFFHOST_PREFIX_SHA256 = "5ace672b948f28f1543679658771521da5d02e5453df7b62f91c28426ec27abd"
EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
MICROSECOND = timedelta(microseconds=1)


def time_key(value: Any) -> int:
    stamp = datetime.fromisoformat(str(value or "").strip().replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (stamp - EPOCH) // MICROSECOND


def time_label(value: int | None) -> str | None:
    if value is None:
        return None
    return (EPOCH + value * MICROSECOND).isoformat().replace("+00:00", "Z")


def add_extent(layers: dict[str, tuple[int, int, int]], layer: str, stamp: int) -> None:
    count, oldest, newest = layers.get(layer, (0, stamp, stamp))
    layers[layer] = count + 1, min(stamp, oldest), max(stamp, newest)


def report_extents(layers: dict[str, tuple[int, int, int]]) -> dict[str, Any]:
    return {
        layer: {"row_count": count, "oldest_at": time_label(oldest), "newest_at": time_label(newest)}
        for layer, (count, oldest, newest) in sorted(layers.items())
    }


def file_identity(stat: os.stat_result) -> tuple[int, int, int, int, int]:
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def seal_legacy(path: Path) -> dict:
    """Prove the old off-host export is an exact prefix of the stopped writer's file."""
    raw_hash, normalized_hash, prefix_hash = (hashlib.sha256() for _ in range(3))
    byte_count = line_count = row_count = 0
    first = last = oldest_ktlx_key = None
    oldest_ktlx = None
    layers: dict[str, tuple[int, int, int]] = {}
    last_line_complete = False
    with path.open("rb") as source:
        sealed = file_identity(os.fstat(source.fileno()))
        for line_count, line in enumerate(source, 1):
            remaining = OFFHOST_PREFIX_BYTES - byte_count
            if remaining > 0:
                prefix_hash.update(line[:remaining])
            byte_count += len(line)
            raw_hash.update(line)
            last_line_complete = line.endswith(b"\n")
            try:
                payload = line.decode("utf-8").strip()
                if not payload:
                    continue
                sample = json.loads(payload)
                if not isinstance(sample, dict):
                    raise ValueError("sample must be an object")
                layer = sample.get("layer")
                station = sample.get("station_id")
                if not isinstance(layer, str) or not layer or not isinstance(station, str) or not station:
                    raise ValueError("missing layer or station ID")
                stamp = time_key(sample.get("ts"))
            except ValueError as exc:
                raise ValueError(f"invalid legacy row at line {line_count}: {exc}") from exc
            normalized_hash.update(payload.encode("utf-8") + b"\n")
            if first is None:
                first = stamp
            last = stamp
            row_count += 1
            add_extent(layers, layer, stamp)
            if layer == "radar" and station == "KTLX" and (oldest_ktlx_key is None or stamp < oldest_ktlx_key):
                oldest_ktlx_key, oldest_ktlx = stamp, sample
        if sealed != file_identity(os.fstat(source.fileno())) or sealed != file_identity(path.stat()):
            raise RuntimeError("legacy file changed while being sealed")

    if byte_count < OFFHOST_PREFIX_BYTES or prefix_hash.hexdigest() != OFFHOST_PREFIX_SHA256:
        raise RuntimeError("legacy file does not start with the exact off-host export")
    if not last_line_complete or oldest_ktlx is None:
        raise RuntimeError("legacy file does not end on a complete line or has no KTLX sample")
    return {
        "ok": True,
        "path": str(path),
        "byte_count": byte_count,
        "raw_sha256": raw_hash.hexdigest(),
        "normalized_sha256": normalized_hash.hexdigest(),
        "offhost_prefix_bytes": OFFHOST_PREFIX_BYTES,
        "offhost_prefix_sha256": prefix_hash.hexdigest(),
        "line_count": line_count,
        "row_count": row_count,
        "first_sample_at": time_label(first),
        "last_sample_at": time_label(last),
        "oldest_ktlx_sample": oldest_ktlx,
        "layers": report_extents(layers),
    }


def verify_import(db_path: Path, legacy: dict) -> dict:
    """Match every sealed input row to the imported SQLite prefix in one snapshot."""
    if (
        not isinstance(legacy, dict)
        or legacy.get("ok") is not True
        or legacy.get("offhost_prefix_bytes") != OFFHOST_PREFIX_BYTES
        or legacy.get("offhost_prefix_sha256") != OFFHOST_PREFIX_SHA256
    ):
        raise ValueError("seal receipt does not identify the required off-host export")
    expected_count = legacy["row_count"]
    if type(expected_count) is not int or expected_count <= 0:
        raise ValueError("seal receipt does not have a positive row count")

    imported_hash = hashlib.sha256()
    imported_count = 0
    imported_layers: dict[str, tuple[int, int, int]] = {}
    uri = db_path.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True, timeout=60)) as db:
        db.execute("PRAGMA query_only=ON")
        db.execute("BEGIN")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version != 1:
            raise RuntimeError(f"unexpected SQLite user_version {version}")
        quick_check = db.execute("PRAGMA quick_check(1)").fetchone()[0]
        if quick_check != "ok":
            raise RuntimeError(f"SQLite quick_check failed: {quick_check}")

        rows = db.execute(
            "SELECT id, layer, ts, payload FROM status_samples WHERE id <= ? ORDER BY id",
            (expected_count,),
        )
        for imported_count, (row_id, layer, stamp, payload) in enumerate(rows, 1):
            if row_id != imported_count:
                raise RuntimeError(f"missing imported row ID {imported_count}")
            imported_hash.update(payload.encode("utf-8") + b"\n")
            add_extent(imported_layers, layer, stamp)
        if imported_count != expected_count or imported_hash.hexdigest() != legacy["normalized_sha256"]:
            raise RuntimeError("SQLite prefix count or ordered payload hash differs from the sealed legacy file")
        if report_extents(imported_layers) != legacy["layers"]:
            raise RuntimeError("SQLite prefix layer counts or time extents differ from the sealed legacy file")

        ktlx = db.execute(
            "SELECT payload FROM status_samples WHERE layer = 'radar' AND station_id = 'KTLX' "
            "AND id <= ? ORDER BY ts, id LIMIT 1",
            (expected_count,),
        ).fetchone()
        if ktlx is None or json.loads(ktlx[0]) != legacy["oldest_ktlx_sample"]:
            raise RuntimeError("oldest imported KTLX sample differs from the sealed legacy file")
        sqlite_layers = {
            layer: (count, oldest, newest)
            for layer, count, oldest, newest in db.execute(
                "SELECT layer, COUNT(*), MIN(ts), MAX(ts) FROM status_samples GROUP BY layer"
            )
        }
        layer_counts = dict(db.execute("SELECT layer, sample_count FROM status_layers"))
        if layer_counts != {layer: counts[0] for layer, counts in sqlite_layers.items()}:
            raise RuntimeError("SQLite status_layers counts differ from the stored sample counts")

        new_count, first_id, last_id, first_ts, last_ts = db.execute(
            "SELECT COUNT(*), MIN(id), MAX(id), MIN(ts), MAX(ts) FROM status_samples WHERE id > ?",
            (expected_count,),
        ).fetchone()
        new_station_count, placeholder_count = db.execute(
            "SELECT COUNT(DISTINCT station_id), COUNT(*) FILTER (WHERE station_id = 'nexrad-status-01') "
            "FROM status_samples WHERE id > ? AND layer = 'radar'",
            (expected_count,),
        ).fetchone()
        new_station = db.execute(
            "SELECT payload FROM status_samples WHERE id > ? AND layer = 'radar' "
            "AND station_id != 'nexrad-status-01' ORDER BY id LIMIT 1",
            (expected_count,),
        ).fetchone()

    return {
        "ok": True,
        "path": str(db_path),
        "user_version": version,
        "quick_check": quick_check,
        "imported_row_count": imported_count,
        "imported_normalized_sha256": imported_hash.hexdigest(),
        "sqlite_row_count": sum(layer_counts.values()),
        "sqlite_layers": report_extents(sqlite_layers),
        "new_row_count": new_count,
        "new_distinct_radar_stations": new_station_count,
        "new_relay_placeholder_count": placeholder_count,
        "first_new_id": first_id,
        "last_new_id": last_id,
        "first_new_at": time_label(first_ts),
        "last_new_at": time_label(last_ts),
        "oldest_ktlx_sample": json.loads(ktlx[0]),
        "new_station_sample": json.loads(new_station[0]) if new_station else None,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    seal = commands.add_parser("seal", help="seal the stopped legacy archive")
    seal.add_argument("legacy", type=Path)
    verify = commands.add_parser("verify", help="verify the imported archive")
    verify.add_argument("db", type=Path)
    verify.add_argument("seal_receipt", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "seal":
            result = seal_legacy(args.legacy)
        else:
            result = verify_import(args.db, json.loads(args.seal_receipt.read_text(encoding="utf-8")))
    except (OSError, sqlite3.Error, ValueError, KeyError, RuntimeError) as exc:
        parser.exit(1, f"archive verification failed: {exc}\n")
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))


if __name__ == "__main__":
    main()
