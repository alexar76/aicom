# HISTOR 0.14.5, 2026-12-13

Owner: «пока не залистили новый лог надо стабилизировать работу хистора по новой схеме», «исправляй тестируй проверяй»,
«все исправляем, проверяем, выкатываем на прод так чтобы ничего не испортить, тестим», «и сокращаем отставание!».

## Why

The alerter reported MCP doors (symmartys, mcp-security, domains, coding-agents) as not matching their signed
statements. The doors matched: HISTOR compared the statements with old reads, because its remote lane was far behind.

- `/api/v1/stats` at 07:22 UTC: 63,787 remote servers scheduled, 46,642 overdue; real gap between reads 30 h on
  average (109,812 s), 65 h at most, against a 6 h target.
- Remote runs over 30 h: 4–8.6 thousand servers an hour; keeping pace needs about 10.6 thousand.
- In three hours, 89 of 671 gaps between runs were ~60 s: `remote_worker`'s failure pause. All 90 failures in the
  log were `WalDurabilityError` (the off-host WAL receiver had not flushed within the 3 s publication wait). The
  batch's observations were committed and the head staged; only the pause was lost — half of every hour.
- The HISTOR container ran at its memory limit (anon 1.55 GB of 1.5 GiB; `memory.events max` 14,759, no OOM kill).

## Change

- `service.remote_worker`: a `WalDurabilityError` retries after 2 s (`WAL_RETRY_WAIT_S`) instead of 60 s.
- `crawler.poll_remote`: the remote lane signs a head at most every `HISTOR_REMOTE_PUBLISH_EVERY_S` (30 s) and when
  its queue runs dry (`flush_remote_head`), instead of after every 24-server batch.
- `/opt/histor/.env`: `HISTOR_MEM_LIMIT` 1536m → 3072m (host: 12 GB, 9 GB available). Copy of the old file:
  `/root/histor-0145-20261213/env.before`.
- Version 0.14.5 (`pyproject.toml`, `server.json`, `histor/__init__.py`, CHANGELOG).
- `logbook.py` of main (c539e252a, the Multika session): the WAL gate waits for `pg_current_wal_flush_lsn()` instead
  of the insert position, which counts WAL of open transactions and so could not be reached within 3 s — the cause
  of the timeouts. The first candidate (51cce94e) lacked it; the session flagged it and the image was rebuilt
  (c550cb24) with the line checked inside the image.
- `cosign_cli.py` of main (529254141) rides along: its request budget only acts with `--budget-db/--max-qpd`, which
  the live log's push does not pass.

## Rollout

`histor.sh build` checks that the six production files hash as `live.sha`, builds FROM the running image
(`e4d7fb83`, rollback tag `histor-histor:pre-0145-20261213`). `switch_when_idle.sh` runs `histor.sh switch` at the
first moment no run is unfinished and no backup/peers/witness push runs; `switch` checks health 0.14.5 on
PostgreSQL, a consistency proof from the witnessed checkpoint of 12-08, the remote lane enabled and a newer signed
head within three minutes, and restores the old image otherwise. Then `scripts/ops/histor-momus/rebind.sh`.

Rollback: `./histor.sh rollback` in `/root/histor-0145-20261213`, and `cp env.before /opt/histor/.env` for the limit.

## Live, 2026-12-13

- 07:44:35 UTC switched by `switch_when_idle.sh` (image `c550cb24`, health 0.14.5, head 4,840,676 → 4,840,684);
  MOMUS rebound to `c550cb24` (image copied to the MOMUS host and tagged `histor-histor:0145-20261213`).
- First minutes: remote gaps 0.9 s on average (3 s at most, no minute pauses), ~13,000 servers/hour against 4–6,000
  before; HISTOR at 0.4 GB of 3 GB, no memory-limit events. One `WalDurabilityError` at 07:44:39 (right after the
  restart), retried after 2 s.
- The four doors (and emporion, whose wording changed at 07:12) were moved to the front of the remote queue
  (`remote_schedule.next_due` set to 2026-10-01; scheduling only, no log data touched) and re-read at 07:49–07:5x.
  `/api/v1/declared` (5-minute cache) then shows all six dev.modelmarket doors agreeing with their signed statements.
  HISTOR had read them correctly; the page held the old values for its cache window.
- Witnesses after the switch: checkpoint 4,840,717 carries the log's Ed25519 signature and 8 of 8 other signatures
  valid (the log's ML-DSA-44 and seven witnesses).
- Postgres memory: 512m → 1536m live with `docker update` (no restart; 418 MiB of 512 MiB were in use). Persisted as
  `HISTOR_PG_MEM_LIMIT` (compose default stays 512m; `/opt/histor/.env` sets 1536m). Old compose file:
  `docker-compose.postgres.yml.before` here.
- 07:53:50 UTC `HISTOR_CRAWL_WORKERS` 12 → 24 (`/opt/histor/.env`; remote batch 24 → 48; at most two connections per
  host stay) on the same image, by `workers.sh` at an idle moment with a newer-head check and automatic restore. CPU
  was idle and the limit now leaves room; the backlog was shrinking only ~3,300 an hour at 12 workers.
