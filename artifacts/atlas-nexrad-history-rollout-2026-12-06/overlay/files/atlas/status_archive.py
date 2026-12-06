"""Durable, indexed snapshots of the status ATLAS observed for each instrument.

The archive records observations from its sampler. A gap says nothing about
whether an instrument was up or down.
"""

from __future__ import annotations

import gzip
import json
import logging
import os
import sqlite3
import threading
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

logger = logging.getLogger(__name__)

DEFAULT_RETENTION_DAYS = 730
DEFAULT_MAX_ROWS = None  # An optional operator override, independent of the time window.
_LOCK_TIMEOUT_S = 60
_ISO = "%Y-%m-%dT%H:%M:%SZ"
_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_DEGRADED_STATUS_WORDS = ("down", "out", "outage", "maint", "offline", "inop", "fail")
_SCHEMA = """
CREATE TABLE IF NOT EXISTS status_samples (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    layer TEXT NOT NULL,
    station_id TEXT NOT NULL,
    ts INTEGER NOT NULL,
    degraded INTEGER NOT NULL,
    payload TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS status_by_station ON status_samples(layer, station_id, ts, id, degraded);
CREATE INDEX IF NOT EXISTS status_by_time ON status_samples(layer, ts);
CREATE TABLE IF NOT EXISTS status_layers (
    layer TEXT PRIMARY KEY,
    sample_count INTEGER NOT NULL
) WITHOUT ROWID;
"""
_INSERT = "INSERT INTO status_samples(layer, station_id, ts, degraded, payload) VALUES (?, ?, ?, ?, ?)"
_UPDATE_COUNTS = """
INSERT INTO status_layers(layer, sample_count) VALUES (?, ?)
ON CONFLICT(layer) DO UPDATE SET sample_count = sample_count + excluded.sample_count
"""


def _legacy_path() -> Path:
    configured = os.environ.get("ATLAS_STATUS_ARCHIVE_PATH", "").strip()
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[1] / "data" / "status-archive.jsonl"


def _int_env(name: str, default: int | None) -> int | None:
    try:
        value = int(os.environ.get(name, ""))
    except ValueError:
        return default
    return value if value > 0 else default


def parse_iso(value: Any) -> datetime | None:
    """Interpret timestamps without an offset as UTC, as in the legacy archive."""
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    value = str(value or "").strip()
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _time_key(stamp: datetime) -> int:
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return (stamp - _EPOCH) // timedelta(microseconds=1)


def _time_label(key: int | None) -> str | None:
    if key is None:
        return None
    return (_EPOCH + timedelta(microseconds=key)).isoformat().replace("+00:00", "Z")


def is_degraded(sample: dict[str, Any]) -> bool:
    text = " ".join(str(sample.get(key) or "") for key in ("status", "operability")).lower()
    return any(word in text for word in _DEGRADED_STATUS_WORDS)


def _window_filter(
    layer: str, station_ids: Iterable[str] | None, start: datetime | None, end: datetime | None,
) -> tuple[str, list[Any]]:
    wanted = sorted({str(station).strip() for station in station_ids or () if str(station).strip()})
    conditions = ["layer = ?"]
    params: list[Any] = [layer]
    if wanted:
        conditions.append(f"station_id IN ({', '.join('?' for _ in wanted)})")
        params.extend(wanted)
    if start is not None:
        conditions.append("ts >= ?")
        params.append(_time_key(start))
    if end is not None:
        conditions.append("ts <= ?")
        params.append(_time_key(end))
    return " AND ".join(conditions), params


def _layer_extent(db: sqlite3.Connection, layer: str) -> dict[str, Any]:
    count = db.execute("SELECT sample_count FROM status_layers WHERE layer = ?", (layer,)).fetchone()
    first = db.execute("SELECT MIN(ts) FROM status_samples WHERE layer = ?", (layer,)).fetchone()[0]
    last = db.execute("SELECT MAX(ts) FROM status_samples WHERE layer = ?", (layer,)).fetchone()[0]
    return {
        "archive_start": _time_label(first),
        "archive_end": _time_label(last),
        "layer_sample_count": count[0] if count else 0,
    }


def _enable_wal(db: sqlite3.Connection) -> None:
    # SQLite can return BUSY immediately when two openers first change the journal mode.
    deadline = time.monotonic() + _LOCK_TIMEOUT_S
    while True:
        try:
            if db.execute("PRAGMA journal_mode").fetchone()[0] != "wal":
                db.execute("PRAGMA journal_mode=WAL").fetchone()
            return
        except sqlite3.OperationalError as error:
            busy = error.sqlite_errorcode in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED)
            if not busy or time.monotonic() >= deadline:
                raise
            time.sleep(0.05)


class StatusArchive:
    """SQLite archive with one-time transactional import of the previous JSONL file."""

    def __init__(self, path: Path | None = None, *, legacy_path: Path | None = None) -> None:
        if path is not None and Path(path).suffix == ".jsonl" and legacy_path is None:
            legacy_path, path = Path(path), Path(path).with_suffix(".sqlite3")
        if path is None:
            legacy_path = Path(legacy_path) if legacy_path is not None else _legacy_path()
            configured = os.environ.get("ATLAS_STATUS_ARCHIVE_DB_PATH", "").strip()
            path = Path(configured) if configured else legacy_path.with_suffix(".sqlite3")
        self.path = Path(path)
        self.legacy_path = Path(legacy_path) if legacy_path is not None else self.path.with_suffix(".jsonl")
        self._init_lock = threading.Lock()
        self._ready = False

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self.path, timeout=_LOCK_TIMEOUT_S)

    def _ensure_ready(self) -> None:
        with self._init_lock:
            if self._ready:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with closing(self._connect()) as db, db:
                _enable_wal(db)
                db.execute("BEGIN IMMEDIATE")
                if db.execute("PRAGMA user_version").fetchone()[0] == 0:
                    for statement in _SCHEMA.split(";"):
                        if statement.strip():
                            db.execute(statement)
                    self._import_legacy(db)
                    db.execute("PRAGMA user_version=1")
            self._ready = True

    def _import_legacy(self, db: sqlite3.Connection) -> None:
        if not self.legacy_path.is_file():
            return
        opener = gzip.open if self.legacy_path.suffix == ".gz" else open
        counts: Counter[str] = Counter()
        invalid = 0
        batch: list[tuple[str, str, int, bool, str]] = []
        with opener(self.legacy_path, "rt", encoding="utf-8") as source:
            for line in source:
                line = line.strip()
                if not line:
                    continue
                try:
                    sample = json.loads(line)
                except ValueError:
                    invalid += 1
                    continue
                if not isinstance(sample, dict):
                    invalid += 1
                    continue
                layer = sample.get("layer")
                station = sample.get("station_id")
                stamp = parse_iso(sample.get("ts"))
                if not isinstance(layer, str) or not layer or not isinstance(station, str) or not station or stamp is None:
                    invalid += 1
                    continue
                batch.append((layer, station, _time_key(stamp), is_degraded(sample), line))
                counts[layer] += 1
                if len(batch) >= 10_000:
                    db.executemany(_INSERT, batch)
                    batch.clear()
        db.executemany(_INSERT, batch)
        db.executemany(_UPDATE_COUNTS, counts.items())
        logger.info("Legacy status archive copied: %d samples, %d invalid lines", counts.total(), invalid)

    def append(self, layer: str, rows: Iterable[dict[str, Any]], *, ts: datetime | None = None) -> int:
        """Record one sample per row and return the number written."""
        key = _time_key((ts or _utc_now()).replace(microsecond=0))
        stamp = (_EPOCH + timedelta(microseconds=key)).strftime(_ISO)
        layer = str(layer or "").strip()
        if not layer:
            return 0
        samples: list[tuple[str, str, int, bool, str]] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            station_id = str(row.get("station_id") or row.get("radar_id") or row.get("id") or "").strip()[:96]
            if not station_id:
                continue
            values = row.get("values") if isinstance(row.get("values"), dict) else {}
            sample = {
                "ts": stamp,
                "layer": layer,
                "station_id": station_id,
                "status": str(row.get("status") or "")[:48] or None,
                "operability": str(row.get("operability") or "")[:48] or None,
                "lat": _num_or_none(row.get("lat")),
                "lon": _num_or_none(row.get("lon")),
                "live": bool(row.get("live")),
                "values": {
                    k: v for k, v in values.items()
                    if isinstance(v, (int, float)) and not isinstance(v, bool)
                },
            }
            payload = json.dumps(sample, ensure_ascii=False, separators=(",", ":"))
            samples.append((layer, station_id, key, is_degraded(sample), payload))
        if not samples:
            return 0
        self._ensure_ready()
        with closing(self._connect()) as db, db:
            db.executemany(_INSERT, samples)
            db.execute(_UPDATE_COUNTS, (layer, len(samples)))
        return len(samples)

    def prune(self, *, now: datetime | None = None) -> int:
        """Expire old samples. Apply a row cap only when explicitly configured."""
        days = _int_env("ATLAS_STATUS_ARCHIVE_DAYS", DEFAULT_RETENTION_DAYS) or DEFAULT_RETENTION_DAYS
        max_rows = _int_env("ATLAS_STATUS_ARCHIVE_MAX_ROWS", DEFAULT_MAX_ROWS)
        cutoff = _time_key((now or _utc_now()).replace(microsecond=0) - timedelta(days=days))
        self._ensure_ready()
        dropped: Counter[str] = Counter()
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            counts = dict(db.execute("SELECT layer, sample_count FROM status_layers"))
            for layer in counts:
                result = db.execute("DELETE FROM status_samples WHERE layer = ? AND ts < ?", (layer, cutoff))
                dropped[layer] = result.rowcount
            if max_rows is not None:
                excess = sum(counts.values()) - dropped.total() - max_rows
                if excess > 0:
                    removed = db.execute(
                        "DELETE FROM status_samples WHERE id IN (SELECT id FROM status_samples ORDER BY id LIMIT ?) "
                        "RETURNING layer", (excess,),
                    )
                    dropped.update(layer for (layer,) in removed)
            db.executemany(_UPDATE_COUNTS, ((layer, -count) for layer, count in dropped.items() if count))
        return dropped.total()

    def window(
        self,
        *,
        layer: str,
        station_ids: Iterable[str] | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        limit: int = 20_000,
    ) -> dict[str, Any]:
        """Read a bounded window and the full layer's recorded extent for attestations."""
        where, params = _window_filter(layer, station_ids, start, end)
        limit = max(1, limit)
        self._ensure_ready()
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            extent = _layer_extent(db, layer)
            rows = db.execute(
                f"SELECT payload FROM status_samples WHERE {where} ORDER BY ts, id LIMIT ?",
                (*params, limit + 1),
            ).fetchall()
        samples = [json.loads(payload) for (payload,) in rows[:limit]]
        return {
            "samples": samples,
            "sample_count": len(samples),
            **extent,
            "truncated": len(rows) > limit,
        }

    def summarize_window(
        self,
        *,
        layer: str,
        station_ids: Iterable[str] | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> dict[str, Any]:
        """Compute complete per-station counts for a signed attestation without loading payloads."""
        where, params = _window_filter(layer, station_ids, start, end)
        self._ensure_ready()
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            extent = _layer_extent(db, layer)
            rows = db.execute(
                f"""SELECT station_id, COUNT(*), MIN(ts), MAX(ts), SUM(degraded),
                           MIN(CASE WHEN degraded THEN ts END), MAX(CASE WHEN degraded THEN ts END)
                    FROM status_samples WHERE {where} GROUP BY station_id""",
                params,
            ).fetchall()
        return {
            **extent,
            "sample_count": sum(row[1] for row in rows),
            "truncated": False,
            "stations": {
                station: {
                    "samples": count,
                    "first_ts": _time_label(first),
                    "last_ts": _time_label(last),
                    "degraded_samples": degraded,
                    "degraded_first_ts": _time_label(first_degraded),
                    "degraded_last_ts": _time_label(last_degraded),
                }
                for station, count, first, last, degraded, first_degraded, last_degraded in rows
            },
        }

    def search(
        self,
        station_id: str,
        *,
        start: datetime,
        end: datetime,
        limit: int = 1000,
        cursor: str | None = None,
    ) -> dict[str, Any]:
        """Return a page of NEXRAD observations for an exact station and inclusive UTC window."""
        first = _time_key(start)
        last = _time_key(end)
        if not station_id or first > last or not 1 <= limit <= 1000:
            raise ValueError("a station, an ordered time window and a limit of 1–1000 are required")
        self._ensure_ready()
        conditions = "layer = 'radar' AND station_id = ? AND ts BETWEEN ? AND ?"
        params: list[Any] = [station_id, first, last]
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            if cursor is not None:
                if not cursor.isascii() or not cursor.isdecimal() or len(cursor) > 19 or int(cursor) > 2**63 - 1:
                    raise ValueError("invalid status history cursor")
                anchor = db.execute(
                    f"SELECT ts, id FROM status_samples WHERE {conditions} AND id = ?",
                    (*params, int(cursor)),
                ).fetchone()
                if anchor is None:
                    raise ValueError("cursor is outside this station and time window")
                conditions += " AND (ts, id) > (?, ?)"
                params.extend(anchor)
            rows = db.execute(
                f"SELECT id, payload FROM status_samples WHERE {conditions} ORDER BY ts, id LIMIT ?",
                (*params, limit + 1),
            ).fetchall()
        samples = [json.loads(payload) for _, payload in rows[:limit]]
        return {
            "station_id": station_id,
            "start": _time_label(first),
            "end": _time_label(last),
            "samples": samples,
            "sample_count": len(samples),
            "next_cursor": str(rows[limit - 1][0]) if len(rows) > limit else None,
        }

    def radar_timeline_samples(
        self, station_id: str, *, start_key: int, end_key: int, earliest_predecessor_key: int,
    ) -> Iterator[tuple[int, dict[str, Any]]]:
        """Stream a station's half-open UTC window and optional predecessor in one snapshot."""
        self._ensure_ready()
        conditions = "layer = 'radar' AND station_id = ? AND ts >= ? AND ts < ?"
        with closing(self._connect()) as db:
            db.execute("BEGIN")
            previous = db.execute(
                f"SELECT ts, payload FROM status_samples WHERE {conditions} ORDER BY ts DESC, id DESC LIMIT 1",
                (station_id, earliest_predecessor_key, start_key),
            ).fetchone()
            if previous is not None:
                yield previous[0], json.loads(previous[1])
            rows = db.execute(
                f"SELECT ts, payload FROM status_samples WHERE {conditions} ORDER BY ts, id",
                (station_id, start_key, end_key),
            )
            for stamp, payload in rows:
                yield stamp, json.loads(payload)


def _num_or_none(value: Any) -> float | None:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


ARCHIVE = StatusArchive()

__all__ = ["StatusArchive", "ARCHIVE", "parse_iso", "DEFAULT_RETENTION_DAYS", "DEFAULT_MAX_ROWS"]
