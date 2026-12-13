# HISTOR 0.14.6, 2026-12-13

Owner: «ускоряй запрос, сокращаем отставание».

`RemoteSchedule.due` picked each batch of 48 by ranking every due server by host with its full `targets` row. On
production (44,673 overdue) `EXPLAIN ANALYZE`: 688 ms, 26,807 pages read from disk, 30 MB external merge sort in three
parallel processes — Postgres sat at 150 % CPU. The batch is now drawn from a prefix of `remote_schedule` in the same
order (hot first, due time, id), widened ×8 until the batch is full or the prefix holds every due row, and only the
chosen rows are joined to `targets`: 77 ms with a cold cache, 950 pages, no disk sort. Within a prefix of the global
order each host's first rows are its first rows overall, so the choice is identical; tests compare it with the former
query (kept as `_due_reference`) on six random queues × five batch sizes, with a host owning the front of the queue,
host back-offs, delisted/skipped/non-HTTP targets and hot rows, plus forced widening. Full suite 2,279 passed on SQLite
and PostgreSQL 16.

Kit: `histor.sh` (build FROM the running `c550cb24`, overlay `__init__.py` + `remote_schedule.py`, live hashes in
`live.sha`), `switch_when_idle.sh`, rollback `./histor.sh rollback`. After the switch: `scripts/ops/histor-momus/rebind.sh`.

## Live

- 08:14:12 UTC switched (`408145e7`, health 0.14.6, head 4,845,575 → 4,845,586); MOMUS rebound to `408145e7`
  (tagged `histor-histor:0146-20261213` on the MOMUS host). `HISTOR_CRAWL_WORKERS=24` carried over.
- 08:18–08:28 UTC: overdue 40,656 → 38,737, net −11,500 an hour (−3,300 at 12 workers on 0.14.5, roughly flat before
  it); 86 remote runs, 18,200 servers an hour, 0.47 s between runs. Postgres CPU 150 % → 8 %. HISTOR itself now at
  ~100 % of one core: the Python process is the next limit. Two `WalDurabilityError` at 08:20 (receiver a few seconds
  late), each retried after 2 s; WAL standby lag 0 bytes.
