# HISTOR 0.14.22 on log v2: a server's record holds its whole history · 22 December 2026 UTC

Owner: «А хронологию и изменения в ответе по серверу можно склеивать на стороне HISTOR, с пометкой, из какого лога
каждая строка. Тогда клиенту не придётся ходить по второй ссылке. — делай».

## What changed (main, HISTOR 0.14.22, on top of 0.14.21)

- `GET /api/v1/servers/{id}`: after v2's own `timeline` and `changes` rows come the original log's rows, each
  carrying `log` (`histor.modelmarket.dev/log`). The caps are the same as before: 100 timeline rows and 20 changes.
  v2's own rows are byte for byte what they were, and a row without `log` is v2's, so a client that compares rows
  sees no change. `predecessor.included` is true when the rows are in. It is false when the original could not be
  read just then; the record is then served with v2's rows, as before.
- `?at=` before v2's first read: the original's timeline around that moment is included the same way, and its
  `labelsAt` fill the keys v2 has nothing for.
- Only servers named in the imported final snapshot (migration 028) are asked about. `histor.predecessor_reader` reads
  the original's record over the public address and keeps it in memory: the original is frozen. A failed read is
  retried after five minutes, with a 4 s timeout.
- The desk shows those rows in the timeline, greyed, and no longer loads them on a click.

## Rollout

| Step | UTC | Result |
|---|---|---|
| build | 04:40 | `histor-log-v2:01422-20261222` `sha256:9beacd00…` FROM 0.14.21 `01421-20261222` (`2bec6f26…`). Five files: `__init__`, `app`, `predecessor_reader`, `pyproject.toml`, `desk.js`. Running hashes checked against `live.sha` |
| switch | 04:43 | healthy, 0.14.22, checkpoint 206,308 → 206,312 (remote polling appended during the switch) |
| MOMUS | 04:47 | `rebind.sh` (`HISTOR_CONTAINER=histor-log-v2-log-1`): bound `9beacd00…`. The first try lost its ssh link to admin-vps while copying; the second, with keepalives, worked |

Rollback: `./v2.sh rollback` (back to 0.14.21).

Times corrected on 22 December at 06:20 UTC. They were first written as 05:31, 05:37 and 05:45 UTC, read from the
host clock, which is CET. The image was created at 04:40:22 UTC, the container started at 04:43:10 UTC
(`docker inspect`, first log line 04:43:30), and `/opt/histor-log-v2/.env` changed at 04:43 UTC. MOMUS's
`live-image.json` changed at 04:47 UTC. The commit message of `01d9196bf` / main `512b77179` says "Live 05:37 UTC":
that is wrong, 04:43 UTC is right.

## Checks

- Tests: 2,369 passed, 9 skipped on SQLite and PostgreSQL 18; ruff clean.
- Live, CrawlCheck `5a5b50f1ee6c3444`: `included` true; timeline: 1 v2 row and 8 of the original's, oldest
  2026-12-01; changes: 17 of the original's. Old change id 395530 resolves at `/api/v1/changes/395530`. No v2 row
  carries `log`.
- com.framekeep/public: 2 v2 rows and 3 of the original's, back to 2026-09-23.
- `?at=2026-11-15T00:00:00Z`: rows from the original, `included` true.
- Timing: first read of a server 0.7 to 0.8 s (the original's record over the public address). After that
  0.23 to 0.44 s. v2: no tracebacks. Alerter: nothing in two hours.
- Inside the v2 container, `https://histor.modelmarket.dev/log/api/v1/servers/<id>` answers 200 in about 1 s.

The original instance (`histor-histor-1` and its PostgreSQL) must keep running: the record reads it for servers whose
original rows are not yet cached.
