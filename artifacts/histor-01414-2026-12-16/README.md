# HISTOR 0.14.14 on both logs — 2026-12-16

Owner: «Да, сделай» (2026-12-16, after the backlog breakdown of 2026-12-15).

## Why

On 2026-12-15 ~18:40 UTC the remote queue showed 4,179 "overdue" rows. Broken down (read-only queries on prod):

| Group | Overdue | Note |
|---|---|---|
| schedule rows of delisted or skipped targets | 1,857 | never read by design; HISTOR's own `stats()` excludes them, an ad-hoc count did not |
| gateway.pipeworx.io | 2,001 | 1,353 over 1 h late, 149 over 3 h |
| the other two mass hosts | 41 | none over 1 h |
| every other server (~61,000) | 40 | 6 over 3 h |

gateway.pipeworx.io: 2,225 scheduled endpoints, 2,075 of them "hot" (two changes within a week → read every 30 min),
9,799 changes in 24 h (the same lists flipping). Hot pace = ~4,150 reads/h from one host; the per-host cap
(`HISTOR_CRAWL_PER_HOST=2` per batch) allowed ~700 (2,091 reads in 3 h of 30,947 total).

## Change

`HISTOR_REMOTE_HOT_HOST_MAX` (default 50, 0 = no limit): a host with more scheduled endpoints than that never gets the
faster interval, and its endpoints' changes are not counted in `record_in` (one query less per read on the storing
thread). The mass-host list is one grouped count, recounted every 10 minutes (read clock). Files: `config.py`,
`remote_schedule.py`, `__init__.py` (0.14.14). Tests: two new in `tests/test_remote_schedule.py`.

## Roll

See "Record" below; kit: `histor.sh build|switch|rollback`, `v2.sh build|switch|rollback`, `switch_when_idle.sh`.
Before the build both containers' `__init__.py`, `config.py`, `remote_schedule.py` must equal main before this change
(`live.sha`). After the switch: `scripts/ops/histor-momus/rebind.sh`.

## Record

Main 36837b39a (Gitea). Tests 2,316 passed, 9 skipped (SQLite and PostgreSQL; one earlier run had a failure in
`test_upgrade_end_to_end` caused by `uv run` rebuilding the package mid-run, it passed alone and in two clean runs).
Before the build both containers' three files equalled main (`live.sha`). The night crawl had finished at 06:25 UTC.

- log v2 `histor-log-v2:01414-20261216` = `eb3f68b8…`, health 0.14.14, checkpoint unchanged (~07:20 UTC).
- main `histor-histor:01414-20261216` = `03cbba0c…`, switched 07:24:37 UTC by `switch_when_idle.sh`, checks passed
  (head 5,071,778 → 5,071,821). MOMUS rebound to `03cbba0c` (image copied to admin-vps).
- Rollback: `./histor.sh rollback` (→ `46b56476`, 0.14.13), `./v2.sh rollback` (→ `histor-log-v2:01413-20261214`).

First effect (~07:30 UTC): 94 pipeworx endpoints read since the switch, none hot; 259 endpoints of other hosts read and
still hot (as intended). Mass hosts at the default limit of 50: 22, of which only four had hot endpoints
(gateway.pipeworx.io 1,946, pom-data-api.pomlabs.workers.dev 52, api.mcp.ai 25, www.brainiac.software 7); they go
back to the normal 6 h interval as they are read. Expected: pipeworx's demand drops from ~4,150 to ~370 reads/h within
about three hours, and its ~2,000 overdue rows with it.
