"""The registry listing is written in short transactions (Crawler._sync_targets).

One transaction for the whole harvest kept every row of ``targets`` locked for about four minutes on the
production database (118,000 entries, 2026-12-02), and a reading committed meanwhile waited for its row until
the statement timeout and was lost: two such errors a day in the server log from 2026-11-26.
"""

from __future__ import annotations

from contextlib import contextmanager

import pytest

from histor import crawler as crawler_mod

from .conftest import make_target


class _Counting:
    """A transaction that counts the listing rows written through it."""

    def __init__(self, tx, tally: list[int]) -> None:
        self._tx, self._tally = tx, tally

    def execute(self, sql, params=()):
        if sql.startswith("INSERT INTO targets("):
            self._tally[-1] += 1
        return self._tx.execute(sql, params)

    def __getattr__(self, name):
        return getattr(self._tx, name)


def _count_transactions(store, monkeypatch) -> list[int]:
    tally: list[int] = []
    real = store.db.transaction

    @contextmanager
    def counting():
        with real() as tx:
            tally.append(0)
            yield _Counting(tx, tally)

    monkeypatch.setattr(store.db, "transaction", counting)
    return tally


def test_the_listing_is_written_in_batches_not_in_one_transaction(world, monkeypatch):
    s, clock = world["services"], world["clock"]
    monkeypatch.setattr(crawler_mod, "SYNC_TARGETS_BATCH", 2)
    targets = [make_target(f"io.example/t{i}", f"/t{i}") for i in range(5)]
    tally = _count_transactions(s.store, monkeypatch)

    s.crawler._sync_targets(targets, clock())

    # Five rows in batches of two; the delisting and the declarations come after, each in its own transaction.
    assert [n for n in tally if n] == [2, 2, 1]
    assert tally[-2:] == [0, 0]
    assert all(s.store.target(t.id)["delisted"] == 0 for t in targets)
    with s.store.db.read() as tx:
        assert int(tx.one("SELECT count(*) AS n FROM remote_schedule")["n"]) == 5


def test_a_listing_that_fails_on_the_way_delists_nothing_and_the_next_one_finishes_it(world, monkeypatch):
    s, clock = world["services"], world["clock"]
    old = make_target("io.example/old", "/old")
    s.crawler._sync_targets([old], clock())
    clock.advance(hours=24)

    monkeypatch.setattr(crawler_mod, "SYNC_TARGETS_BATCH", 2)
    new = [make_target(f"io.example/n{i}", f"/n{i}") for i in range(5)]
    add = s.crawler.remote_schedule.add

    def fails_on_the_last(tx, target, now):
        if target.id == new[4].id:
            raise RuntimeError("the database went away")
        return add(tx, target, now)

    monkeypatch.setattr(s.crawler.remote_schedule, "add", fails_on_the_last)
    with pytest.raises(RuntimeError):
        s.crawler._sync_targets(new, clock())
    # The batches that were committed stay; the failed one left nothing; nothing was delisted.
    assert [s.store.target(t.id) is not None for t in new] == [True, True, True, True, False]
    assert s.store.target(old.id)["delisted"] == 0

    monkeypatch.setattr(s.crawler.remote_schedule, "add", add)
    s.crawler._sync_targets(new, clock())
    assert all(s.store.target(t.id)["delisted"] == 0 for t in new)
    assert s.store.target(old.id)["delisted"] == 1


def test_a_reading_is_committed_while_the_listing_is_still_being_written(world, monkeypatch, backend_kind):
    """The failure itself, on Postgres: while the listing is on its third batch, another connection updates a
    row of the first one. With one transaction for the whole listing that update waited for the row lock until
    the statement timeout (two minutes in production, two seconds here)."""
    if backend_kind != "postgresql":
        pytest.skip("row locks held across a transaction: Postgres only (SQLite has one writer at a time)")
    s, clock = world["services"], world["clock"]
    targets = [make_target(f"io.example/t{i}", f"/t{i}") for i in range(5)]
    s.crawler._sync_targets(targets, clock())
    clock.advance(hours=24)

    monkeypatch.setattr(crawler_mod, "SYNC_TARGETS_BATCH", 2)
    add = s.crawler.remote_schedule.add
    done: list[str] = []

    def a_reading_arrives(tx, target, now):
        if target.id == targets[4].id:
            with s.store.db.transaction() as other:
                other.execute("SET LOCAL statement_timeout = '2s'")
                other.execute("UPDATE targets SET last_attempt=? WHERE id=?", (now, targets[0].id))
            done.append(target.id)
        return add(tx, target, now)

    monkeypatch.setattr(s.crawler.remote_schedule, "add", a_reading_arrives)
    s.crawler._sync_targets(targets, clock())
    assert done == [targets[4].id]
    assert s.store.target(targets[0].id)["last_attempt"] == clock()
