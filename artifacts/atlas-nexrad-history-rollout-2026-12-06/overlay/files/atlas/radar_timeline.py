"""Summarize observed radar states without holding them across sampling gaps."""

from __future__ import annotations

import re
from datetime import datetime
from itertools import chain
from typing import Any

from .status_archive import StatusArchive, _time_key, _time_label, is_degraded


MAX_SEGMENTS = 480
MAX_BUCKETS = 240
MAX_WINDOW_US = 730 * 86_400_000_000
_STATES = ("operational", "degraded", "unknown", "gap")
_OPERATIONAL = {"operate", "operating", "operational", "up", "online", "on line", "rda online", "rda on line"}
_EXPLICIT_DEGRADED = {"off line", "rda off line", "degraded", "rda degraded", "standby", "not operational"}


def _label(value: Any) -> str | None:
    return value if isinstance(value, str) and value.strip() else None


def _sample_state(sample: dict[str, Any]) -> tuple[str, str | None, str | None]:
    status = _label(sample.get("status"))
    operability = _label(sample.get("operability"))
    if sample.get("live") is not True or sample.get("stale") or sample.get("mode") == "sim":
        return "unknown", status, operability
    labels = {re.sub(r"[\s_-]+", " ", value.casefold()).strip() for value in (status, operability) if value}
    if is_degraded(sample) or labels & _EXPLICIT_DEGRADED:
        return "degraded", status, operability
    if labels and labels <= _OPERATIONAL:
        return "operational", status, operability
    return "unknown", status, operability


def _durations_ms(durations: dict[str, int]) -> dict[str, int | float]:
    return {state: us // 1000 if us % 1000 == 0 else us / 1000 for state, us in durations.items()}


def build_timeline(
    archive: StatusArchive, station_id: str, *, start: datetime, end: datetime, gap_after_s: int = 900,
) -> dict[str, Any]:
    """Summarize a half-open interval. A predecessor can supply state, without adding to sample_count."""
    first, last = _time_key(start), _time_key(end)
    width = last - first
    if not station_id or not 0 < width <= MAX_WINDOW_US or not 0 < gap_after_s:
        raise ValueError("a station, a positive window of at most 730 days and a positive gap threshold are required")
    grace = gap_after_s * 1_000_000
    samples = archive.radar_timeline_samples(
        station_id, start_key=first, end_key=last,
        earliest_predecessor_key=max(_time_key(datetime.min), first - grace + 1),
    )

    totals = dict.fromkeys(_STATES, 0)
    bucket_count = min(MAX_BUCKETS, width)
    edges = [first + width * i // bucket_count for i in range(bucket_count + 1)]
    buckets = [dict.fromkeys(_STATES, 0) for _ in range(bucket_count)]
    bucket_index = 0
    segments: list[tuple[int, int, str, str | None, str | None]] | None = []

    def add_interval(
        lo: int, hi: int, state: str, status: str | None = None, operability: str | None = None,
    ) -> None:
        nonlocal segments, bucket_index
        if lo >= hi:
            return
        totals[state] += hi - lo
        if segments is not None:
            details = (state, status, operability)
            if segments and segments[-1][1] == lo and segments[-1][2:] == details:
                segments[-1] = (segments[-1][0], hi, *details)
            elif len(segments) < MAX_SEGMENTS:
                segments.append((lo, hi, *details))
            else:
                segments = None
        while lo < hi:
            boundary = edges[bucket_index + 1]
            stop = min(hi, boundary)
            buckets[bucket_index][state] += stop - lo
            if stop == boundary:
                bucket_index += 1
            lo = stop

    sample_count = 0
    previous_stamp = first
    previous = None
    for stamp, sample in chain(samples, ((last, None),)):
        if sample is not None and stamp >= first:
            sample_count += 1
        interval_start = max(first, previous_stamp)
        observed_until = min(stamp, previous_stamp + grace)
        if previous is not None and observed_until > interval_start:
            add_interval(interval_start, observed_until, *_sample_state(previous))
            interval_start = observed_until
        add_interval(interval_start, stamp, "gap")
        previous_stamp, previous = stamp, sample

    return {
        "station_id": station_id,
        "start": _time_label(first),
        "end": _time_label(last),
        "mode": "segments" if segments is not None else "buckets",
        "segments": [
            {"start": _time_label(lo), "end": _time_label(hi), "state": state,
             "status": status, "operability": operability}
            for lo, hi, state, status, operability in segments or []
        ],
        "buckets": [
            {"start": _time_label(edges[i]), "end": _time_label(edges[i + 1]),
             "durations_ms": _durations_ms(bucket)}
            for i, bucket in enumerate(buckets)
        ] if segments is None else [],
        "totals_ms": _durations_ms(totals),
        "sample_count": sample_count,
        "gap_after_s": gap_after_s,
    }
