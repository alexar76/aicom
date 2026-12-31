# HISTOR 0.14.23 on log v2: weekly numbers across the log switch, MCP server statistics · 23 December 2026 UTC

Owner: «Исправляй», «Страница «Статистика MCP». — да», «Стоит переписать заголовок и начало страницы под этот вопрос. — да».

## The fault

Log v2 took over on 20 December and starts its own history. `/weekly/{week}`, its JSON and the feed counted v2's rows
only: 0 changes for every week up to 2026-W50, 503 servers for W51, and every server "read for the first time" after
the switch. `/api/v1/stats` counted 7 and 30 days the same way. KERYX posted "week 2026-W51: 503 servers changed" to
Bluesky on 21 December at 00:11 UTC. Found on 23 December, by reading our own page while looking for outside mentions.

## The fix

`histor lineage import-predecessor-weeks` keeps, once, what the original log recorded week by week. The document is made
by `histor/deploy/predecessor_weeks.py` from the original's API and database (read only), 13 weeks, 436,980 changes: the
original's exact total. For W51 it carries counts per server, so a server that changed in both logs counts once.

| Week | Site before | Now |
|---|---:|---:|
| W48 | 0 | 48,743 changes, 7,486 servers |
| W49 | 0 | 62,723 changes, 8,122 servers |
| W50 | 0 | 79,249 changes, 9,826 servers |
| W51 | 503 | 67,313 changes, 11,757 servers |

Not counted, and said on the page: sets that moved between the original's last reading and v2's first (564 servers) are
a change in neither log. The original's part of the 24-hour, 7- and 30-day counts is to the hour.

## Memory

v2 stood at 2.88 of 3 GiB (anonymous memory, not cache) 27 hours after its start. The likely cause is 0.14.22's
in-memory copy of the original's records, up to 4,096 of them as objects, a record being up to 1.2 MB of JSON. They are
now kept compressed, 64 MiB at most. After the restart: 0.44 GiB. Whether it stays low shows only after a day.

Limit raised from 3 to 4 GiB the same day at the owner's word («Поднимай»): `docker update` on the running container, no restart, and `mem_limit`
in `/opt/histor-log-v2/compose.yml` (before: `/root/compose-log-v2.before-mem-20261223`). At 11:19 UTC: 0.44 GiB, 16 minutes after the start.

## New page

`/mcp-statistics` and `/api/v1/mcp-statistics`: registry size, how remote endpoints answer, the share that changed in 30
days, the last eight weeks, median tools. Counted every six hours. Linked from State of MCP, the footer (five languages),
the weekly pages, the sitemap and llms.txt.

## Rollout

| Step | UTC | Result |
|---|---|---|
| build, import, switch | 10:55–10:56 | `01423-20261223` `37ba9ed0…`, checkpoint 312,420 → 312,454 |
| second build | 11:03 | `01423b-20261223` `c726750a…`: the page's description said "of servers" for "of remote servers"; week names no longer wrap. 312,813 → 312,829 |
| MOMUS | ~11:08 | rebound to `c726750a…` |
| Bluesky | 11:05 | a correction under the post, `3n5bweekcorr2` (`bluesky_correction.mjs`); the first post stays |

The running files were compared with main first: only `peers.py` differed (its 64 MB limit waited for this release) and is in.
Tests: the whole suite on SQLite and PostgreSQL 18; one failure, a `%` in a new test's own SQL, fixed, and the files
touched since run again. Rollback: `HISTOR_IMAGE=histor-log-v2:01422-20261222` in `/opt/histor-log-v2/.env`; the
imported meta row is ignored there.

## Podcast calculator

`services/podcast-catalogue/index.html`: title, description, heading and first paragraph now ask and answer "how much does
it cost to transcribe a podcast's back catalogue", and one question about total hours was added. Live on factory-vps;
the previous file is in `/root/podcast-title-20261223`. 17 unit tests and the browser test pass.
