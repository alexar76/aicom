# HISTOR: the registry listing in short transactions — rollout 2026-12-03

Found on 2026-12-02 while re-checking that day's rollouts: two tracebacks in HISTOR's log at 19:20:40 and 19:22:40 UTC,
`psycopg.errors.QueryCanceled: canceling statement due to statement timeout … while updating tuple (16,3) in relation
"targets"`, for one remote target (`commit failed`, then `could not record the internal error`).

Cause: `Crawler._sync_targets` wrote the whole daily harvest in one transaction — an upsert for each of the 118,638
listed entries (130,372 rows in `targets`), the schedule rows, the delisting and the declarations. The harvest's pages
ended at 19:17:58 and the transaction was open from before 19:18:40 until after 19:22:40. The remote poll runs on its
own clock (a run every six seconds), and a reading it committed in those minutes waited for its row of `targets`
until Postgres's `statement_timeout` (2 min on this server). One reading a day was lost and the poll stood still for
about four minutes. The Postgres log (kept since 2026-11-11) has these timeouts on 2026-11-24 (2), 11-26 (2),
11-27 (4), 11-28 (8), 11-29 (3), 11-30 (2), 12-01 (2), 12-02 (2), nearly all in the hour of the harvest. Not caused by
the changes of 2026-12-02.

Change (aicom main 6ddf16feb, `histor/crawler.py`): the listing goes in batches of `SYNC_TARGETS_BATCH` = 500 rows,
each its own transaction; the delisting and the declarations follow, each in its own transaction, and still only
after the whole listing is in. A harvest that fails on the way delists nothing; the next one writes the listing again.

Tests (`tests/test_sync_targets_batches.py`): the batches are counted; a listing that fails in its third batch delists
nothing and the next one finishes it; and, on Postgres, an update of a first-batch row from another connection while
the third batch is open, with a two-second statement timeout. The old code fails all three, the last one with the
production error. Run locally on SQLite and on a throwaway Postgres 18.3: these and the neighbouring schedule and
declaration tests, 66 passed. Full suite on both databases: 2,147 passed, 9 skipped, 1 failed —
`test_upgrade_end_to_end.py::test_toolcost_client_and_histor_server_interoperate_modern_without_initialize`, a stdio
client with a deadline; it failed 2 of 4 runs with the old `crawler.py` and 2 of 4 with the new one, on a Mac with a
load average near 90.

Rollout: overlay of `crawler.py` on image 3d17c550. Tests in the new image: 74 passed, 39 skipped (the Postgres
halves). Switched 10:18:06 UTC, image 5bb6a289, tag `histor-histor:sync-targets-batches-20261203` (`switch.log`);
routes 200, the running app reports `SYNC_TARGETS_BATCH=500`, `crawler.py` in the container and in
`/opt/histor/histor` equals main (33c5be4b9c6b).

**Not yet seen working in production:** the next harvest starts about 19:15 UTC on 2026-12-03. The check is the
Postgres log for `statement timeout` and HISTOR's log for `commit failed` between 19:10 and 19:40 UTC:
`docker logs --since 2026-12-03T19:00:00Z histor-histor-postgres-1 2>&1 | grep -c "statement timeout"`.

Rollback: `/root/histor-sync-targets-batches-20261203/switch.sh rollback` on the HISTOR host (back to 3d17c550);
`crawler.py` of `/opt/histor/histor/` as it was is in `opt-prev/` there.
