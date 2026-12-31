# HISTOR 0.14.31: packages that start only with the old MCP SDK are in the baseline and in /check · 25 December 2026 UTC

Owner: «Добавляй» (to "add to HISTOR a second run of such packages with the old mcp 1.x").

## Why

KitScout's collector asked about 162 PyPI packages on 24 December; 48 were in the signed daily file. Of the other 114,
70 exit on a fresh install because they were written for `mcp` 1.x and install 2.x (56 of the 70 were looked up on PyPI:
none has an upper bound). Of the 12,815 PyPI packages log v2 had run by 25 December, 3,499 exit this way.

The second run already existed: the crawl runs such a package once more with `mcp<2` (`package_signals["legacy"]`), and
the server page shows it. The daily file left it out and `/api/v1/check` answered `not-observed`. So the crawler is
unchanged; only what readers get has changed.

## What changed

- `histor/histor/pinned_run.py` (new): the second run's tool set, where the log has no reading of its own.
- `baseline.py`: such a package has a row with `pins: ["mcp<2"]` and no `firstPinned`, `unchangedSince`, `changes`.
- `check.py`: `match` compares with it; `observed.pins` and the note say so. `lastStatus` stays `exited`.
- No label is issued and the server page, badge and counts are as before.
- The baseline page, the Python client's description, `docs/api*.md` in five languages, `CHANGELOG.md`.

## Checks

- Whole suite on SQLite and PostgreSQL 18, six parallel parts: 2,419 passed, 9 skipped, 0 failed. The first run failed on
  PostgreSQL only (a bare `%` in a LIKE); the pattern is a parameter now.
- `trial.sh`, the new image on the production database, read-only, 63 s inside 1 GiB: 73,545 rows, 9.1 MB, 1,022 of them
  with `pins`. The client served before 0.14.30, the new client and WARDEN 0.44.0's reader all read it.
- KitScout's 162: 66 in the trial file, 18 of them with `pins`. The crawl of 24 December made 1,167 second runs; about
  2,400 packages were still waiting for theirs, and these runs go before packages never read.

## Rollout

Kit on the host: `/root/histor-01431-pinned-run-20261225`, on `01430-20261225` (`f97f52ba…`). Running files equalled main.

| UTC | Step |
|---|---|
| 25 December 08:49 | image `histor-log-v2:01431-20261225` = `c437d509…` built on the host, not switched |
| 08:55 | owner: «Включай». `v2.sh switch`: healthy 0.14.31, checkpoint 468,994 kept; `page.sh apply` |
| 08:56 | `histor-baseline.service` run by hand: 73,544 rows, 1,022 with `pins`, read back by the published client |
| 09:00 | witness push: 7 lines; witness.gdbsecurity.com answered 502, as on 24 December at 09:00, so the unit reported a failure |
| 09:03 | MOMUS rebound from `f97f52ba…` to `c437d509…`, read back |
| 09:04 | from outside: file and client downloaded and verified, 66 of KitScout's 162 in it; `/check` for `pypi:3dcitydb-mcp-server` answers `no-digest`, `same` and `different` with `observed.pins` and the note; an ordinary package and a remote server answer as before; seven pages 200; the page has no sideways scroll at 375 px |

The way back: `v2.sh rollback`, `page.sh rollback`, the MOMUS rebind with `HISTOR_CONTAINER=histor-log-v2-log-1`, and
`systemctl start histor-baseline.service`.
