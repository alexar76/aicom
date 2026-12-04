"""Answers already fetched, kept for a stated time and no longer.

A register's record of a company changes rarely, and one counterparty card asks several
sources at once, so an answer is kept and given again while it is young: an LEI record and
a company-register record for 24 hours, a VIES validity answer for one hour, "not found"
for one hour. An entry older than its time is dropped when it is next asked for and the
source is asked again; a source that does not answer then is an error, never the old copy.

A cached answer says so: ``cached: true`` and ``cache_age_s``, and its evidence keeps the
time of the fetch it came from. Nothing is written to disk; a restart empties every cache.
"""

from __future__ import annotations

import copy
import threading
import time
from collections import OrderedDict
from collections.abc import Hashable
from typing import Any

_ALL: list["TtlCache"] = []


class TtlCache:
    def __init__(self, max_entries: int = 2000):
        self.max_entries = max_entries
        self.lock = threading.Lock()
        self.entries: OrderedDict[Hashable, tuple[float, float, Any]] = OrderedDict()
        _ALL.append(self)

    def get(self, key: Hashable) -> tuple[int, Any] | None:
        """(age in seconds, a copy of the answer), or None when absent or past its time."""
        with self.lock:
            hit = self.entries.get(key)
            if hit is None:
                return None
            stored_at, ttl, value = hit
            age = time.time() - stored_at
            if age > ttl or age < 0:      # past its time, or the clock went back: ask again
                del self.entries[key]
                return None
            self.entries.move_to_end(key)
            return int(age), copy.deepcopy(value)

    def put(self, key: Hashable, value: Any, ttl_s: float) -> None:
        with self.lock:
            self.entries[key] = (time.time(), float(ttl_s), copy.deepcopy(value))
            self.entries.move_to_end(key)
            while len(self.entries) > self.max_entries:
                self.entries.popitem(last=False)

    def clear(self) -> None:
        with self.lock:
            self.entries.clear()


def answered(cache: TtlCache, key: Hashable, live, ttl_for) -> dict[str, Any]:
    """The cached answer for `key` marked as such, or `live()` stored for `ttl_for(answer)` seconds.

    `live` raising leaves the cache as it was: an error is never an answer to keep.
    """
    hit = cache.get(key)
    if hit is not None:
        age, out = hit
        out["cached"] = True
        out["cache_age_s"] = age
        return out
    out = live()
    cache.put(key, out, ttl_for(out))
    out["cached"] = False
    return out


def clear_all() -> None:
    for cache in _ALL:
        cache.clear()


__all__ = ["TtlCache", "answered", "clear_all"]
