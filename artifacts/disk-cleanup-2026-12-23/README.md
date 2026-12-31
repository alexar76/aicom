# Disk cleanup, group A · 23 December 2026, 06:30–06:40 UTC

The owner got a survey of all servers (read-only) and approved group A: «Удаляй группу А».

| Host | Removed | Disk before | Disk after |
|---|---|---|---|
| skopos-vps | contents of the Docker log of `metis-skopos-postgres` (8.0 GiB, since 31 October) | 87 %, 7.5 GB free | 73 %, 16 GB free |
| admin-vps | `/root/aicom/data/.cache/huggingface`: the `stabilityai/sd-turbo` model (4.9 GiB) | 89 %, 11 GB free | 84 %, 16 GB free |
| factory-vps | eight ATLAS rollback kits, and the database copies inside a ninth | 87 %, 16 GB free | 76 %, 28 GB free |

## ATLAS kits (factory-vps, `/root`)

Removed whole: `atlas051-20261213`, `atlas-sources-20261214`, `atlas-availability-20261214`, `atlas-air-20261214`,
`atlas-handoff-20261217`, `atlas-handoff-fast-20261217`, `atlas-handoff-latency-20261217`, `atlas-stations-20261217`.

**`atlas052-20261213` stays.** The live ATLAS container is started from
`/root/claudecode/aicom/atlas/docker-compose.yml` plus `/root/atlas052-20261213/compose-atlas-release.yml`
(Compose label `config_files`; no mount shows it). Only its `backup/` and `rehearsal-s2jp88to/` were removed.
Do not delete that folder until the overlay has moved.

Checked before deletion:
- no mounts, systemd, cron or nginx references, no open files, no symlinks, no immutable or append-only flags;
- for each of the nine `status-archive.sqlite3` copies, the live database has the same rows up to the copy's last id
  (count, id range, time range, sums of times and payload lengths);
- the signing keys in each copy equal the live ones; the credit tables have the same row counts as live
  (compared with the `atlas-stations-20261217` copy).

Kept: `atlas-handoff-wheel-20261220` (newest full copy), `atlas-handoff-counts-20261217` (a stopped preview container
mounts one of its files).

## SKOPOS database log

The log has no size limit, and `log_statement = 'ddl'` writes every `ALTER TABLE` SKOPOS repeats. It will grow again.
Before clearing it, the connection, error and warning lines were saved on the host:
`/root/skopos-pg-log-20261223/connections-and-errors.log.gz` (18 MB, 1,075,116 lines). The database was not restarted.
`log_statement` was not changed; the log limit was set later the same morning (below).

**Side effect of the clearing, found at 06:50 UTC, gone since 07:07 UTC.** After the file was emptied from outside, `docker logs --tail N
metis-skopos-postgres` hangs; `docker logs --since …` works. Docker 29.9.2 gives the same hang on a throwaway container
whose log was emptied the same way. The database is not affected. Recreating the container starts a new log file.

`log_statement = 'ddl'` and `log_connections = 'on'` are deliberate (`metis/deploy/skopos-test/postgres-harden.sh`):
they are the database's audit trail, so they stay on. Most of the volume is SKOPOS repeating one `ALTER TABLE
security_snapshots … IF NOT EXISTS` (`skopos/skopos/security/store.py`); the log grows by about 130 MB a day.

A script that emptied the log every hour was written and tested. It lost no lines, but it would keep `--tail` broken, so
it was not installed. The right limit is Docker's own (`logging: max-size, max-file, compress` in the compose file). It
needs the database container recreated.

**Done at 07:07 UTC** (owner: «Пересоздай»). `metis/deploy/skopos-test/docker-compose.yml` and the host's
`/opt/skopos-test/deploy/docker-compose.yml` now have `max-size 200m`, `max-file 20`, `compress` for the database: about
0.5 GB, about a month at today's rate. Only `metis-skopos-postgres` was recreated, same image and volume; healthy after
7 seconds. `docker logs --tail` works again, DDL and connection logging are still on, `http_requests` keeps growing
(18,161,922 rows before, 18,162,519 after).
- Before: a full dump, `/root/skopos-pg-logcap-20261223/skopos.dump` (0.9 GB, all 16 tables listed by `pg_restore`; not
  restored), and the old container's remaining log in `/root/skopos-pg-log-20261223/after-clearing.log.gz`.
- Rollback: copy `docker-compose.yml.before` from that folder back, then `docker compose up -d --no-deps postgres`.
- The host's compose file differs from the repository's in other lines (image names, own addresses, a fixed network
  address); only the log limit was added to each.

## Trap for the next cleanup

Docker lists the volume `modelmarket_hub_uni_data` on factory-vps as unused. It is the live data of
`modelmarket-hub-uni`, which mounts the volume's folder as a bind. `docker volume prune` would delete it.

## Checks afterwards

ATLAS healthy, 0 restarts, site 200, `docker compose config` with both files passes. modelmarket.dev and UNI hubs answer
with 3.26.6. SKOPOS database healthy, 0 restarts, still writing its log. No unhealthy containers on factory-vps.

# Group B · 23 December 2026, 07:55–08:07 UTC

Owner: «проверь группу Б», then «Выполняй план».

| Host | Done | Disk before | Disk after |
|---|---|---|---|
| my-vps | 22 old images removed by name | 90 %, 8.2 GB free | 82 %, 15 GB free |
| admin-vps | 64 MOMUS runs older than 21 days packed (6.7 GB → 0.4 GB) | 84 %, 16 GB free | 78 %, 22 GB free |
| skopos-vps | two of three SKOPOS dumps of 31 October removed | 74 %, 15 GB free | 68 %, 19 GB free |
| factory-vps | 14 old copies of the UNI hub's database removed | 76 %, 28 GB free | 75 %, 29 GB free |
| pingblip | `/opt/aicom-verify` packed (1.7 GB → 0.5 GB) | 85 %, 24 GB free | 84 %, 26 GB free |

- **Archives.** `/var/lib/momus-quality/native-until-20261202.tar.zst` (653,587 entries) and
  `/opt/aicom-verify-20261108.tar.zst` (90,800 entries), each with a `.sha256` beside it. `pack.sh` (here) counts the
  entries and compares the archive with the disk byte by byte (`tar -d`), and deletes the folders only if both agree.
  Unpack: `zstd -dc FILE | tar -xf -` in the parent folder. Nothing in MOMUS's configuration, promotions or code named
  the packed runs; the 9 newer ones stay as folders. The admin-vps nightly backup does not list
  `/var/lib/momus-quality` among its roots.
- **SKOPOS.** Kept: `/root/container-high-critical-20261031/backup/metis-skopos-postgres.sql.gz`, the latest of that day,
  read to its end. It has 30.1 M request rows against 18.2 M live, because the fleet's own requests were removed on
  1 November. The night backup has the live base (`metis-skopos-postgres.sql.gz`, 23 December, no errors). The two
  other kits have a `.DELETED.txt` note in place of their dump.
- **UNI.** Kept: the copies from before 3.26.5 and 3.26.6 (`quick_check` ok). All copies of the main hub stay.
- **my-vps images.** alien-monitor (2), modelmarket-hub (2), themis (3), hestia-hestia (3), atlas-atlas, aicom/argus:0.1,
  pulse-terminal (2), aicom-mesh-dashboard (2), aicom-mesh-api, aicom-landing-aicom-landing (2), grafana 13.0.1,
  prometheus v3.11.3, docker 27.4.0-dind. Those services run on other hosts. Kept: lottery, Azimuth, HISTOR sandbox.
  All 12 containers there kept running.
- The alerter's host `factory` is my-vps, not factory-vps.
