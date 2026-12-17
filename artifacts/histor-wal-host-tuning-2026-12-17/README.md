# WAL replica host tuning — 2026-12-17

Owner: «Да, примени обе» (after the night of 2026-12-17).

## The night

From 03:10 to 05:20 UTC part of HISTOR's remote runs failed with `WalDurabilityError` (the off-host standby had not
confirmed the flush in time); signed heads dropped from 111–117 an hour to 77–82, the longest gap 4 min 45 s
(03:55–03:59). The standby's restartpoint log on the replica host:

| UTC | sync | longest file sync |
|---|---|---|
| before 03:20 | 0.05–0.25 s | ≤ 0.1 s |
| 03:31 | 5.5 s | 4.7 s |
| 03:47 | 64.6 s | 41.8 s |
| 04:02–04:17 | 6–13 s | 3.5–7.5 s |
| from 05:28 | 0.1–0.5 s | |

The WAL stream dropped once (03:56) and resumed by itself (03:58). On the replica host `apt-daily-upgrade` ran
03:26–04:20 UTC (06:00 local + random delay): nine small packages took 42 minutes; on 12-13..16 the same job took
2–6 minutes. The disk was slow that night, and the upgrade's dpkg syncs landed in the middle of the crawl.
At idle the disk still shows IO pressure (`full` avg10 4–10 %).

## Changes (applied ~08:25 UTC on the replica host)

1. `apt-daily-upgrade.timer` drop-in `10-daytime-utc.conf` (copy: `histor/deploy/wal-replica/apt-daily-upgrade-daytime.conf`):
   `OnCalendar=*-*-* 10:00:00 UTC`, delay ≤ 30 min. Next run shown 10:15 UTC.
2. Main standby `checkpoint_timeout` 5 min → 15 min (`ALTER SYSTEM`, reload, no restart; backup of
   `postgresql.auto.conf` as `.bak-20261217-checkpoint`; `histor/deploy/wal-replica/histor-wal-import` writes it for a
   rebuilt standby). Log: `parameter "checkpoint_timeout" changed to "15min"`. Replication still `streaming` after.
   The same reload reports a pre-existing difference: `listen_addresses cannot be changed without restarting`
   (the config file and the running server differ; left as it is).

Not done: anything on the primary; the disk itself (provider's storage) — if the stalls continue, a faster disk or
another provider is the remaining fix.
