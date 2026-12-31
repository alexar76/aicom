# HISTOR 0.14.26: `/mcp-statistics` without the wait · 23 December 2026 UTC

Owner: «ускорь /mcp-statistics».

## What was slow

Measured from outside on 23 December at 20:17 UTC: 4.9 s for the page; the next three requests took 0.3–0.7 s. The page
itself is cheap. Its numbers (`Store.survey_rows` over every listed entry, then `pages.survey`) take about five seconds
on the production log and were kept for six hours in the page cache. So a reader waited:

- once every six hours;
- after every restart (seven image switches on 22 and 23 December);
- whenever the page cache passed 2,000 entries and was emptied, which crawlers of `/p/<namespace>` and the weekly
  pages cause;
- and several readers at the same moment each counted separately.

## The change

`histor/histor/kept.py`, class `Kept`: the first caller waits and concurrent callers share that one making; after that
an old value is returned at once while one background thread makes the next; a failed making keeps the old value and is
retried no sooner than a minute later. `create_app` keeps the statistics in a `Kept` outside the page cache and, in the
`prod` profile, starts the first count while the server starts. `generatedAt` still says when the numbers were counted.

Tests: `tests/test_kept.py` (five cases), `tests/test_pages.py`, and the whole suite on SQLite. The PostgreSQL half
was not run for this change: it touches no SQL.

## Rollout

Kit: `v2.sh build | switch | rollback`, on `01425-20261223` (`128b6b6b…`) with four files from main. The running
`histor/__init__.py`, `histor/app.py` and `pyproject.toml` equalled main before the change (`live.sha`).

Before the switch the container had run 0.14.25 for 7.5 hours at 1.2 GiB of 4 GiB (0.44 GiB right after its start):
the reading for the memory check that the 0.14.23 record left for 24 December. A switch restarts that clock.

| Step | UTC | Result |
|---|---|---|
| build | 23 Dec 20:41 | `histor-log-v2:01426-20261223` `47c30920…` on histor-new, kit `/root/histor-01426-kept-20261223` |
| switch | 24 Dec 06:50 | health 0.14.26, checkpoint 399,877 → 399,877, then 400,001 two minutes later |
| MOMUS | 24 Dec 06:51 | rebound from `128b6b6b…` to `47c30920…` |

The crawl had ended at 01:44 UTC. Before the switch the running files still equalled the kit's `live.sha` and main
equalled `new.sha`.

## After

- `/api/v1/mcp-statistics` says `generatedAt` 06:50:05: counted during the start, before the first reader.
- `/mcp-statistics` right after the start: 0.51 s, 0.30 s, 0.30 s (4.9 s on a cold cache the evening before).
- `/`, `/zh`, `/datasets/baseline/`, `/weekly`, `/llms.txt`: 200.
- Memory, for the check the 0.14.23 record left for 24 December: 0.14.25 held 1.2 GiB after 7.5 hours and 1.59 GiB
  after 17.7 hours (limit 4 GiB, 0.44 GiB at its start). 0.14.26 started at 0.44 GiB.

The way back is `./v2.sh rollback` in `/root/histor-01426-kept-20261223` and the same rebind.
