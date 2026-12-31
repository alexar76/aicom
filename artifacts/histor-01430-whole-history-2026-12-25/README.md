# HISTOR 0.14.30: a server's page tells its whole history; tool lists are not cut by page count · 25 December 2026 UTC

Owner: «HISTOR 0.14.30 — выкачу на histor-new днём и проверю страницу сервера; хаб и nginx не трогаю» (the offered
step, chosen by him). The change itself: `artifacts/growth-points-2026-12-25/README.md`, sections 1 and 2.

## What went out

- `histor/app.py`, `histor/server_page_text.py`: `/s/<id>` and its description read both logs and link the earlier
  log's record.
- `histor/mcpclient.py`, `histor/toolcost_cli.py`: pages of a tool list are bounded by what they carry; 20 pages
  without a tool stop the read.
- `histor/__init__.py`, `pyproject.toml`: 0.14.30.
- The baseline client served beside the daily file (`/datasets/baseline/histor_baseline.py`): the copy of
  `clients/python/histor_baseline.py` of this version.

The original instance (`histor-histor-1`), nginx, the hub and the sandbox hosts are not touched.

## Before the switch

- Alerter: open alerts are three disks filling (pingblip, competing-lab, attested); none about HISTOR.
- Production ran 0.14.29 on `histor-log-v2:01429-20261224` (`sha256:c32fc0cc…`), healthy; the daily crawl had ended at
  01:54; only the polling of remote servers was running.
- All 94 files of the running package compared with `main`: six differ, the six above (`live.sha` → `new.sha`), and
  each live one equals `main` before this change. Three macOS metadata files (`._app.py`, `._config.py`,
  `.___init__.py`) sit in the image since the 0.14.29 payload; they are not modules and stay (a non-root build step
  cannot delete them).
- Whole suite on SQLite and PostgreSQL 18 (a throwaway local container): 2,411 passed, 27 skipped, 0 failed.

## Rollout

| UTC | Step |
|---|---|
| 08:39 | kit copied to the host; the first `v2.sh build` stopped at a cleanup step of mine (see above), removed |
| 08:40 | image `histor-log-v2:01430-20261225` = `sha256:f97f52ba…` built on the host; live files equalled `live.sha`, the image's equal `new.sha` |
| 08:40 | `v2.sh switch`: healthy 0.14.30 in about ten seconds, checkpoint 468,833 kept |
| 08:41 | from outside, three server pages against their copies of 08:40 and against the API (table below); the note in five languages; the link to the earlier record answers 200 |
| 08:41 | polling of remote servers goes on (7 runs in that minute, 3 to 19 a minute before); tree size 468,856; the service log has no traceback and no 5xx |
| 08:43 | a server new to this log, a package with history in both logs and a server only the earlier log has read: pages as expected; eleven public addresses 200 |
| 08:45 | MOMUS rebound from `c32fc0cc…` to `f97f52ba…`, read back |
| 08:47 | `client.sh apply`: the served client `ab67a678…` → `fa491204…`; downloaded from outside, it equals `main`, verifies the daily file (72,530 rows, signature good) and answers `same` for `https://modelmarket.dev/mcp` |
| 08:55 | another session switched production to 0.14.31 (`histor-log-v2:01431-20261225`, built on this image; record `artifacts/histor-01431-pinned-run-2026-12-25`), rebound MOMUS to it and replaced the served client with its own, which carries this one's changes. Checked at 09:05: the four files of this change in the running container equal `main`, the page still reads 37 changes since 2026-12-05, MOMUS is bound to the running image |
| 09:00 | the scheduled witness push, the first after both switches: 7 cosignature lines stored at size 469,017, six witnesses (times 09:00:05 to 09:00:08). The seventh, `witness.gdbsecurity.com`, answered 502 that minute, so the unit ended with exit code 1; its page answered 200 from outside a minute later. At 08:30, before the switch, the same witness was left out for our own 24-hour request budget, which is kept in a file on the host and was not reset by the switch. `cosign_cli.py` is not part of this change |

| Server | Before | After | API |
|---|---|---|---|
| `d841733cf3760f78` (Synmerco) | 8 changes on record since 2026-12-20 | 37 since 2026-12-05 | 37; 29 in the earlier log |
| `51f5932cec88827d` (Sigmora) | 14 since 2026-12-20 | 44 since 2026-12-06 | 44; 30 in the earlier log |
| `53c705751f064fce` (pipeworx ai-feeds) | 12 since 2026-12-20 | 167 since 2026-09-23 | 167; 155 in the earlier log |

Rebind command: `HISTOR_CONTAINER=histor-log-v2-log-1 HISTOR_SSH=histor-new MOMUS_SSH=admin-vps scripts/ops/histor-momus/rebind.sh`.

The way back while 0.14.30 was the running version: `./v2.sh rollback` and the rebind, `./client.sh rollback` for the client. Since 08:55 the way back is the 0.14.31 kit's, which returns to this image. Kit on the host:
`/root/histor-01430-whole-history-20261225`.

## Found while checking, not rolled

On the same pages a number that is 0 shows as an empty cell ("Changes on record" of a server that never changed).
It was so before this version. Fixed in `main` as 0.14.32 (unreleased) with a test; it goes out with the next roll. (0.14.31 is the other session's version, live since 08:55.)

## Left out, and why

- `histor/sandbox/histor_observe.py` (the same paging rule for packages): it lives in the sandbox images on other
  hosts, a roll of its own.
- PyPI and the GitHub mirror: the colleague publishes (PyPI holds 0.14.19).
