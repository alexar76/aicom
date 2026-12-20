# Hub 3.23.2 on the apex (2026-12-20)

Owner, 2026-12-20: «Да, поднимай». 3.23.1 is on PyPI since 2026-12-19 16:30 UTC; from 09:48 UTC today the apex ran
changed hub code under that number (Ni Biashara entry, `artifacts/nibiashara-carrier-door-2026-12-20/`). Version
3.23.2 in main d52f26381 (`__init__.py`, `pyproject.toml`, `uv.lock`'s own entry; `server.json` stays on its registry
track). Full hub suite 4,608 passed, 56 skipped.

## Before

Running image `modelmarket-hub:nb-llms-20261220`. Of 212 hub files compared with main, two differed: `__init__.py`
(the version) and `static/llms.txt`, changed in main at 19:22 by another session (fa013db88, eSIM door: "eSIM prices by
country" instead of "for 14 countries"). That finished change went into this roll (AGENTS.md rule).

## Roll

Overlay FROM the running image (`Dockerfile`, `expect.txt` checked before and after the build): those two files only.
`roll_apex.sh` right after a payout run at 18:31:07 UTC (borrower themis only; SQLite backup
`/root/hub-backups/modelmarket-hub-pre-compactsig-20261220T183107Z.db`). Image `modelmarket-hub:3.23.2-20261220` =
`sha256:f28150428fcc…`.

## After

Hub and THEMIS healthy, 0 restarts; payout runs continue. `/ai-market/v2/health` says 3.23.2. `/llms.txt` carries both
the eSIM wording and `check_carrier`; search "FMCSA carrier authority" → `nibiashara-carrier-check`.

## Not done

PyPI 3.23.2: the owner (colleague task §231). The other five hubs run 3.23.1 code (they do not show the apex-only entry).

Rollback: `bash /root/hub-3232-20261220/roll_apex.sh modelmarket-hub:nb-llms-20261220` (waits for a payout run).
