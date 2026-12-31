"""Read the predecessor log's record of a server, for a successor that serves the whole history (histor-tlog/2 §3.4).

Log v2 took over histor.modelmarket.dev on 2026-12-20; the original log is frozen and stays readable under ``/log/``.
A server's record on v2 (``GET /api/v1/servers/{id}``) includes the original's timeline and changes, each row marked
with the log it comes from, so a client needs no second request (owner, 2026-12-22). The original appends nothing
more, so an answer is kept for as long as the process runs; a failed read is retried after a few minutes, and the
record is then served with this log's rows only and says so.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any
from urllib.parse import quote

FAILED_RETRY_S = 300.0
KEEP = 4096
TIMEOUT_S = 4.0

_MISSING = object()


class PredecessorReader:
    def __init__(self, base: str, fetch: Callable[[str], Any] | None = None, *, keep: int = KEEP,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.base = base.rstrip("/")
        self._fetch = fetch or _http_fetch
        self._keep = keep
        self._clock = clock
        self._cache: OrderedDict[tuple[str, str], Any] = OrderedDict()
        self._failed: dict[tuple[str, str], float] = {}
        self._lock = threading.Lock()

    def record(self, target_id: str, at: str | None = None) -> dict[str, Any] | None:
        """The predecessor's record (``at``: its timeline around that moment), or None when it has none or the read
        failed. Raises nothing."""
        if not self.base:
            return None
        key = (target_id, at or "")
        with self._lock:
            hit = self._cache.get(key, _MISSING)
            if hit is not _MISSING:
                self._cache.move_to_end(key)
                return hit
            if self._failed.get(key, 0.0) > self._clock():
                return None
        url = f"{self.base}/api/v1/servers/{quote(target_id, safe='')}" + (f"?at={quote(at, safe='')}" if at else "")
        try:
            body = self._fetch(url)
        except Exception:  # noqa: BLE001 - any failure means "serve without it", never an error page
            with self._lock:
                self._failed[key] = self._clock() + FAILED_RETRY_S
            return None
        value = body if isinstance(body, dict) else None
        with self._lock:
            self._cache[key] = value
            self._cache.move_to_end(key)
            while len(self._cache) > self._keep:
                self._cache.popitem(last=False)
            self._failed.pop(key, None)
        return value


def _http_fetch(url: str) -> Any:
    import httpx

    from histor.mcpclient import USER_AGENT

    r = httpx.get(url, timeout=TIMEOUT_S, headers={"accept": "application/json", "user-agent": USER_AGENT},
                  follow_redirects=False)
    if r.status_code == 404:
        return None  # the predecessor never listed this server: a final answer, kept like any other
    r.raise_for_status()
    return r.json()


def marked(rows: list[Any], log: str | None) -> list[dict[str, Any]]:
    """Rows as dicts with the log they come from (``log``: the log's origin)."""
    return [{**r, "log": log} for r in rows if isinstance(r, dict)]
