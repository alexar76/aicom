"""Durable remote polling, independent of package discovery and sandbox completion.

Intervals are targets, not guarantees: expose overdue work and measured gaps. Polling still
cannot recover states that appear and disappear between observations.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta
from typing import Any
from urllib.parse import urlsplit

from histor.config import Settings
from histor.db import Tx
from histor.registry import Target
from histor.store import Store


def spread(delay: int, pct: int, target_id: str, now: str) -> int:
    """*delay* moved by up to ±*pct* percent, by a hash of the target and the read time: the same read always gets
    the same next time (reproducible, testable), consecutive reads of one server and neighbouring servers do not."""
    if pct <= 0:
        return delay
    unit = int.from_bytes(hashlib.sha256(f"{target_id}|{now}".encode()).digest()[:8], "big") / 2**64
    return max(60, round(delay * (1 + pct / 100 * (2 * unit - 1))))


def after(ts: str, seconds: int) -> str:
    return (datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ") + timedelta(seconds=seconds)).strftime("%Y-%m-%dT%H:%M:%SZ")


class RemoteSchedule:
    # Answers that will not change on their own: the endpoint wants a login, or its robots.txt keeps HISTOR out.
    REFUSED = frozenset({"http-401", "robots-disallowed"})

    # How often the list of mass hosts (more endpoints than remote_hot_host_max) is recounted, in read-clock seconds.
    MASS_HOSTS_EVERY_S = 600

    def __init__(self, store: Store, settings: Settings) -> None:
        self.store = store
        self.settings = settings
        self._mass_hosts: frozenset[str] = frozenset()
        self._mass_hosts_at: str | None = None

    def mass_hosts(self, tx: Any, now: str) -> frozenset[str]:
        """Hosts with more scheduled endpoints than remote_hot_host_max, recounted at most every
        MASS_HOSTS_EVERY_S. One grouped count per ten minutes instead of a count per read: the storing thread that
        runs record_in is HISTOR's busiest (2026-12-14: 92 %)."""
        limit = self.settings.remote_hot_host_max
        if limit <= 0:
            return frozenset()
        if self._mass_hosts_at is None or now < self._mass_hosts_at or now >= after(self._mass_hosts_at,
                                                                                  self.MASS_HOSTS_EVERY_S):
            rows = tx.execute("SELECT host FROM remote_schedule GROUP BY host HAVING COUNT(*)>?", (limit,))
            self._mass_hosts = frozenset(row["host"] for row in rows)
            self._mass_hosts_at = now
        return self._mass_hosts

    def add(self, tx: Tx, target: Target, now: str) -> None:
        if target.skip_reason or target.transport != "streamable-http":
            return
        host = urlsplit(target.endpoint).hostname or ""
        tx.execute("INSERT INTO remote_schedule(target_id, host, next_due) VALUES(?, ?, ?) "
                   "ON CONFLICT(target_id) DO NOTHING", (target.id, host, now))

    # Due work is chosen from a prefix of the schedule in due order, widened until the batch is full or the prefix
    # holds every due row. Ranking all due rows with their full target rows read 27k pages and sorted 30 MB on disk
    # for every batch of 48 (0.7 s, Postgres at 150 % CPU, 2026-12-13); the result is the same, row for row.
    FIRST_PREFIX = 512
    PREFIX_PER_ROW = 16

    def due(self, now: str, limit: int) -> list[Target]:
        prefix = max(self.FIRST_PREFIX, limit * self.PREFIX_PER_ROW)
        while True:
            rows, scanned = self._due_from_prefix(now, limit, prefix)
            if len(rows) >= limit or scanned < prefix:
                break
            prefix *= 8
        return [Target(**{k: row.get(k) for k in (
            "id", "name", "endpoint", "transport", "registry", "title", "description", "version",
            "repository", "website", "skip_reason")}) for row in rows]

    def _due_from_prefix(self, now: str, limit: int, prefix: int) -> tuple[list[dict], int]:
        """The batch among the first ``prefix`` due schedule rows, and how many due rows that prefix held. Within a
        prefix of the global order (hot first, then due time, then id) each host's first rows are its first rows
        overall, so a full batch drawn from it is the batch the whole queue would give."""
        with self.store.db.read() as tx:
            scanned = tx.one(
                "SELECT COUNT(*) AS n FROM (SELECT 1 FROM remote_schedule WHERE next_due<=? LIMIT ?) AS p",
                (now, prefix))["n"]
            rows = tx.execute(
                "WITH cand AS (SELECT s.target_id, s.host, s.next_due, s.hot_until, "
                "CASE WHEN s.hot_until>? THEN 0 ELSE 1 END AS cold FROM remote_schedule s WHERE s.next_due<=? "
                "ORDER BY CASE WHEN s.hot_until>? THEN 0 ELSE 1 END, s.next_due, s.target_id LIMIT ?), "
                "ranked AS (SELECT c.target_id, c.next_due, c.hot_until, c.cold, "
                "ROW_NUMBER() OVER (PARTITION BY c.host ORDER BY c.cold, c.next_due, c.target_id) AS host_rank "
                "FROM cand c JOIN targets t ON t.id=c.target_id "
                "LEFT JOIN remote_host_backoff h ON h.host=c.host "
                "WHERE t.delisted=0 AND t.skip_reason IS NULL AND t.transport='streamable-http' "
                "AND (h.until_at IS NULL OR h.until_at<=?) "
                "AND (?=0 OR t.id IN (SELECT id FROM targets WHERE delisted=0 AND skip_reason IS NULL "
                "ORDER BY id LIMIT ?))) "
                "SELECT t.*, r.next_due, r.hot_until FROM ranked r JOIN targets t ON t.id=r.target_id "
                "WHERE r.host_rank<=? ORDER BY r.cold, r.next_due, r.target_id LIMIT ?",
                (now, now, now, prefix, now, self.settings.crawl_limit, self.settings.crawl_limit,
                 self.settings.crawl_per_host, limit),
            )
            return [dict(r) for r in rows], int(scanned)

    def _due_reference(self, now: str, limit: int) -> list[str]:
        """The former whole-queue query, kept for the tests that prove the prefix gives the same batch."""
        with self.store.db.read() as tx:
            rows = tx.execute(
                "WITH ready AS (SELECT t.id, s.next_due, s.hot_until, "
                "ROW_NUMBER() OVER (PARTITION BY s.host ORDER BY "
                "CASE WHEN s.hot_until>? THEN 0 ELSE 1 END, s.next_due, t.id) AS host_rank "
                "FROM remote_schedule s JOIN targets t ON t.id=s.target_id "
                "LEFT JOIN remote_host_backoff h ON h.host=s.host "
                "WHERE t.delisted=0 AND t.skip_reason IS NULL AND t.transport='streamable-http' "
                "AND s.next_due<=? AND (h.until_at IS NULL OR h.until_at<=?) "
                "AND (?=0 OR t.id IN (SELECT id FROM targets WHERE delisted=0 AND skip_reason IS NULL "
                "ORDER BY id LIMIT ?))) "
                "SELECT id FROM ready WHERE host_rank<=? "
                "ORDER BY CASE WHEN hot_until>? THEN 0 ELSE 1 END, next_due, id LIMIT ?",
                (now, now, now, self.settings.crawl_limit, self.settings.crawl_limit,
                 self.settings.crawl_per_host, now, limit),
            )
            return [r["id"] for r in rows]

    def record(self, target_id: str, now: str, status: str) -> None:
        with self.store.db.transaction() as tx:
            self.record_in(tx, target_id, now, status)

    def record_in(self, tx: Any, target_id: str, now: str, status: str) -> None:
        """``record`` inside a transaction the caller holds (the observation's own, Crawler._commit)."""
        cfg = self.settings
        row = tx.one("SELECT * FROM remote_schedule WHERE target_id=?", (target_id,))
        if not row:
            return
        # An endpoint that changed twice within the window is read every remote_changed_interval_s, unless its host is
        # a mass host: there the per-host cap could never keep that pace, and the endpoints are not counted at all.
        hot_until = None
        if row["host"] not in self.mass_hosts(tx, now):
            changes = tx.one("SELECT COUNT(*) AS n, MAX(observed_at) AS latest FROM changes "
                             "WHERE target_id=? AND observed_at>=?",
                             (target_id, after(now, -cfg.remote_change_window_s)))
            hot_until = after(changes["latest"], cfg.remote_change_window_s) if changes["n"] >= 2 else None
        interval = min(cfg.remote_interval_s, cfg.remote_changed_interval_s) if hot_until else cfg.remote_interval_s
        failures = 0 if status == "ok" else int(row["failures"]) + 1
        # A failing endpoint backs off to at most a day. A 429 also pauses its whole host.
        delay = max(60, interval)
        if failures:
            # A rate limit must never make us retry sooner than the normal cadence,
            # including endpoints that qualified for the faster change-watching interval.
            base = max(3600, cfg.remote_interval_s, delay) if status == "http-429" else delay
            delay = min(max(86400, base), base * 2 ** min(failures - 1, 8))
        # Behind a login, or asking to be paid for each read (histor.mcpclient): ask again a day later at most.
        if status in {"http-401", "http-403", "pay-per-crawl", "payment-required"}:
            delay = max(delay, 86400)
        # Still behind a login, or still closed by robots.txt, after three reads in a row: nothing changes until the
        # owner changes it, so ask once a week (remote_refused_interval_s) rather than every day.
        if status in self.REFUSED and failures >= 3 and cfg.remote_refused_interval_s > 0:
            delay = max(delay, cfg.remote_refused_interval_s)
        gap = None
        if row["last_checked"]:
            gap = max(0, int((datetime.strptime(now, "%Y-%m-%dT%H:%M:%SZ") -
                              datetime.strptime(row["last_checked"], "%Y-%m-%dT%H:%M:%SZ")).total_seconds()))
        if not failures:
            # Backoffs keep their floors (a 429 never comes back sooner than the cadence); good reads spread.
            delay = spread(delay, cfg.remote_spread_pct, target_id, now)
        next_due = after(now, delay)
        tx.execute("UPDATE remote_schedule SET next_due=?, hot_until=?, failures=?, last_checked=?, last_gap_s=? "
                   "WHERE target_id=?", (next_due, hot_until, failures, now, gap, target_id))
        if status == "http-429":
            tx.execute("INSERT INTO remote_host_backoff(host, until_at) VALUES(?, ?) "
                       "ON CONFLICT(host) DO UPDATE SET until_at=CASE WHEN excluded.until_at>remote_host_backoff.until_at "
                       "THEN excluded.until_at ELSE remote_host_backoff.until_at END", (row["host"], next_due))

    def stats(self, now: str) -> dict:
        """Counts for /api/v1/stats. The gap figures cover only endpoints whose last read succeeded: an endpoint that
        wants a login or is closed by robots.txt is asked once a day or once a week on purpose, and averaging those in
        turned a cadence of 6.0 hours into "15 hours" (2026-12-19). Endpoints that failed are counted by the status
        of their last read instead (``failing``)."""
        with self.store.db.read() as tx:
            row = tx.one(
                "SELECT COUNT(*) AS scheduled, SUM(CASE WHEN s.next_due<=? THEN 1 ELSE 0 END) AS overdue, "
                "SUM(CASE WHEN s.hot_until>? THEN 1 ELSE 0 END) AS frequent, "
                "SUM(CASE WHEN s.failures=0 THEN 1 ELSE 0 END) AS readable, "
                "MAX(CASE WHEN s.failures=0 THEN s.last_gap_s END) AS max_gap, "
                "AVG(CASE WHEN s.failures=0 THEN s.last_gap_s END) AS mean_gap "
                "FROM remote_schedule s JOIN targets t ON t.id=s.target_id WHERE t.delisted=0 AND t.skip_reason IS NULL",
                (now, now),
            )
            failing = tx.execute(
                "SELECT COALESCE(t.last_status, 'unknown') AS status, COUNT(*) AS n "
                "FROM remote_schedule s JOIN targets t ON t.id=s.target_id "
                "WHERE t.delisted=0 AND t.skip_reason IS NULL AND s.failures>0 "
                "GROUP BY COALESCE(t.last_status, 'unknown')")
            by_status = {r["status"]: int(r["n"]) for r in failing}
        mean = row["mean_gap"]
        return {"scheduled": int(row["scheduled"]), "overdue": int(row["overdue"] or 0),
                "frequent": int(row["frequent"] or 0), "readable": int(row["readable"] or 0),
                "lastGapMaxSeconds": row["max_gap"],
                "lastGapMeanSeconds": None if mean is None else round(float(mean), 1),
                "failing": {"total": sum(by_status.values()),
                            "byStatus": dict(sorted(by_status.items(), key=lambda kv: (-kv[1], kv[0])))}}
